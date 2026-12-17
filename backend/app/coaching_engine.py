"""Adaptive Coaching Engine for SpeakBloom.

Decides coaching strategy, correction count, vocabulary difficulty, and Hindi Bridge
activation in the backend using learner profile, hesitation patterns, recurring
mistakes, and multi-session progress — never delegating strategy to Gemini sentiment.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .database import db_session


@dataclass(frozen=True)
class CoachingPlan:
    strategy: str  # "gentle" | "balanced" | "direct"
    max_corrections: int
    vocabulary_level: str  # "simple" | "conversational" | "professional"
    hindi_bridge_active: bool
    difficulty_level: str
    feedback_style: str
    english_variant: str
    ai_personality: str
    gemini_model: str
    practice_focus: str  # "grammar" | "fluency" | "pronunciation"
    confidence_signal: str
    progress_summary: str


def build_coaching_plan(
    *,
    learner: dict[str, Any],
    hesitation_markers: list[str],
    incomplete_sentences: list[str],
    detected_languages: list[str],
    recent_sessions: list[dict[str, Any]],
    recurring_mistakes: list[dict[str, Any]],
    transcript: str = "",
    realtime_signals: dict[str, Any] | None = None,
) -> CoachingPlan:
    comfort = learner.get("comfort_level", "auto")
    preferred_lang = learner["preferred_language"]
    goal = learner["goal"]
    difficulty_level = learner.get("difficulty_level", "beginner")
    feedback_style = learner.get("feedback_style", "gentle_encouragement")
    english_variant = learner.get("english_variant", "en-US")
    ai_personality = learner.get("ai_personality", "warm_mentor")
    gemini_model = learner.get("gemini_model", "gemini-3.5-flash-lite")

    hesitation_count = len(hesitation_markers) + len(incomplete_sentences)
    has_hindi = any(lang.lower() == "hindi" for lang in detected_languages)
    word_count = len(transcript.split())
    hindi_bridge_active = (
        preferred_lang in ("hindi_bridge", "bilingual") or has_hindi
    )

    session_count = len(recent_sessions)
    avg_fluency = (
        round(sum(s["fluency_score"] for s in recent_sessions) / session_count)
        if session_count
        else 0
    )
    is_improving = (
        session_count >= 2
        and recent_sessions[0]["fluency_score"] > recent_sessions[-1]["fluency_score"]
    )

    # Determine coaching strategy primarily from recorded speech signals + history
    if comfort == "auto" or comfort == "building_confidence":
        if hesitation_count >= 1 or has_hindi or (0 < word_count <= 5):
            strategy = "gentle"
            max_corrections = 1
            vocabulary_level = "simple"
        elif word_count >= 7 and hesitation_count == 0 and not has_hindi:
            strategy = "direct"
            max_corrections = 3
            vocabulary_level = (
                "professional"
                if goal in ("job_interviews", "presentations")
                or difficulty_level in ("advanced", "native")
                else "conversational"
            )
        else:
            strategy = "balanced"
            max_corrections = 2
            vocabulary_level = "conversational"
    elif comfort == "nervous_beginner" or hesitation_count >= 3:
        strategy = "gentle"
        max_corrections = 1
        vocabulary_level = "simple"
        if session_count >= 3 and avg_fluency >= 75 and hesitation_count <= 1:
            strategy = "balanced"
            max_corrections = 2
            vocabulary_level = "conversational"
    elif comfort == "confident" and hesitation_count <= 1:
        strategy = "direct"
        max_corrections = 3
        vocabulary_level = (
            "professional"
            if goal in ("job_interviews", "presentations")
            or difficulty_level in ("advanced", "native")
            else "conversational"
        )
    else:
        strategy = "balanced"
        max_corrections = 2
        vocabulary_level = (
            "professional"
            if (goal in ("job_interviews", "presentations") and avg_fluency >= 75)
            or difficulty_level in ("advanced", "native")
            else "conversational"
        )

    # Feedback style, personality & difficulty adjustments
    if feedback_style == "detailed_analysis":
        max_corrections = max(max_corrections, 3)
        if strategy == "gentle":
            strategy = "balanced"
    elif feedback_style == "immediate_corrections":
        max_corrections = max(max_corrections, 2)
        if strategy == "gentle":
            strategy = "balanced"
    elif feedback_style == "gentle_encouragement" and ai_personality == "warm_mentor":
        max_corrections = 1

    if ai_personality in ("crisp_coach", "interview_pro"):
        strategy = "direct" if hesitation_count <= 2 else "balanced"
        max_corrections = max(max_corrections, 2)
    elif ai_personality == "warm_mentor" and feedback_style == "gentle_encouragement":
        if comfort == "auto" and hesitation_count >= 1:
            strategy = "gentle"

    if difficulty_level == "beginner" and strategy == "gentle":
        vocabulary_level = "simple"
    elif difficulty_level in ("advanced", "native") or ai_personality == "interview_pro":
        vocabulary_level = "professional"

    signal_parts = [
        f"profile={comfort}",
        f"difficulty={difficulty_level}",
        f"style={feedback_style}",
        f"variant={english_variant}",
        f"hesitations={hesitation_count}",
        f"sessions={session_count}",
    ]
    if is_improving:
        signal_parts.append("trend=improving")
    if hindi_bridge_active:
        signal_parts.append("hindi_bridge=on")

    confidence_signal = (
        f"Strategy '{strategy}' ({max_corrections} correction(s), {vocabulary_level} vocab) "
        f"from {', '.join(signal_parts)}"
    )

    top_recurring = (
        ", ".join(m["category"] for m in recurring_mistakes[:2])
        if recurring_mistakes
        else "none yet"
    )
    progress_summary = (
        f"{session_count} prior session(s), average fluency {avg_fluency}/100, "
        f"improving={is_improving}, recurring focus: {top_recurring}."
    )

    practice_focus = "grammar"
    if realtime_signals:
        cue = str(realtime_signals.get("emotional_cue", "")).lower()
        pauses = int(realtime_signals.get("pause_count", 0) or 0)
        if cue in ("frustration", "fatigue", "nervous") or pauses >= 3:
            strategy = "gentle"
            max_corrections = 1
            practice_focus = "fluency"
        elif cue == "confident" and strategy == "balanced":
            strategy = "direct"
            practice_focus = "pronunciation" if realtime_signals.get("avg_volume", 1) < 0.15 else "grammar"
    elif hesitation_count >= 2:
        practice_focus = "fluency"

    return CoachingPlan(
        strategy=strategy,
        max_corrections=max_corrections,
        vocabulary_level=vocabulary_level,
        hindi_bridge_active=hindi_bridge_active,
        difficulty_level=difficulty_level,
        feedback_style=feedback_style,
        english_variant=english_variant,
        ai_personality=ai_personality,
        gemini_model=gemini_model,
        practice_focus=practice_focus,
        confidence_signal=confidence_signal,
        progress_summary=progress_summary,
    )


_THEME_STOPWORDS = {
    "i", "me", "my", "am", "is", "are", "was", "were", "the", "a", "an", "and",
    "or", "but", "to", "in", "on", "at", "for", "of", "with", "that", "this",
    "it", "uh", "um", "like", "you", "your", "have", "has", "had", "do", "don't",
    "usually", "actually", "really", "very", "just", "can", "will", "would",
}


def _extract_themes(transcripts: list[str], limit: int = 5) -> list[str]:
    counts: Counter[str] = Counter()
    for text in transcripts:
        for w in re.findall(r"[a-zA-Z]{4,}", text.lower()):
            if w not in _THEME_STOPWORDS:
                counts[w] += 1
    return [word for word, _ in counts.most_common(limit)]


def _compute_streak_days(created_dates: list[str]) -> int:
    days = sorted(
        {
            datetime.fromisoformat(ts).date()
            for ts in created_dates
            if ts
        },
        reverse=True,
    )
    if not days:
        return 0
    streak = 1
    for idx in range(len(days) - 1):
        if (days[idx] - days[idx + 1]).days == 1:
            streak += 1
        else:
            break
    return streak


def _check_milestone(total_sessions: int, trajectory: list[dict[str, Any]]) -> str:
    if total_sessions >= 25:
        return "Full Bloom (25+ sessions)"
    if total_sessions >= 10:
        return "Blooming (10+ sessions)"
    if total_sessions >= 5:
        return "Budding (5+ sessions)"
    if total_sessions >= 2 and trajectory and trajectory[-1]["fluency_score"] > trajectory[0]["fluency_score"]:
        return "Rising Fluency"
    if total_sessions >= 1:
        return "Sprouting"
    return "Seedling"


def build_user_context(learner_id: str, db_path: Path | None = None) -> dict[str, Any]:
    """Assemble rich context from entire history for prompt injection."""
    with db_session(db_path) as conn:
        total_sessions = conn.execute(
            "SELECT COUNT(*) FROM sessions WHERE learner_id = ?", (learner_id,)
        ).fetchone()[0]
        all_mistakes = conn.execute(
            """
            SELECT category, SUM(occurrence_count) AS cnt
            FROM recurring_mistakes
            WHERE learner_id = ?
            GROUP BY category
            """,
            (learner_id,),
        ).fetchall()
        recent_rows = conn.execute(
            "SELECT transcript FROM sessions WHERE learner_id = ? ORDER BY created_at DESC LIMIT 20",
            (learner_id,),
        ).fetchall()
        trend_rows = conn.execute(
            "SELECT fluency_score, created_at FROM sessions WHERE learner_id = ? ORDER BY created_at ASC",
            (learner_id,),
        ).fetchall()

    trajectory = [
        {"fluency_score": r["fluency_score"], "created_at": r["created_at"]}
        for r in trend_rows
    ]
    return {
        "total_sessions": total_sessions,
        "mistake_profile": {m["category"]: m["cnt"] for m in all_mistakes},
        "common_themes": _extract_themes([r["transcript"] for r in recent_rows]),
        "fluency_trajectory": trajectory,
        "milestone_reached": _check_milestone(total_sessions, trajectory),
        "streak_days": _compute_streak_days([t["created_at"] for t in trajectory]),
    }


def auto_adjust_difficulty(
    learner_id: str,
    current_difficulty: str,
    db_path: Path | None = None,
) -> tuple[str, str]:
    """Suggest difficulty change based on last 5 sessions' fluency & clarity."""
    with db_session(db_path) as conn:
        last_5 = conn.execute(
            """
            SELECT fluency_score, clarity_score, vocabulary_level
            FROM sessions
            WHERE learner_id = ?
            ORDER BY created_at DESC
            LIMIT 5
            """,
            (learner_id,),
        ).fetchall()

    if len(last_5) < 2:
        return "maintain", ""

    avg_fluency = sum(s["fluency_score"] for s in last_5) / len(last_5)
    avg_clarity = sum(s["clarity_score"] for s in last_5) / len(last_5)

    order = ["beginner", "intermediate", "advanced", "native"]
    idx = order.index(current_difficulty) if current_difficulty in order else 0

    if avg_fluency >= 85 and avg_clarity >= 85 and idx < len(order) - 1:
        next_lvl = order[idx + 1]
        return (
            "level_up",
            f"You're consistently scoring {round(avg_fluency)}/100 — ready to try {next_lvl.title()} level?",
        )
    if avg_fluency <= 55 and avg_clarity <= 60 and idx > 0:
        prev_lvl = order[idx - 1]
        return (
            "level_down",
            f"Want to ease the pace? Stepping to {prev_lvl.title()} level can make practice feel lighter.",
        )
    return "maintain", ""


def compute_learning_style(
    learner_id: str,
    db_path: Path | None = None,
) -> tuple[dict[str, bool], str]:
    """Detect implicit learning style from session modes, durations, practices, and hours."""
    with db_session(db_path) as conn:
        sessions = conn.execute(
            "SELECT input_mode, duration_seconds, created_at FROM sessions WHERE learner_id = ?",
            (learner_id,),
        ).fetchall()
        practice_cnt = conn.execute(
            "SELECT COUNT(*) FROM practice_attempts WHERE learner_id = ?",
            (learner_id,),
        ).fetchone()[0]

    total = len(sessions)
    if total == 0:
        return (
            {
                "prefers_audio": False,
                "prefers_text": False,
                "short_sessions": False,
                "deep_practice": False,
                "morning_learner": False,
                "night_learner": False,
            },
            "",
        )

    audio_sessions = sum(1 for s in sessions if s["input_mode"] == "audio")
    text_sessions = sum(1 for s in sessions if s["input_mode"] == "text")
    durations = [s["duration_seconds"] for s in sessions if s["duration_seconds"] > 0]
    avg_dur = (sum(durations) / len(durations)) if durations else 0

    hours = []
    for s in sessions:
        try:
            hours.append(datetime.fromisoformat(s["created_at"]).astimezone(timezone.utc).hour)
        except ValueError:
            pass

    morning_hits = sum(1 for h in hours if 6 <= h <= 11)
    night_hits = sum(1 for h in hours if 20 <= h <= 23)

    signals = {
        "prefers_audio": (audio_sessions / total) > 0.7,
        "prefers_text": (text_sessions / total) > 0.7,
        "short_sessions": bool(durations) and avg_dur < 60,
        "deep_practice": (practice_cnt / total) > 2,
        "morning_learner": bool(hours) and (morning_hits / len(hours)) >= 0.5,
        "night_learner": bool(hours) and (night_hits / len(hours)) >= 0.5,
    }

    if signals["night_learner"]:
        nudge = "Wind down with a quick 2-minute speaking practice."
    elif signals["morning_learner"]:
        nudge = "Great morning momentum—start your day with one crisp phrase."
    elif signals["deep_practice"]:
        nudge = "You love refining details—check Practice Lab for your next level-up."
    elif signals["prefers_audio"]:
        nudge = "Voice-first learner: your mic is ready whenever you are."
    else:
        nudge = ""

    return signals, nudge
