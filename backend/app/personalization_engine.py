"""Personalisation Engine for SpeakBloom.

Implements the full personalization pipeline:
  User Identification (learner_id)
  -> Personalisation Engine (User Profile + Long-term Memory + User-specific RAG + Preferences)
  -> Dynamic Prompt Construction + Real-Time Signal Adaptation
  -> LLM / AI Model (Gemini)
  -> Feedback, Vocabulary Mastery & Memory Update
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .database import db_session, row_to_session_dict, utc_now_iso

_STOPWORDS = {
    "i", "me", "my", "am", "is", "are", "was", "were", "the", "a", "an", "and",
    "or", "but", "to", "in", "on", "at", "for", "of", "with", "that", "this",
    "it", "uh", "um", "like", "you", "your", "have", "has", "had", "do", "don't",
}


def _keywords(text: str) -> set[str]:
    tokens = re.findall(r"[\w']+", text.lower(), flags=re.UNICODE)
    return {t for t in tokens if len(t) > 2 and t not in _STOPWORDS}


@dataclass(frozen=True)
class RetrievedUserContext:
    relevant_memories: list[dict[str, Any]]
    relevant_sessions: list[dict[str, Any]]
    dynamic_context_block: str


def retrieve_user_context(
    *,
    learner: dict[str, Any],
    query_text: str,
    prompt_topic: str,
    db_path: Path | None = None,
    top_k_memories: int = 4,
    top_k_sessions: int = 3,
) -> RetrievedUserContext:
    """User-specific RAG: retrieve only this learner's relevant memories & past sessions."""
    learner_id = learner["id"]
    query_kw = _keywords(f"{query_text} {prompt_topic}")

    with db_session(db_path) as conn:
        mem_rows = conn.execute(
            """
            SELECT id, memory_type, content, source_topic, importance, recall_count, updated_at
            FROM learner_memories
            WHERE learner_id = ?
            ORDER BY importance DESC, updated_at DESC
            LIMIT 40
            """,
            (learner_id,),
        ).fetchall()
        memories = [dict(r) for r in mem_rows]

        sess_rows = conn.execute(
            """
            SELECT * FROM sessions
            WHERE learner_id = ?
            ORDER BY created_at DESC
            LIMIT 25
            """,
            (learner_id,),
        ).fetchall()
        sessions = [row_to_session_dict(r) for r in sess_rows]

    def _score_memory(mem: dict[str, Any]) -> float:
        mem_kw = _keywords(f"{mem['content']} {mem['source_topic']}")
        overlap = len(query_kw & mem_kw) / max(len(query_kw), 1) if query_kw else 0.0
        return overlap * 3.0 + mem["importance"] * 0.6 + min(mem["recall_count"], 5) * 0.1

    ranked_memories = sorted(memories, key=_score_memory, reverse=True)[:top_k_memories]

    if ranked_memories:
        with db_session(db_path) as conn:
            for mem in ranked_memories:
                conn.execute(
                    "UPDATE learner_memories SET recall_count = recall_count + 1 WHERE id = ?",
                    (mem["id"],),
                )

    def _score_session(sess: dict[str, Any]) -> float:
        sess_kw = _keywords(
            f"{sess['transcript']} {sess['prompt_topic']} {sess['improved_response']}"
        )
        overlap = len(query_kw & sess_kw) / max(len(query_kw), 1) if query_kw else 0.0
        return overlap * 3.0 + 0.2

    ranked_sessions = sorted(sessions, key=_score_session, reverse=True)[:top_k_sessions]
    mastered_vocab = get_personal_vocabulary(learner_id, db_path=db_path)

    dynamic_block = build_dynamic_prompt(
        learner=learner,
        query_text=query_text,
        prompt_topic=prompt_topic,
        relevant_memories=ranked_memories,
        relevant_sessions=ranked_sessions,
        mastered_vocab=mastered_vocab,
    )
    return RetrievedUserContext(
        relevant_memories=ranked_memories,
        relevant_sessions=ranked_sessions,
        dynamic_context_block=dynamic_block,
    )


def build_dynamic_prompt(
    *,
    learner: dict[str, Any],
    query_text: str,
    prompt_topic: str,
    relevant_memories: list[dict[str, Any]],
    relevant_sessions: list[dict[str, Any]],
    user_context: dict[str, Any] | None = None,
    mastered_vocab: list[dict[str, Any]] | None = None,
) -> str:
    """Dynamic Prompt Construction combining profile, preferences, memories, and RAG context."""
    interests = ", ".join(learner.get("interests") or []) or "not specified"
    vocab_focus = ", ".join(learner.get("vocabulary_focus") or []) or "general"
    avoid = ", ".join(learner.get("avoid_topics") or []) or "none"
    profile_line = (
        f"Learner Profile: name={learner['name']}, goal={learner['goal']}, "
        f"profession={learner.get('profession') or 'not specified'}, "
        f"interests=[{interests}], "
        f"learning_context={learner.get('learning_context') or 'general'}, "
        f"difficulty={learner.get('difficulty_level', 'beginner')}, "
        f"feedback_style={learner.get('feedback_style', 'gentle_encouragement')}, "
        f"english_variant={learner.get('english_variant', 'en-US')}, "
        f"ai_personality={learner.get('ai_personality', 'warm_mentor')}, "
        f"celebration_style={learner.get('celebration_style', 'moderate')}, "
        f"vocabulary_focus=[{vocab_focus}], avoid_topics=[{avoid}], "
        f"language_preference={learner.get('preferred_language', 'bilingual')}."
    )

    ctx_line = ""
    if user_context:
        ctx_line = (
            f"All-Time History: total_sessions={user_context.get('total_sessions', 0)}, "
            f"milestone={user_context.get('milestone_reached', 'Seedling')}, "
            f"streak_days={user_context.get('streak_days', 0)}, "
            f"common_themes={user_context.get('common_themes', [])}, "
            f"mistake_profile={user_context.get('mistake_profile', {})}.\n"
        )

    vocab_line = ""
    if mastered_vocab:
        top_v = ", ".join(
            f"'{v['phrase']}' (mastery {v['mastery_level']}/3)"
            for v in mastered_vocab[:5]
        )
        vocab_line = f"Personal Vocabulary Mastery: {top_v}.\n"

    mem_lines = (
        "\n".join(f"- [{m['memory_type']}] {m['content']}" for m in relevant_memories)
        if relevant_memories
        else "- First interaction with this learner; establish a welcoming baseline."
    )

    rag_lines = (
        "\n".join(
            f"- Past topic '{s['prompt_topic']}': said \"{s['transcript']}\" -> improved \"{s['improved_response']}\""
            for s in relevant_sessions
        )
        if relevant_sessions
        else "- No prior sessions retrieved yet."
    )

    return (
        f"{profile_line}\n"
        f"{ctx_line}"
        f"{vocab_line}"
        f"Long-Term Memories:\n{mem_lines}\n"
        f"Retrieved Past Context (User RAG):\n{rag_lines}\n"
        f"Current Topic: {prompt_topic}\n"
        f"Current Spoken Input: {query_text}"
    )


def _upsert_memory(
    *,
    learner_id: str,
    memory_type: str,
    content: str,
    source_topic: str,
    importance: int = 2,
    db_path: Path | None = None,
) -> None:
    clean = content.strip()
    if not clean:
        return
    now = utc_now_iso()
    with db_session(db_path) as conn:
        existing = conn.execute(
            """
            SELECT id FROM learner_memories
            WHERE learner_id = ? AND memory_type = ? AND lower(content) = lower(?)
            """,
            (learner_id, memory_type, clean),
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE learner_memories SET importance = MAX(importance, ?), updated_at = ? WHERE id = ?",
                (importance, now, existing["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO learner_memories (
                    id, learner_id, memory_type, content, source_topic,
                    importance, recall_count, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (str(uuid.uuid4()), learner_id, memory_type, clean, source_topic, importance, now, now),
            )


def update_memories_from_session(
    *,
    learner_id: str,
    prompt_topic: str,
    intended_meaning: str,
    corrections: list[dict[str, Any]],
    improved_response: str,
    db_path: Path | None = None,
) -> None:
    if intended_meaning:
        _upsert_memory(
            learner_id=learner_id,
            memory_type="topic_shared",
            content=intended_meaning[:180],
            source_topic=prompt_topic,
            importance=2,
            db_path=db_path,
        )
    for corr in corrections[:2]:
        cat = corr.get("category", "grammar").replace("_", " ")
        corrected = corr.get("corrected", "").strip()
        if corrected:
            _upsert_memory(
                learner_id=learner_id,
                memory_type="focus_area",
                content=f"Practicing {cat}: prefers '{corrected}'",
                source_topic=prompt_topic,
                importance=3,
                db_path=db_path,
            )
    if improved_response:
        _upsert_memory(
            learner_id=learner_id,
            memory_type="milestone",
            content=f"Unlocked smoother phrasing: \"{improved_response[:140]}\"",
            source_topic=prompt_topic,
            importance=2,
            db_path=db_path,
        )


def update_memories_from_practice(
    *,
    learner_id: str,
    target_sentence: str,
    improvement_score: int,
    db_path: Path | None = None,
) -> None:
    if improvement_score >= 75:
        _upsert_memory(
            learner_id=learner_id,
            memory_type="strength",
            content=f"Delivered practice phrase confidently ({improvement_score}/100): \"{target_sentence[:120]}\"",
            source_topic="Practice Lab",
            importance=3,
            db_path=db_path,
        )


def list_learner_memories(learner_id: str, db_path: Path | None = None) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, memory_type, content, source_topic, importance, recall_count, updated_at
            FROM learner_memories
            WHERE learner_id = ?
            ORDER BY importance DESC, updated_at DESC
            LIMIT 20
            """,
            (learner_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def delete_learner_memory(learner_id: str, memory_id: str, db_path: Path | None = None) -> bool:
    with db_session(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM learner_memories WHERE id = ? AND learner_id = ?",
            (memory_id, learner_id),
        )
        return cur.rowcount > 0


def _extract_key_phrases(improved_response: str, corrections: list[dict[str, Any]]) -> list[tuple[str, str]]:
    phrases: list[tuple[str, str]] = []
    for corr in corrections:
        c_text = str(corr.get("corrected", "")).strip()
        if c_text and len(c_text.split()) >= 2:
            phrases.append((c_text[:120], corr.get("category", "expression")))
    if improved_response and not phrases:
        phrases.append((improved_response.strip()[:120], "expression"))
    return phrases


def track_vocabulary_mastery(
    learner_id: str,
    session_id: str,
    improved_response: str,
    corrections: list[dict[str, Any]],
    db_path: Path | None = None,
) -> None:
    now = utc_now_iso()
    for phrase, category in _extract_key_phrases(improved_response, corrections):
        with db_session(db_path) as conn:
            existing = conn.execute(
                "SELECT id, mastery_level FROM personal_vocabulary WHERE learner_id = ? AND lower(phrase) = lower(?)",
                (learner_id, phrase),
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE personal_vocabulary SET mastery_level = ?, last_practiced_at = ? WHERE id = ?",
                    (min(3, existing["mastery_level"] + 1), now, existing["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO personal_vocabulary (
                        id, learner_id, phrase, category, source_session_id, mastery_level, last_practiced_at
                    ) VALUES (?, ?, ?, ?, ?, 0, ?)
                    """,
                    (str(uuid.uuid4()), learner_id, phrase, category, session_id, now),
                )


def advance_vocabulary_mastery(
    learner_id: str,
    target_sentence: str,
    improvement_score: int,
    db_path: Path | None = None,
) -> None:
    if improvement_score < 70:
        return
    now = utc_now_iso()
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT id, phrase, mastery_level FROM personal_vocabulary WHERE learner_id = ?",
            (learner_id,),
        ).fetchall()
        target_lower = target_sentence.lower()
        for row in rows:
            if row["phrase"].lower() in target_lower or target_lower in row["phrase"].lower():
                conn.execute(
                    "UPDATE personal_vocabulary SET mastery_level = ?, last_practiced_at = ? WHERE id = ?",
                    (min(3, row["mastery_level"] + 1), now, row["id"]),
                )


def get_personal_vocabulary(learner_id: str, db_path: Path | None = None) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, phrase, category, mastery_level, last_practiced_at
            FROM personal_vocabulary
            WHERE learner_id = ?
            ORDER BY mastery_level DESC, last_practiced_at DESC
            LIMIT 15
            """,
            (learner_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def compute_social_motivation(
    learner: dict[str, Any],
    user_context: dict[str, Any],
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Generate interest-group benchmarks, community milestones, streaks, and badges."""
    total = user_context.get("total_sessions", 0)
    streak = user_context.get("streak_days", 0)
    interests = learner.get("interests") or []
    interest_label = interests[0] if interests else "everyday speaking"
    celebration = learner.get("celebration_style", "moderate")
    opt_in = learner.get("community_opt_in", True)

    hour = datetime.now().hour
    time_of_day = (
        "morning" if 6 <= hour < 12
        else "afternoon" if 12 <= hour < 17
        else "evening" if 17 <= hour < 22
        else "night"
    )

    if streak >= 2:
        streak_msg = f"{streak}-day streak! Your '{interest_label}' vocabulary is growing this {time_of_day}."
    elif total >= 1:
        streak_msg = f"Day 1 logged! Come back tomorrow to build a streak around {interest_label}."
    else:
        streak_msg = ""

    badges: list[str] = []
    if total >= 1:
        badges.append("First Bloom")
    if streak >= 3:
        badges.append("Fluency Streak")
    if learner.get("preferred_language") in ("bilingual", "hindi_bridge") and total >= 2:
        badges.append("Hindi Bridge Master")
    if total >= 5:
        badges.append("Consistent Speaker")

    peer_msg = ""
    community_milestone = ""
    if opt_in:
        peer_avg = 10 if interests else (12 if learner.get("goal") == "job_interviews" else 8)
        group_name = f"'{interest_label}' learners" if interests else "Learners with similar goals"
        if total >= peer_avg:
            peer_msg = f"{group_name} average {peer_avg} sessions/month — you're ahead at {total}!"
        elif total >= 1:
            peer_msg = f"{group_name} average {peer_avg} sessions/month — you're building steady momentum at {total}."

        with db_session(db_path) as conn:
            total_community_sessions = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        community_milestone = (
            f"Community pulse: {max(1, total_community_sessions)} speaking sessions completed across SpeakBloom!"
        )

    milestone_msg = ""
    if celebration != "minimal" and total > 0:
        if total >= 10:
            milestone_msg = f"10+ sessions! You've unlocked a {interest_label}-themed mastery milestone."
        elif total >= 5:
            milestone_msg = f"5 sessions completed! Your {interest_label} confidence is visibly budding."
        elif celebration == "enthusiastic" and total >= 1:
            milestone_msg = f"Awesome start on your {interest_label} speaking journey!"

    return {
        "streak_message": streak_msg,
        "peer_benchmark_message": peer_msg,
        "community_milestone": community_milestone,
        "badges": badges,
        "milestone_celebration": milestone_msg,
    }


def adapt_to_signals(
    plan: Any,
    realtime_signals: dict[str, Any] | None,
) -> dict[str, str]:
    """Adjust micro-feedback & practice focus from real-time acoustic/emotional signals."""
    if not realtime_signals:
        return {
            "adjusted_strategy": plan.strategy,
            "practice_focus": getattr(plan, "practice_focus", "grammar"),
            "micro_encouragement": "",
        }
    cue = str(realtime_signals.get("emotional_cue", "steady")).lower()
    pauses = int(realtime_signals.get("pause_count", 0) or 0)
    avg_vol = float(realtime_signals.get("avg_volume", 0.5) or 0.5)

    if cue in ("frustration", "fatigue", "nervous") or pauses >= 3:
        return {
            "adjusted_strategy": "gentle",
            "practice_focus": "fluency",
            "micro_encouragement": "Take your time—pauses are completely natural while thinking in a new language.",
        }
    if avg_vol < 0.12:
        return {
            "adjusted_strategy": plan.strategy,
            "practice_focus": "pronunciation",
            "micro_encouragement": "Try speaking a touch closer to your microphone for clearer voice capture.",
        }
    return {
        "adjusted_strategy": plan.strategy,
        "practice_focus": getattr(plan, "practice_focus", "grammar"),
        "micro_encouragement": "Steady, confident pacing—keep that flow going!",
    }
