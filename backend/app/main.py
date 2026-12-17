"""SpeakBloom FastAPI application."""

from __future__ import annotations

import json
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .coaching_engine import (
    auto_adjust_difficulty,
    build_coaching_plan,
    build_user_context,
    compute_learning_style,
)
from .config import get_settings
from .personalization_engine import (
    adapt_to_signals,
    advance_vocabulary_mastery,
    build_dynamic_prompt,
    compute_social_motivation,
    delete_learner_memory,
    get_personal_vocabulary,
    list_learner_memories,
    retrieve_user_context,
    track_vocabulary_mastery,
    update_memories_from_practice,
    update_memories_from_session,
)
from .database import (
    check_and_increment_usage,
    db_session,
    get_usage_stats,
    init_db,
    mark_mistake_resolved,
    row_to_learner_dict,
    row_to_session_dict,
    upsert_recurring_mistake,
    utc_now_iso,
)
from .gemini_service import (
    analyze_audio_with_gemini,
    analyze_grammar,
    analyze_transcript_understanding,
    compare_practice_attempt,
    generate_coaching_feedback,
    generate_personalized_prompts,
    verify_gemini_connection,
)
from .schemas import (
    BloomProgressOut,
    LearnerCreate,
    LearnerOut,
    LearnerSettingsUpdate,
    PracticeComparisonOut,
    PracticeSubmitRequest,
    SessionFeedbackOut,
    TextSpeechRequest,
)
from .security import (
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
    SlidingWindowRateLimiter,
    create_access_token,
    log_audit_event,
    verify_access_token,
)

logger = logging.getLogger("speakbloom")

ALLOWED_AUDIO_MIME_TYPES = {
    "audio/webm",
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp3",
    "audio/ogg",
    "audio/mp4",
    "audio/m4a",
    "audio/aac",
    "video/webm",  # MediaRecorder in some browsers reports video/webm for audio-only
}

SPEAKING_PROMPTS = [
    {
        "id": "intro-coding",
        "title": "Your Interests & Learning",
        "prompt": "Tell me about something you enjoy learning or working on, and why it interests you.",
        "level": "All levels",
    },
    {
        "id": "daily-routine",
        "title": "Daily Routine",
        "prompt": "Describe your typical morning or evening routine in 2 to 3 sentences.",
        "level": "Beginner friendly",
    },
    {
        "id": "speak-challenge",
        "title": "Speaking Confidence",
        "prompt": "What feels easiest or hardest when you speak English in daily life?",
        "level": "Hindi Bridge friendly",
    },
    {
        "id": "interview-intro",
        "title": "Work & Career Intro",
        "prompt": "Introduce yourself as if you are starting a friendly team call or job interview.",
        "level": "Conversational / Pro",
    },
]


@asynccontextmanager
async def lifespan(application: FastAPI):
    init_db()
    logger.info("SpeakBloom API started.")
    try:
        yield
    finally:
        # Graceful shutdown: reset transient in-memory rate-limiter state
        if hasattr(application.state, "rate_limiter"):
            application.state.rate_limiter.reset()
        logger.info("SpeakBloom API shut down gracefully.")


settings = get_settings()
rate_limiter = SlidingWindowRateLimiter(settings.rate_limit_per_minute)
app = FastAPI(
    title="SpeakBloom API",
    description="Adaptive English speaking coach powered by FastAPI, SQLite, and Google Gemini.",
    version="1.0.0",
    lifespan=lifespan,
)
app.state.rate_limiter = rate_limiter

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware, limiter=rate_limiter)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Learner-Id"],
)


def _authorize_learner(learner_id: str, authorization: str | None) -> None:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization token.")
    token = authorization.split(" ", 1)[1].strip()
    token_learner_id = verify_access_token(token)
    if not token_learner_id:
        raise HTTPException(status_code=401, detail="Expired or invalid authorization token.")
    if token_learner_id != learner_id:
        raise HTTPException(status_code=403, detail="Not authorized to access this learner profile.")


def _db_path_override() -> Path | None:
    return getattr(app.state, "db_path", None)


def _get_learner_or_404(learner_id: str) -> dict[str, Any]:
    with db_session(_db_path_override()) as conn:
        row = conn.execute(
            "SELECT * FROM learners WHERE id = ?",
            (learner_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Learner profile not found.")
        return row_to_learner_dict(row)


def _run_coaching_pipeline(
    *,
    learner: dict[str, Any],
    prompt_topic: str,
    understanding: dict[str, Any],
    used_gemini_audio: bool,
    input_mode: str = "text",
    duration_seconds: int = 0,
    realtime_signals: dict[str, Any] | None = None,
) -> SessionFeedbackOut:
    db_path = _db_path_override()
    with db_session(db_path) as conn:
        recent_rows = conn.execute(
            "SELECT * FROM sessions WHERE learner_id = ? ORDER BY created_at DESC LIMIT 10",
            (learner["id"],),
        ).fetchall()
        recent_sessions = [row_to_session_dict(r) for r in recent_rows]

        mistake_rows = conn.execute(
            """
            SELECT category, example_original, example_corrected,
                   occurrence_count, resolved_count, last_seen_at
            FROM recurring_mistakes
            WHERE learner_id = ?
            ORDER BY occurrence_count DESC
            """,
            (learner["id"],),
        ).fetchall()
        recurring_mistakes = [dict(r) for r in mistake_rows]

    plan = build_coaching_plan(
        learner=learner,
        hesitation_markers=understanding.get("hesitation_markers", []),
        incomplete_sentences=understanding.get("incomplete_sentences", []),
        detected_languages=understanding.get("detected_languages", ["English"]),
        recent_sessions=recent_sessions,
        recurring_mistakes=recurring_mistakes,
        transcript=understanding.get("transcript", ""),
        realtime_signals=realtime_signals,
    )
    signal_adj = adapt_to_signals(plan, realtime_signals)

    grammar_data, used_gemini_grammar = analyze_grammar(
        transcript=understanding["transcript"],
        intended_meaning=understanding["intended_meaning"],
        detected_languages=understanding.get("detected_languages", ["English"]),
        vocabulary_level=plan.vocabulary_level,
        max_corrections=plan.max_corrections,
        difficulty_level=plan.difficulty_level,
        english_variant=plan.english_variant,
        model_name=plan.gemini_model,
    )

    user_context = build_user_context(learner["id"], db_path=db_path)
    retrieved = retrieve_user_context(
        learner=learner,
        query_text=understanding.get("transcript", ""),
        prompt_topic=prompt_topic,
        db_path=db_path,
    )
    dynamic_context = build_dynamic_prompt(
        learner=learner,
        query_text=understanding.get("transcript", ""),
        prompt_topic=prompt_topic,
        relevant_memories=retrieved.relevant_memories,
        relevant_sessions=retrieved.relevant_sessions,
        user_context=user_context,
        mastered_vocab=get_personal_vocabulary(learner["id"], db_path=db_path),
    )

    coaching_data, used_gemini_coaching = generate_coaching_feedback(
        transcript=understanding["transcript"],
        intended_meaning=understanding["intended_meaning"],
        grammar_data=grammar_data,
        plan=plan,
        dynamic_context=dynamic_context,
    )

    used_gemini = used_gemini_audio or used_gemini_grammar or used_gemini_coaching

    try:
        check_and_increment_usage(
            daily_limit=get_settings().daily_request_limit,
            used_gemini=used_gemini,
            db_path=db_path,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc

    session_id = str(uuid.uuid4())
    created_at = utc_now_iso()

    encouragement_text = coaching_data["encouragement"]
    if signal_adj.get("micro_encouragement"):
        encouragement_text = f"{signal_adj['micro_encouragement']} {encouragement_text}".strip()

    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO sessions (
                id, learner_id, prompt_topic, transcript, detected_languages,
                intended_meaning, hesitation_markers, incomplete_sentences,
                coaching_strategy, vocabulary_level, corrections, alternatives,
                improved_response, encouragement, hindi_bridge_note, practice_task,
                repeat_after_me, fluency_score, clarity_score, confidence_signal,
                input_mode, duration_seconds, sync_version, updated_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                session_id,
                learner["id"],
                prompt_topic,
                understanding["transcript"],
                json.dumps(understanding.get("detected_languages", ["English"])),
                understanding["intended_meaning"],
                json.dumps(understanding.get("hesitation_markers", [])),
                json.dumps(understanding.get("incomplete_sentences", [])),
                plan.strategy,
                plan.vocabulary_level,
                json.dumps(grammar_data["corrections"]),
                json.dumps(grammar_data["alternatives"]),
                grammar_data["improved_response"],
                encouragement_text,
                coaching_data.get("hindi_bridge_note", ""),
                coaching_data["practice_task"],
                json.dumps(coaching_data["repeat_after_me"]),
                int(grammar_data["fluency_score"]),
                int(grammar_data["clarity_score"]),
                plan.confidence_signal,
                input_mode,
                duration_seconds,
                created_at,
                created_at,
            ),
        )

        for corr in grammar_data["corrections"]:
            upsert_recurring_mistake(
                conn,
                learner_id=learner["id"],
                category=corr.get("category", "grammar"),
                original=corr.get("original", ""),
                corrected=corr.get("corrected", ""),
            )

    update_memories_from_session(
        learner_id=learner["id"],
        prompt_topic=prompt_topic,
        intended_meaning=understanding["intended_meaning"],
        corrections=grammar_data["corrections"],
        improved_response=grammar_data["improved_response"],
        db_path=db_path,
    )
    track_vocabulary_mastery(
        learner_id=learner["id"],
        session_id=session_id,
        improved_response=grammar_data["improved_response"],
        corrections=grammar_data["corrections"],
        db_path=db_path,
    )
    diff_action, diff_message = auto_adjust_difficulty(
        learner["id"],
        learner.get("difficulty_level", "beginner"),
        db_path=db_path,
    )

    return SessionFeedbackOut(
        id=session_id,
        learner_id=learner["id"],
        prompt_topic=prompt_topic,
        transcript=understanding["transcript"],
        detected_languages=understanding.get("detected_languages", ["English"]),
        intended_meaning=understanding["intended_meaning"],
        hesitation_markers=understanding.get("hesitation_markers", []),
        incomplete_sentences=understanding.get("incomplete_sentences", []),
        learner_level=learner["comfort_level"],
        coaching_strategy=plan.strategy,
        vocabulary_level=plan.vocabulary_level,
        corrections=grammar_data["corrections"],
        alternatives=grammar_data["alternatives"],
        improved_response=grammar_data["improved_response"],
        encouragement=encouragement_text,
        hindi_bridge_note=coaching_data.get("hindi_bridge_note", ""),
        practice_task=coaching_data["practice_task"],
        repeat_after_me=coaching_data["repeat_after_me"],
        fluency_score=int(grammar_data["fluency_score"]),
        clarity_score=int(grammar_data["clarity_score"]),
        confidence_signal=plan.confidence_signal,
        detected_accent=understanding.get("detected_accent", ""),
        suggested_variant=understanding.get("suggested_variant", ""),
        pronunciation_focus=understanding.get("pronunciation_focus", []),
        difficulty_suggestion=diff_action,
        difficulty_message=diff_message,
        used_gemini=used_gemini,
        created_at=created_at,
    )


@app.get("/api/health")
def health() -> dict[str, Any]:
    cfg = get_settings()
    return {
        "status": "ok",
        "gemini_configured": cfg.has_live_gemini_key,
        "gemini_model": cfg.gemini_model,
        "usage": get_usage_stats(cfg.daily_request_limit, _db_path_override()),
    }


@app.get("/api/gemini/verify")
def gemini_verify() -> dict[str, Any]:
    return verify_gemini_connection()


GOAL_PROMPTS: dict[str, list[dict[str, str]]] = {
    "job_interviews": [
        {
            "id": "interview-standup",
            "title": "30-Second Team Standup",
            "prompt": "Give a quick update on something you worked on recently and what you plan to do next.",
            "level": "Tailored to Career & Interviews",
        },
        {
            "id": "interview-strength",
            "title": "Your Core Strength",
            "prompt": "Share one skill you are proud of and give a short example of how you used it.",
            "level": "Tailored to Career & Interviews",
        },
    ],
    "presentations": [
        {
            "id": "pres-idea",
            "title": "Pitch an Idea",
            "prompt": "Explain a tool, habit, or workflow you recommend and why your team should try it.",
            "level": "Tailored to Presentations",
        },
    ],
    "daily_conversation": [
        {
            "id": "daily-weekend",
            "title": "Weekend Plans",
            "prompt": "Talk about something relaxing or fun you did recently or want to do this weekend.",
            "level": "Tailored to Everyday Conversations",
        },
    ],
    "general_fluency": [
        {
            "id": "fluency-hobby",
            "title": "Something You Enjoy",
            "prompt": "Tell me about a hobby or interest you enjoy, and how you got into it.",
            "level": "Tailored to Overall Fluency",
        },
    ],
}

MISTAKE_FOCUS_PROMPTS: dict[str, dict[str, str]] = {
    "verb_form": {
        "id": "focus-verb-form",
        "title": "Storytelling in Past & Present",
        "prompt": "Describe something you learned yesterday and how you use it today.",
        "level": "Personalized Focus",
    },
    "prepositions": {
        "id": "focus-prepositions",
        "title": "Places & Connections",
        "prompt": "Describe your favorite place to work or study and what you usually do there.",
        "level": "Personalized Focus",
    },
    "code_switching": {
        "id": "focus-bridge",
        "title": "Hindi-to-English Flow",
        "prompt": "Share a thought you usually say in Hindi, and try expressing the main idea in English.",
        "level": "Personalized Focus",
    },
    "word_usage": {
        "id": "focus-word-usage",
        "title": "Natural Phrasing",
        "prompt": "Talk about an interest or skill you are developing right now and why it excites you.",
        "level": "Personalized Focus",
    },
}


@app.get("/api/prompts")
def list_prompts(
    learner_id: str | None = None,
    exclude: str | None = None,
    authorization: str | None = Header(default=None),
) -> list[dict[str, str]]:
    if not learner_id:
        return SPEAKING_PROMPTS
    _authorize_learner(learner_id, authorization)

    db_path = _db_path_override()
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM learners WHERE id = ?", (learner_id,)
        ).fetchone()
        if not row:
            return SPEAKING_PROMPTS
        learner = row_to_learner_dict(row)

        mistake = conn.execute(
            """
            SELECT category FROM recurring_mistakes
            WHERE learner_id = ?
            ORDER BY (occurrence_count - resolved_count) DESC, occurrence_count DESC
            LIMIT 1
            """,
            (learner_id,),
        ).fetchone()

    exclude_list = [e.strip() for e in (exclude or "").split("|") if e.strip()]
    user_context = build_user_context(learner_id, db_path=db_path)
    tailored: list[dict[str, str]] = generate_personalized_prompts(
        learner=learner,
        user_context=user_context,
        n=5,
        exclude_prompts=exclude_list,
    )

    if mistake and mistake["category"] in MISTAKE_FOCUS_PROMPTS:
        tailored.append(MISTAKE_FOCUS_PROMPTS[mistake["category"]])

    goal_list = GOAL_PROMPTS.get(learner["goal"], [])
    tailored.extend(goal_list)

    avoid = [a.lower() for a in learner.get("avoid_topics") or []]
    seen = {p["id"] for p in tailored}
    for p in SPEAKING_PROMPTS:
        if p["id"] not in seen:
            tailored.append(p)
    if avoid:
        filtered = [
            p for p in tailored
            if not any(a in p["prompt"].lower() or a in p["title"].lower() for a in avoid)
        ]
        if filtered:
            return filtered
    return tailored


@app.get("/api/settings/options")
def settings_options() -> dict[str, Any]:
    cfg = get_settings()
    return {
        "difficulty_levels": ["beginner", "intermediate", "advanced", "native"],
        "feedback_styles": [
            "gentle_encouragement",
            "detailed_analysis",
            "immediate_corrections",
            "end_of_session_summary",
        ],
        "english_variants": ["en-US", "en-GB", "en-AU", "en-CA"],
        "ai_personalities": [
            "warm_mentor",
            "crisp_coach",
            "friendly_peer",
            "interview_pro",
        ],
        "preferred_languages": ["bilingual", "hindi_bridge", "english"],
        "models": cfg.allowed_models,
    }


@app.post("/api/learners", response_model=LearnerOut)
def create_learner(payload: LearnerCreate) -> LearnerOut:
    cfg = get_settings()
    model = payload.gemini_model if payload.gemini_model in cfg.allowed_models else cfg.gemini_model
    learner_id = str(uuid.uuid4())
    created_at = utc_now_iso()
    with db_session(_db_path_override()) as conn:
        conn.execute(
            """
            INSERT INTO learners (
                id, name, comfort_level, preferred_language, goal,
                difficulty_level, feedback_style, english_variant,
                ai_personality, gemini_model, interests, profession,
                learning_context, timezone, daily_goal_minutes,
                vocabulary_focus, avoid_topics, celebration_style,
                community_opt_in, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                learner_id,
                payload.name.strip(),
                payload.comfort_level,
                payload.preferred_language,
                payload.goal,
                payload.difficulty_level,
                payload.feedback_style,
                payload.english_variant,
                payload.ai_personality,
                model,
                json.dumps(payload.interests),
                payload.profession.strip(),
                payload.learning_context.strip(),
                payload.timezone.strip() or "UTC",
                payload.daily_goal_minutes,
                json.dumps(payload.vocabulary_focus),
                json.dumps(payload.avoid_topics),
                payload.celebration_style,
                1 if payload.community_opt_in else 0,
                created_at,
            ),
        )
    log_audit_event(learner_id, "learner_created", f"goal={payload.goal}", _db_path_override())
    return LearnerOut(
        id=learner_id,
        name=payload.name.strip(),
        comfort_level=payload.comfort_level,
        preferred_language=payload.preferred_language,
        goal=payload.goal,
        difficulty_level=payload.difficulty_level,
        feedback_style=payload.feedback_style,
        english_variant=payload.english_variant,
        ai_personality=payload.ai_personality,
        gemini_model=model,
        interests=payload.interests,
        profession=payload.profession.strip(),
        learning_context=payload.learning_context.strip(),
        timezone=payload.timezone.strip() or "UTC",
        daily_goal_minutes=payload.daily_goal_minutes,
        vocabulary_focus=payload.vocabulary_focus,
        avoid_topics=payload.avoid_topics,
        celebration_style=payload.celebration_style,
        community_opt_in=payload.community_opt_in,
        access_token=create_access_token(learner_id),
        created_at=created_at,
    )


@app.patch("/api/learners/{learner_id}/settings", response_model=LearnerOut)
def update_learner_settings(
    learner_id: str,
    payload: LearnerSettingsUpdate,
    authorization: str | None = Header(default=None),
) -> LearnerOut:
    _authorize_learner(learner_id, authorization)
    _get_learner_or_404(learner_id)
    cfg = get_settings()
    updates: dict[str, Any] = payload.model_dump(exclude_none=True)
    if "gemini_model" in updates and updates["gemini_model"] not in cfg.allowed_models:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported model. Choose from: {', '.join(cfg.allowed_models)}",
        )
    for list_col in ("interests", "vocabulary_focus", "avoid_topics"):
        if list_col in updates:
            updates[list_col] = json.dumps(updates[list_col])
    if "community_opt_in" in updates:
        updates["community_opt_in"] = 1 if updates["community_opt_in"] else 0
    if updates:
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [learner_id]
        with db_session(_db_path_override()) as conn:
            conn.execute(
                f"UPDATE learners SET {set_clause} WHERE id = ?",
                values,
            )
        log_audit_event(
            learner_id,
            "settings_updated",
            f"fields={','.join(updates.keys())}",
            _db_path_override(),
        )
    return LearnerOut(**_get_learner_or_404(learner_id))


@app.get("/api/learners/{learner_id}", response_model=LearnerOut)
def get_learner(
    learner_id: str,
    authorization: str | None = Header(default=None),
) -> LearnerOut:
    _authorize_learner(learner_id, authorization)
    learner = _get_learner_or_404(learner_id)
    return LearnerOut(**learner)


@app.post("/api/sessions/analyze-text", response_model=SessionFeedbackOut)
def analyze_text_session(
    payload: TextSpeechRequest,
    authorization: str | None = Header(default=None),
) -> SessionFeedbackOut:
    _authorize_learner(payload.learner_id, authorization)
    learner = _get_learner_or_404(payload.learner_id)
    understanding, used_gemini = analyze_transcript_understanding(
        transcript=payload.transcript.strip(),
        prompt_topic=payload.prompt_topic,
        english_variant=learner.get("english_variant", "en-US"),
        model_name=learner.get("gemini_model"),
    )
    return _run_coaching_pipeline(
        learner=learner,
        prompt_topic=payload.prompt_topic,
        understanding=understanding,
        used_gemini_audio=used_gemini,
        duration_seconds=payload.duration_seconds,
        realtime_signals=payload.realtime_signals,
    )


@app.post("/api/sessions/analyze-audio", response_model=SessionFeedbackOut)
async def analyze_audio_session(
    learner_id: str = Form(...),
    prompt_topic: str = Form("Introduce yourself and talk about something you enjoy."),
    duration_seconds: int = Form(0),
    realtime_signals: str = Form("{}"),
    audio: UploadFile = File(...),
    authorization: str | None = Header(default=None),
) -> SessionFeedbackOut:
    _authorize_learner(learner_id, authorization)
    if duration_seconds < 0 or duration_seconds > 600:
        raise HTTPException(
            status_code=400,
            detail="Audio duration must be between 0 and 600 seconds.",
        )
    learner = _get_learner_or_404(learner_id)
    mime_type = (audio.content_type or "").split(";")[0].strip().lower()
    if mime_type not in ALLOWED_AUDIO_MIME_TYPES:
        raise HTTPException(
            status_code=415,
            detail=(
                f"Unsupported audio format '{mime_type or 'unknown'}'. "
                "Please upload WebM, WAV, MP3, OGG, or M4A audio."
            ),
        )

    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Recorded audio file is empty.")

    cfg = get_settings()
    if len(audio_bytes) > cfg.max_audio_bytes:
        max_mb = cfg.max_audio_bytes // (1024 * 1024)
        raise HTTPException(
            status_code=413,
            detail=f"Audio file exceeds the {max_mb} MB limit. Please record a shorter clip.",
        )

    try:
        understanding, used_gemini_audio = analyze_audio_with_gemini(
            audio_bytes=audio_bytes,
            mime_type="audio/webm" if mime_type == "video/webm" else mime_type,
            prompt_topic=prompt_topic,
            english_variant=learner.get("english_variant", "en-US"),
            model_name=learner.get("gemini_model"),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Gemini audio analysis failed: {exc}",
        ) from exc

    try:
        parsed_signals = json.loads(realtime_signals) if realtime_signals else {}
    except json.JSONDecodeError:
        parsed_signals = {}

    return _run_coaching_pipeline(
        learner=learner,
        prompt_topic=prompt_topic,
        understanding=understanding,
        used_gemini_audio=used_gemini_audio,
        input_mode="audio",
        duration_seconds=duration_seconds,
        realtime_signals=parsed_signals,
    )


def _save_practice_comparison(
    *,
    session: dict[str, Any],
    learner: dict[str, Any],
    target_sentence: str,
    expression_level: str,
    second_transcript: str,
    used_gemini_audio: bool,
) -> PracticeComparisonOut:
    db_path = _db_path_override()
    plan = build_coaching_plan(
        learner=learner,
        hesitation_markers=session["hesitation_markers"],
        incomplete_sentences=session["incomplete_sentences"],
        detected_languages=session["detected_languages"],
        recent_sessions=[session],
        recurring_mistakes=[],
    )

    compare_data, used_gemini_compare = compare_practice_attempt(
        first_transcript=session["transcript"],
        target_sentence=target_sentence,
        second_transcript=second_transcript,
        expression_level=expression_level,
        plan=plan,
    )

    used_gemini = used_gemini_audio or used_gemini_compare
    try:
        check_and_increment_usage(
            daily_limit=get_settings().daily_request_limit,
            used_gemini=used_gemini,
            db_path=db_path,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc

    practice_id = str(uuid.uuid4())
    created_at = utc_now_iso()
    score = int(compare_data["improvement_score"])

    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO practice_attempts (
                id, session_id, learner_id, target_sentence, expression_level,
                second_transcript, improvements, remaining_tips, next_challenge,
                improvement_score, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                practice_id,
                session["id"],
                learner["id"],
                target_sentence,
                expression_level,
                second_transcript,
                json.dumps(compare_data["improvements"]),
                json.dumps(compare_data["remaining_tips"]),
                compare_data["next_challenge"],
                score,
                created_at,
            ),
        )
        if score >= 75:
            cats = [c.get("category", "grammar") for c in session["corrections"]]
            if cats:
                mark_mistake_resolved(
                    conn,
                    learner_id=learner["id"],
                    categories_improved=cats,
                )

    update_memories_from_practice(
        learner_id=learner["id"],
        target_sentence=target_sentence,
        improvement_score=score,
        db_path=db_path,
    )
    advance_vocabulary_mastery(
        learner["id"],
        target_sentence,
        score,
        db_path=db_path,
    )

    return PracticeComparisonOut(
        id=practice_id,
        session_id=session["id"],
        learner_id=learner["id"],
        target_sentence=target_sentence,
        expression_level=expression_level,
        first_transcript=session["transcript"],
        second_transcript=second_transcript,
        improvements=compare_data["improvements"],
        remaining_tips=compare_data["remaining_tips"],
        next_challenge=compare_data["next_challenge"],
        improvement_score=score,
        used_gemini=used_gemini,
        created_at=created_at,
    )


@app.post("/api/practice/submit", response_model=PracticeComparisonOut)
def submit_practice_text(
    payload: PracticeSubmitRequest,
    authorization: str | None = Header(default=None),
) -> PracticeComparisonOut:
    _authorize_learner(payload.learner_id, authorization)
    learner = _get_learner_or_404(payload.learner_id)
    with db_session(_db_path_override()) as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE id = ? AND learner_id = ?",
            (payload.session_id, payload.learner_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Session not found.")
        session = row_to_session_dict(row)

    return _save_practice_comparison(
        session=session,
        learner=learner,
        target_sentence=payload.target_sentence,
        expression_level=payload.expression_level,
        second_transcript=payload.second_transcript.strip(),
        used_gemini_audio=False,
    )


@app.post("/api/practice/submit-audio", response_model=PracticeComparisonOut)
async def submit_practice_audio(
    session_id: str = Form(...),
    learner_id: str = Form(...),
    target_sentence: str = Form(...),
    expression_level: str = Form("conversational"),
    audio: UploadFile = File(...),
    authorization: str | None = Header(default=None),
) -> PracticeComparisonOut:
    _authorize_learner(learner_id, authorization)
    learner = _get_learner_or_404(learner_id)
    with db_session(_db_path_override()) as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE id = ? AND learner_id = ?",
            (session_id, learner_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Session not found.")
        session = row_to_session_dict(row)

    mime_type = (audio.content_type or "").split(";")[0].strip().lower()
    if mime_type not in ALLOWED_AUDIO_MIME_TYPES:
        raise HTTPException(status_code=415, detail="Unsupported audio format.")
    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Audio file is empty.")

    try:
        understanding, used_gemini_audio = analyze_audio_with_gemini(
            audio_bytes=audio_bytes,
            mime_type="audio/webm" if mime_type == "video/webm" else mime_type,
            prompt_topic=f"Repeat-after-me practice: {target_sentence}",
            english_variant=learner.get("english_variant", "en-US"),
            model_name=learner.get("gemini_model"),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gemini audio failed: {exc}") from exc

    return _save_practice_comparison(
        session=session,
        learner=learner,
        target_sentence=target_sentence,
        expression_level=expression_level,
        second_transcript=understanding["transcript"],
        used_gemini_audio=used_gemini_audio,
    )


@app.get("/api/progress/{learner_id}", response_model=BloomProgressOut)
def get_bloom_progress(
    learner_id: str,
    authorization: str | None = Header(default=None),
) -> BloomProgressOut:
    _authorize_learner(learner_id, authorization)
    learner = _get_learner_or_404(learner_id)
    with db_session(_db_path_override()) as conn:
        session_rows = conn.execute(
            "SELECT * FROM sessions WHERE learner_id = ? ORDER BY created_at DESC",
            (learner_id,),
        ).fetchall()
        sessions = [row_to_session_dict(r) for r in session_rows]

        practice_count_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM practice_attempts WHERE learner_id = ?",
            (learner_id,),
        ).fetchone()
        total_practices = practice_count_row["cnt"] if practice_count_row else 0

        mistake_rows = conn.execute(
            """
            SELECT category, example_original, example_corrected,
                   occurrence_count, resolved_count, last_seen_at
            FROM recurring_mistakes
            WHERE learner_id = ?
            ORDER BY occurrence_count DESC
            """,
            (learner_id,),
        ).fetchall()
        recurring_mistakes = [dict(r) for r in mistake_rows]

    total_sessions = len(sessions)
    avg_fluency = (
        round(sum(s["fluency_score"] for s in sessions) / total_sessions)
        if total_sessions
        else 0
    )
    avg_clarity = (
        round(sum(s["clarity_score"] for s in sessions) / total_sessions)
        if total_sessions
        else 0
    )
    delta = (
        sessions[0]["fluency_score"] - sessions[-1]["fluency_score"]
        if total_sessions >= 2
        else 0
    )

    bloom_points = min(
        100,
        total_sessions * 14 + total_practices * 12 + max(0, delta),
    )
    if bloom_points >= 85:
        bloom_stage = "Full Bloom"
    elif bloom_points >= 60:
        bloom_stage = "Blooming"
    elif bloom_points >= 35:
        bloom_stage = "Budding"
    elif bloom_points >= 15:
        bloom_stage = "Sprouting"
    else:
        bloom_stage = "Seedling"

    strengths = []
    if total_sessions > 0:
        strengths.append(f"Completed {total_sessions} speaking session(s)")
    if total_practices > 0:
        strengths.append(f"Finished {total_practices} repeat-after-me practice(s)")
    if delta > 0:
        strengths.append(f"Fluency grew by +{delta} points since your first session")
    if avg_clarity >= 75:
        strengths.append("Your intended meaning is coming across clearly")
    if not strengths:
        strengths.append("Ready to plant your first speaking session!")

    session_outs = [
        SessionFeedbackOut(
            **s,
            learner_level=learner["comfort_level"],
            used_gemini=False,
        )
        for s in sessions
    ]

    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    weekly_words = 0
    weekly_sessions = 0
    for s in sessions:
        try:
            created = datetime.fromisoformat(s["created_at"])
            if created >= week_ago:
                weekly_sessions += 1
                weekly_words += len(s["transcript"].split())
        except ValueError:
            pass
    weekly_minutes_spoken = round(
        max(weekly_sessions * 0.5, weekly_words / 110.0), 1
    ) if weekly_sessions else 0.0

    unlocked_phrases = []
    seen_phrases: set[str] = set()
    for s in sessions:
        phrase = s["improved_response"].strip()
        if phrase and phrase.lower() not in seen_phrases:
            seen_phrases.add(phrase.lower())
            unlocked_phrases.append(
                {
                    "session_id": s["id"],
                    "phrase": phrase,
                    "topic": s["prompt_topic"],
                    "created_at": s["created_at"],
                }
            )
            if len(unlocked_phrases) >= 10:
                break

    db_path = _db_path_override()
    user_context = build_user_context(learner_id, db_path=db_path)
    social = compute_social_motivation(learner, user_context, db_path=db_path)
    diff_action, diff_message = auto_adjust_difficulty(
        learner_id,
        learner.get("difficulty_level", "beginner"),
        db_path=db_path,
    )
    signals, style_nudge = compute_learning_style(learner_id, db_path=db_path)

    return BloomProgressOut(
        learner=LearnerOut(**learner),
        total_sessions=total_sessions,
        total_practices=total_practices,
        bloom_stage=bloom_stage,
        bloom_percentage=bloom_points,
        average_fluency=avg_fluency,
        average_clarity=avg_clarity,
        recent_improvement_delta=delta,
        weekly_minutes_spoken=weekly_minutes_spoken,
        streak_days=user_context["streak_days"],
        streak_message=social["streak_message"],
        peer_benchmark_message=social["peer_benchmark_message"],
        community_milestone=social["community_milestone"],
        badges=social["badges"],
        milestone_celebration=social["milestone_celebration"],
        difficulty_suggestion=diff_action,
        difficulty_message=diff_message,
        learning_signals=signals,
        learning_style_nudge=style_nudge,
        personal_vocabulary=get_personal_vocabulary(learner_id, db_path=db_path),
        unlocked_phrases=unlocked_phrases,
        memories=list_learner_memories(learner_id, db_path=db_path),
        strengths=strengths,
        recurring_mistakes=recurring_mistakes,
        sessions=session_outs,
    )


@app.get("/api/memories/{learner_id}")
def get_memories(
    learner_id: str,
    authorization: str | None = Header(default=None),
) -> list[dict[str, Any]]:
    _authorize_learner(learner_id, authorization)
    _get_learner_or_404(learner_id)
    return list_learner_memories(learner_id, db_path=_db_path_override())


@app.delete("/api/memories/{learner_id}/{memory_id}")
def remove_memory(
    learner_id: str,
    memory_id: str,
    authorization: str | None = Header(default=None),
) -> dict[str, bool]:
    _authorize_learner(learner_id, authorization)
    _get_learner_or_404(learner_id)
    deleted = delete_learner_memory(
        learner_id, memory_id, db_path=_db_path_override()
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory not found.")
    log_audit_event(learner_id, "memory_deleted", memory_id, _db_path_override())
    return {"deleted": True}


@app.get("/api/community/benchmarks/{learner_id}")
def community_benchmarks(
    learner_id: str,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    _authorize_learner(learner_id, authorization)
    learner = _get_learner_or_404(learner_id)
    db_path = _db_path_override()
    user_context = build_user_context(learner_id, db_path=db_path)
    return compute_social_motivation(learner, user_context, db_path=db_path)


@app.post("/api/sync/{learner_id}")
def delta_sync(
    learner_id: str,
    payload: dict[str, Any],
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    """Offline-first delta sync for queued text sessions with per-item ack."""
    _authorize_learner(learner_id, authorization)
    learner = _get_learner_or_404(learner_id)
    queued_items = payload.get("items", [])
    synced_ids: list[str] = []
    failed_ids: list[str] = []
    results = []

    for item in queued_items:
        cid = str(item.get("client_id") or "")
        kind = item.get("type")
        transcript_val = str(item.get("transcript", "")).strip()
        if kind != "analyze_text" or not transcript_val:
            if cid:
                failed_ids.append(cid)
            continue
        try:
            understanding, used_gemini = analyze_transcript_understanding(
                transcript=transcript_val,
                prompt_topic=item.get("prompt_topic", "Offline speaking practice"),
                english_variant=learner.get("english_variant", "en-US"),
                model_name=learner.get("gemini_model"),
            )
            session_out = _run_coaching_pipeline(
                learner=learner,
                prompt_topic=item.get("prompt_topic", "Offline speaking practice"),
                understanding=understanding,
                used_gemini_audio=used_gemini,
                duration_seconds=max(0, min(600, int(item.get("duration_seconds", 0) or 0))),
                realtime_signals=item.get("realtime_signals"),
            )
            if cid:
                synced_ids.append(cid)
            results.append(session_out.model_dump())
        except Exception:
            if cid:
                failed_ids.append(cid)

    log_audit_event(
        learner_id,
        "offline_sync",
        f"synced={len(synced_ids)},failed={len(failed_ids)}",
        _db_path_override(),
    )
    return {
        "synced_count": len(results),
        "synced_ids": synced_ids,
        "failed_ids": failed_ids,
        "conflicts": 0,
        "sessions": results,
    }


@app.get("/api/privacy/export/{learner_id}")
def export_learner_data(
    learner_id: str,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    _authorize_learner(learner_id, authorization)
    learner = _get_learner_or_404(learner_id)
    db_path = _db_path_override()
    with db_session(db_path) as conn:
        sessions = [
            row_to_session_dict(r)
            for r in conn.execute(
                "SELECT * FROM sessions WHERE learner_id = ? ORDER BY created_at DESC",
                (learner_id,),
            ).fetchall()
        ]
        practice_attempts = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM practice_attempts WHERE learner_id = ? ORDER BY created_at DESC",
                (learner_id,),
            ).fetchall()
        ]
        recurring_mistakes = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM recurring_mistakes WHERE learner_id = ?",
                (learner_id,),
            ).fetchall()
        ]
        audit_logs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM audit_logs WHERE learner_id = ? ORDER BY created_at DESC",
                (learner_id,),
            ).fetchall()
        ]
        sync_queue = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM sync_queue WHERE learner_id = ?",
                (learner_id,),
            ).fetchall()
        ]
        device_info = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM device_info WHERE learner_id = ?",
                (learner_id,),
            ).fetchall()
        ]
    log_audit_event(learner_id, "data_exported", "", db_path)
    return {
        "learner": learner,
        "sessions": sessions,
        "practice_attempts": practice_attempts,
        "recurring_mistakes": recurring_mistakes,
        "memories": list_learner_memories(learner_id, db_path=db_path),
        "personal_vocabulary": get_personal_vocabulary(learner_id, db_path=db_path),
        "audit_logs": audit_logs,
        "sync_queue": sync_queue,
        "device_info": device_info,
    }


@app.delete("/api/privacy/delete/{learner_id}")
def delete_all_learner_data(
    learner_id: str,
    authorization: str | None = Header(default=None),
) -> dict[str, bool]:
    _authorize_learner(learner_id, authorization)
    _get_learner_or_404(learner_id)
    db_path = _db_path_override()
    with db_session(db_path) as conn:
        for table in (
            "practice_attempts",
            "recurring_mistakes",
            "learner_memories",
            "personal_vocabulary",
            "sync_queue",
            "device_info",
            "audit_logs",
            "sessions",
        ):
            conn.execute(f"DELETE FROM {table} WHERE learner_id = ?", (learner_id,))
        conn.execute("DELETE FROM learners WHERE id = ?", (learner_id,))
    return {"deleted": True}


@app.get("/api/security/audit/{learner_id}")
def get_audit_trail(
    learner_id: str,
    authorization: str | None = Header(default=None),
) -> list[dict[str, Any]]:
    _authorize_learner(learner_id, authorization)
    _get_learner_or_404(learner_id)
    with db_session(_db_path_override()) as conn:
        rows = conn.execute(
            "SELECT id, action, detail, created_at FROM audit_logs WHERE learner_id = ? ORDER BY created_at DESC LIMIT 25",
            (learner_id,),
        ).fetchall()
        return [dict(r) for r in rows]
