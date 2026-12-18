"""
backend/core/security.py - Authentication, Password Hashing, JWT & Rate Limiting
===============================================================================
Uses bcrypt for password hashing (with transparent migration from legacy SHA-256),
HMAC-SHA256 JWT tokens, FastAPI dependency injection, and sliding-window rate limits.
"""

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from collections import defaultdict, deque
from typing import Any, Dict, Optional

import bcrypt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from config import JWT_SECRET, AUTH_RATE_LIMIT_PER_MIN, AI_RATE_LIMIT_PER_MIN


# ------------------------------------------------------------------
# Password Hashing (bcrypt + legacy SHA-256 migration support)
# ------------------------------------------------------------------
def hash_password_bcrypt(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12))
    return hashed.decode("utf-8")


def legacy_sha256_hash(password: str) -> str:
    """Legacy static-salt SHA-256 hash retained only to migrate existing accounts."""
    return hashlib.sha256((password + "social_ai_salt_123").encode("utf-8")).hexdigest()


def verify_password(password: str, stored_hash: str) -> tuple[bool, bool]:
    """
    Verify password against stored hash.
    Returns (is_valid, needs_rehash_to_bcrypt).
    """
    if not stored_hash:
        return False, False
    if stored_hash.startswith("$2"):
        try:
            ok = bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))
            return ok, False
        except ValueError:
            return False, False
    # Legacy SHA-256 check
    if hmac.compare_digest(legacy_sha256_hash(password), stored_hash):
        return True, True
    return False, False


# ------------------------------------------------------------------
# Minimal RFC-7519 HS256 JWT Implementation (zero extra binary deps)
# ------------------------------------------------------------------
def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(payload: Dict[str, Any], expires_hours: int = 72) -> str:
    """Create a signed HS256 JWT access token."""
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    body = {
        **payload,
        "iat": now,
        "exp": now + expires_hours * 3600,
    }
    h_seg = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_seg = _b64url_encode(json.dumps(body, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_seg}.{p_seg}".encode("ascii")
    sig = hmac.new(JWT_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_seg}.{p_seg}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify signature and expiry of an HS256 JWT token."""
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        h_seg, p_seg, sig_seg = parts
        signing_input = f"{h_seg}.{p_seg}".encode("ascii")
        expected_sig = hmac.new(JWT_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
        actual_sig = _b64url_decode(sig_seg)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None
        payload = json.loads(_b64url_decode(p_seg).decode("utf-8"))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def generate_token(length: int = 24) -> str:
    """Generate a URL-safe random token for email verification / password reset."""
    return secrets.token_urlsafe(length)


# ------------------------------------------------------------------
# Sliding-Window Rate Limiter
# ------------------------------------------------------------------
class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-key sliding-window rate limiter."""

    def __init__(self):
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded ({limit} requests per {window_seconds}s). Please wait and retry."
                )
            q.append(now)


rate_limiter = SlidingWindowRateLimiter()


def limit_auth_requests(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"auth:{client_ip}", AUTH_RATE_LIMIT_PER_MIN, 60)


def limit_ai_requests(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"ai:{client_ip}", AI_RATE_LIMIT_PER_MIN, 60)


# ------------------------------------------------------------------
# FastAPI Auth Dependencies
# ------------------------------------------------------------------
_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> Dict[str, Any]:
    """
    Resolve the active user. If a Bearer token is supplied, validate it;
    otherwise return the default local workspace user (no login required).
    """
    from backend.database import get_or_create_default_user, get_user_by_id

    if not credentials or not credentials.credentials:
        return get_or_create_default_user()

    payload = decode_access_token(credentials.credentials)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token."
        )
    user = get_user_by_id(int(payload["sub"]))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found."
        )
    return user


def require_editor(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """Block viewer-only users from mutating posts or schedules."""
    if user.get("role") == "viewer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Viewer role cannot modify content or schedules."
        )
    return user
