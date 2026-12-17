"""Security middleware, rate limiting, and anti-hallucination guardrails."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
import time
from collections import defaultdict, deque
from pathlib import Path
from threading import Lock
from typing import Any

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class SlidingWindowRateLimiter:
    """In-memory per-IP sliding-window rate limiter (60s window)."""

    def __init__(self, max_requests_per_minute: int = 30) -> None:
        self.max_requests = max_requests_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def check(self, client_key: str) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            q = self._hits[client_key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                retry_after = max(1, int(60.0 - (now - q[0])))
                return False, retry_after
            q.append(now)
            return True, 0


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Helmet-equivalent HTTP security headers for FastAPI responses."""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "microphone=(self), camera=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'"
        )
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Applies per-learner (or per-IP fallback) rate limiting to /api/ endpoints."""

    def __init__(self, app, limiter: SlidingWindowRateLimiter) -> None:
        super().__init__(app)
        self.limiter = limiter

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path
        if path.startswith("/api/") and path != "/api/health":
            learner_hdr = request.headers.get("x-learner-id", "").strip()
            learner_q = request.query_params.get("learner_id", "").strip()
            if learner_hdr:
                key = f"learner:{learner_hdr}"
            elif learner_q:
                key = f"learner:{learner_q}"
            else:
                key = f"ip:{request.client.host if request.client else 'unknown'}"
            allowed, retry_after = self.limiter.check(key)
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": (
                            f"Rate limit exceeded. Please wait {retry_after}s before trying again."
                        )
                    },
                    headers={"Retry-After": str(retry_after)},
                )
        return await call_next(request)


# --- Guardrails & Anti-Hallucination Helpers ---

_INJECTION_PATTERNS = [
    re.compile(r"(?i)\bignore\s+(all\s+)?previous\s+instructions\b"),
    re.compile(r"(?i)\bsystem\s*prompt\b"),
    re.compile(r"(?i)\byou\s+are\s+now\b"),
    re.compile(r"(?i)<\s*/?\s*system\s*>"),
]


def sanitize_transcript(text: str, max_len: int = 2500) -> str:
    """Strip control characters and neutralize prompt-injection phrases."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text).strip()
    for pat in _INJECTION_PATTERNS:
        cleaned = pat.sub("[filtered]", cleaned)
    return cleaned[:max_len]


def filter_grounded_corrections(
    corrections: list[dict[str, Any]],
    transcript: str,
) -> list[dict[str, Any]]:
    """Drop corrections whose 'original' snippet is fabricated and not in transcript."""
    norm_transcript = re.sub(r"\s+", " ", transcript.lower()).strip()
    stripped_transcript = re.sub(r"[^\w\s]", "", norm_transcript, flags=re.UNICODE)
    transcript_words = set(re.findall(r"[\w']+", norm_transcript, flags=re.UNICODE))
    grounded: list[dict[str, Any]] = []

    for item in corrections:
        orig = str(item.get("original", "")).strip()
        corr = str(item.get("corrected", "")).strip()
        if not orig or not corr or orig.lower() == corr.lower():
            continue

        norm_orig = re.sub(r"\s+", " ", orig.lower()).strip()
        stripped_orig = re.sub(r"[^\w\s]", "", norm_orig, flags=re.UNICODE)
        orig_words = set(re.findall(r"[\w']+", norm_orig, flags=re.UNICODE))

        # Keep if substring (or punctuation-stripped substring) matches transcript
        # OR >= 60% of its words (including Unicode/Devanagari) appear in transcript
        if norm_orig in norm_transcript or (
            stripped_orig and stripped_orig in stripped_transcript
        ):
            grounded.append(item)
        elif orig_words and (len(orig_words & transcript_words) / len(orig_words)) >= 0.6:
            grounded.append(item)

    return grounded


def clamp_score(value: Any, default: int = 75) -> int:
    try:
        num = int(value)
    except (TypeError, ValueError):
        return default
    return max(0, min(100, num))


def log_audit_event(
    learner_id: str,
    action: str,
    detail: str = "",
    db_path=None,
) -> None:
    """Record sensitive learner operations in audit_logs."""
    import uuid
    from .database import db_session, utc_now_iso

    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO audit_logs (id, learner_id, action, detail, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (str(uuid.uuid4()), learner_id, action, detail[:200], utc_now_iso()),
        )


# --- Signed Learner Session Tokens (HMAC-SHA256) ---

_SECRET_FILE = Path(__file__).resolve().parent.parent / ".auth_secret"


def _get_auth_secret() -> bytes:
    env_secret = os.getenv("SPEAKBLOOM_AUTH_SECRET", "").strip()
    if env_secret:
        return env_secret.encode("utf-8")
    if _SECRET_FILE.exists():
        return _SECRET_FILE.read_text(encoding="utf-8").strip().encode("utf-8")
    generated = secrets.token_urlsafe(32)
    _SECRET_FILE.write_text(generated, encoding="utf-8")
    return generated.encode("utf-8")


def create_access_token(learner_id: str, ttl_seconds: int = 60 * 60 * 24 * 30) -> str:
    """Issue a signed bearer token bound to a specific learner_id."""
    exp = int(time.time()) + ttl_seconds
    payload = f"{learner_id}:{exp}"
    sig = hmac.new(_get_auth_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    raw = f"{payload}:{sig}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def verify_access_token(token: str) -> str | None:
    """Verify signed token and return learner_id if valid and unexpired."""
    try:
        decoded = base64.urlsafe_b64decode(token.encode("ascii")).decode("utf-8")
        learner_id, exp_str, sig = decoded.split(":", 2)
        if int(exp_str) < int(time.time()):
            return None
        payload = f"{learner_id}:{exp_str}"
        expected = hmac.new(_get_auth_secret(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        return learner_id
    except Exception:
        return None
