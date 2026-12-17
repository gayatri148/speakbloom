"""SQLite database setup and helper queries for SpeakBloom."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .config import get_settings


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def today_iso() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or get_settings().database_path
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS learners (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                comfort_level TEXT NOT NULL,
                preferred_language TEXT NOT NULL,
                goal TEXT NOT NULL,
                difficulty_level TEXT NOT NULL DEFAULT 'beginner',
                feedback_style TEXT NOT NULL DEFAULT 'gentle_encouragement',
                english_variant TEXT NOT NULL DEFAULT 'en-US',
                ai_personality TEXT NOT NULL DEFAULT 'warm_mentor',
                gemini_model TEXT NOT NULL DEFAULT 'gemini-3.5-flash-lite',
                interests TEXT NOT NULL DEFAULT '[]',
                profession TEXT NOT NULL DEFAULT '',
                learning_context TEXT NOT NULL DEFAULT '',
                timezone TEXT NOT NULL DEFAULT 'UTC',
                daily_goal_minutes INTEGER NOT NULL DEFAULT 10,
                vocabulary_focus TEXT NOT NULL DEFAULT '[]',
                avoid_topics TEXT NOT NULL DEFAULT '[]',
                celebration_style TEXT NOT NULL DEFAULT 'moderate',
                community_opt_in INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                learner_id TEXT NOT NULL,
                prompt_topic TEXT NOT NULL,
                transcript TEXT NOT NULL,
                detected_languages TEXT NOT NULL,
                intended_meaning TEXT NOT NULL,
                hesitation_markers TEXT NOT NULL,
                incomplete_sentences TEXT NOT NULL,
                coaching_strategy TEXT NOT NULL,
                vocabulary_level TEXT NOT NULL,
                corrections TEXT NOT NULL,
                alternatives TEXT NOT NULL,
                improved_response TEXT NOT NULL,
                encouragement TEXT NOT NULL,
                hindi_bridge_note TEXT NOT NULL,
                practice_task TEXT NOT NULL,
                repeat_after_me TEXT NOT NULL,
                fluency_score INTEGER NOT NULL,
                clarity_score INTEGER NOT NULL,
                confidence_signal TEXT NOT NULL,
                input_mode TEXT NOT NULL DEFAULT 'text',
                duration_seconds INTEGER NOT NULL DEFAULT 0,
                sync_version INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (learner_id) REFERENCES learners(id)
            );

            CREATE TABLE IF NOT EXISTS recurring_mistakes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                learner_id TEXT NOT NULL,
                category TEXT NOT NULL,
                example_original TEXT NOT NULL,
                example_corrected TEXT NOT NULL,
                occurrence_count INTEGER NOT NULL DEFAULT 1,
                resolved_count INTEGER NOT NULL DEFAULT 0,
                last_seen_at TEXT NOT NULL,
                UNIQUE(learner_id, category)
            );

            CREATE TABLE IF NOT EXISTS practice_attempts (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                learner_id TEXT NOT NULL,
                target_sentence TEXT NOT NULL,
                expression_level TEXT NOT NULL,
                second_transcript TEXT NOT NULL,
                improvements TEXT NOT NULL,
                remaining_tips TEXT NOT NULL,
                next_challenge TEXT NOT NULL,
                improvement_score INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(id),
                FOREIGN KEY (learner_id) REFERENCES learners(id)
            );

            CREATE TABLE IF NOT EXISTS api_usage (
                usage_date TEXT PRIMARY KEY,
                request_count INTEGER NOT NULL DEFAULT 0,
                gemini_calls INTEGER NOT NULL DEFAULT 0,
                fallback_calls INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS learner_memories (
                id TEXT PRIMARY KEY,
                learner_id TEXT NOT NULL,
                memory_type TEXT NOT NULL,
                content TEXT NOT NULL,
                source_topic TEXT NOT NULL DEFAULT '',
                importance INTEGER NOT NULL DEFAULT 2,
                recall_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (learner_id) REFERENCES learners(id)
            );

            CREATE TABLE IF NOT EXISTS personal_vocabulary (
                id TEXT PRIMARY KEY,
                learner_id TEXT NOT NULL,
                phrase TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'expression',
                source_session_id TEXT NOT NULL,
                mastery_level INTEGER NOT NULL DEFAULT 0,
                last_practiced_at TEXT NOT NULL,
                UNIQUE(learner_id, phrase),
                FOREIGN KEY (learner_id) REFERENCES learners(id)
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id TEXT PRIMARY KEY,
                learner_id TEXT NOT NULL,
                action TEXT NOT NULL,
                detail TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sync_queue (
                id TEXT PRIMARY KEY,
                learner_id TEXT NOT NULL,
                operation_type TEXT NOT NULL,
                payload TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                synced_at TEXT,
                FOREIGN KEY (learner_id) REFERENCES learners(id)
            );

            CREATE TABLE IF NOT EXISTS device_info (
                learner_id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL,
                last_sync_at TEXT,
                sync_version INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (learner_id) REFERENCES learners(id)
            );
            """
        )
        # Safe migration for existing SQLite databases
        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(learners)").fetchall()
        }
        migrations = {
            "difficulty_level": "TEXT NOT NULL DEFAULT 'beginner'",
            "feedback_style": "TEXT NOT NULL DEFAULT 'gentle_encouragement'",
            "english_variant": "TEXT NOT NULL DEFAULT 'en-US'",
            "ai_personality": "TEXT NOT NULL DEFAULT 'warm_mentor'",
            "gemini_model": "TEXT NOT NULL DEFAULT 'gemini-3.5-flash-lite'",
            "interests": "TEXT NOT NULL DEFAULT '[]'",
            "profession": "TEXT NOT NULL DEFAULT ''",
            "learning_context": "TEXT NOT NULL DEFAULT ''",
            "timezone": "TEXT NOT NULL DEFAULT 'UTC'",
            "daily_goal_minutes": "INTEGER NOT NULL DEFAULT 10",
            "vocabulary_focus": "TEXT NOT NULL DEFAULT '[]'",
            "avoid_topics": "TEXT NOT NULL DEFAULT '[]'",
            "celebration_style": "TEXT NOT NULL DEFAULT 'moderate'",
            "community_opt_in": "INTEGER NOT NULL DEFAULT 1",
        }
        for col, definition in migrations.items():
            if col not in cols:
                conn.execute(f"ALTER TABLE learners ADD COLUMN {col} {definition}")

        sess_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(sessions)").fetchall()
        }
        if "input_mode" not in sess_cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN input_mode TEXT NOT NULL DEFAULT 'text'")
        if "duration_seconds" not in sess_cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN duration_seconds INTEGER NOT NULL DEFAULT 0")
        if "sync_version" not in sess_cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN sync_version INTEGER NOT NULL DEFAULT 1")
        if "updated_at" not in sess_cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN updated_at TEXT NOT NULL DEFAULT ''")

        conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_sessions_learner_created
                ON sessions(learner_id, created_at);
            CREATE INDEX IF NOT EXISTS idx_practice_learner
                ON practice_attempts(learner_id);
            CREATE INDEX IF NOT EXISTS idx_memories_learner
                ON learner_memories(learner_id);
            CREATE INDEX IF NOT EXISTS idx_vocab_learner
                ON personal_vocabulary(learner_id);
            CREATE INDEX IF NOT EXISTS idx_audit_learner_created
                ON audit_logs(learner_id, created_at);
            """
        )


def check_and_increment_usage(
    *,
    daily_limit: int,
    used_gemini: bool,
    db_path: Path | None = None,
) -> dict[str, int]:
    """Atomically check daily request cap and increment usage inside one IMMEDIATE transaction."""
    day = today_iso()
    g_inc = 1 if used_gemini else 0
    f_inc = 0 if used_gemini else 1
    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            """
            INSERT INTO api_usage (usage_date, request_count, gemini_calls, fallback_calls)
            VALUES (?, 0, 0, 0)
            ON CONFLICT(usage_date) DO NOTHING
            """,
            (day,),
        )
        cur = conn.execute(
            """
            UPDATE api_usage
            SET request_count = request_count + 1,
                gemini_calls = gemini_calls + ?,
                fallback_calls = fallback_calls + ?
            WHERE usage_date = ? AND request_count < ?
            """,
            (g_inc, f_inc, day, daily_limit),
        )
        if cur.rowcount == 0:
            conn.rollback()
            raise PermissionError(
                f"Daily request limit ({daily_limit}) reached. Please try again tomorrow."
            )
        updated = conn.execute(
            "SELECT request_count, gemini_calls, fallback_calls FROM api_usage WHERE usage_date = ?",
            (day,),
        ).fetchone()
        conn.commit()
        return {
            "request_count": updated["request_count"],
            "gemini_calls": updated["gemini_calls"],
            "fallback_calls": updated["fallback_calls"],
            "daily_limit": daily_limit,
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_usage_stats(daily_limit: int, db_path: Path | None = None) -> dict[str, int]:
    day = today_iso()
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT request_count, gemini_calls, fallback_calls FROM api_usage WHERE usage_date = ?",
            (day,),
        ).fetchone()
        if not row:
            return {
                "request_count": 0,
                "gemini_calls": 0,
                "fallback_calls": 0,
                "daily_limit": daily_limit,
            }
        return {
            "request_count": row["request_count"],
            "gemini_calls": row["gemini_calls"],
            "fallback_calls": row["fallback_calls"],
            "daily_limit": daily_limit,
        }


def upsert_recurring_mistake(
    conn: sqlite3.Connection,
    *,
    learner_id: str,
    category: str,
    original: str,
    corrected: str,
) -> None:
    now = utc_now_iso()
    existing = conn.execute(
        "SELECT id FROM recurring_mistakes WHERE learner_id = ? AND category = ?",
        (learner_id, category),
    ).fetchone()
    if existing:
        conn.execute(
            """
            UPDATE recurring_mistakes
            SET occurrence_count = occurrence_count + 1,
                example_original = ?,
                example_corrected = ?,
                last_seen_at = ?
            WHERE id = ?
            """,
            (original, corrected, now, existing["id"]),
        )
    else:
        conn.execute(
            """
            INSERT INTO recurring_mistakes (
                learner_id, category, example_original, example_corrected,
                occurrence_count, resolved_count, last_seen_at
            ) VALUES (?, ?, ?, ?, 1, 0, ?)
            """,
            (learner_id, category, original, corrected, now),
        )


def mark_mistake_resolved(
    conn: sqlite3.Connection,
    *,
    learner_id: str,
    categories_improved: list[str],
) -> None:
    for category in categories_improved:
        conn.execute(
            """
            UPDATE recurring_mistakes
            SET resolved_count = resolved_count + 1
            WHERE learner_id = ? AND category = ?
            """,
            (learner_id, category),
        )


def row_to_learner_dict(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["community_opt_in"] = bool(data.get("community_opt_in", 1))
    for list_col in ("interests", "vocabulary_focus", "avoid_topics"):
        raw = data.get(list_col, "[]")
        if isinstance(raw, str):
            try:
                data[list_col] = json.loads(raw)
            except json.JSONDecodeError:
                data[list_col] = []
    return data


def row_to_session_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "learner_id": row["learner_id"],
        "prompt_topic": row["prompt_topic"],
        "transcript": row["transcript"],
        "detected_languages": json.loads(row["detected_languages"]),
        "intended_meaning": row["intended_meaning"],
        "hesitation_markers": json.loads(row["hesitation_markers"]),
        "incomplete_sentences": json.loads(row["incomplete_sentences"]),
        "coaching_strategy": row["coaching_strategy"],
        "vocabulary_level": row["vocabulary_level"],
        "corrections": json.loads(row["corrections"]),
        "alternatives": json.loads(row["alternatives"]),
        "improved_response": row["improved_response"],
        "encouragement": row["encouragement"],
        "hindi_bridge_note": row["hindi_bridge_note"],
        "practice_task": row["practice_task"],
        "repeat_after_me": json.loads(row["repeat_after_me"]),
        "fluency_score": row["fluency_score"],
        "clarity_score": row["clarity_score"],
        "confidence_signal": row["confidence_signal"],
        "created_at": row["created_at"],
    }
