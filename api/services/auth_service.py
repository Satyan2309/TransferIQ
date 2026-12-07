from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import HTTPException, Request, Response, status

from api.db import DATA_DIR, get_db


SESSION_COOKIE_NAME = "transferiq_session"
OAUTH_STATE_COOKIE_NAME = "transferiq_oauth_state"
JWT_TTL_SECONDS = 7 * 24 * 60 * 60
OAUTH_STATE_TTL_SECONDS = 10 * 60
RATE_LIMIT_WINDOW_SECONDS = 5 * 60
RATE_LIMIT_MAX_ATTEMPTS = 10

_SECRET_PATH = DATA_DIR / ".jwt_secret"
_RATE_LOCK = threading.Lock()
_FAILED_ATTEMPTS: dict[str, list[float]] = {}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def _get_jwt_secret() -> bytes:
    env_secret = os.getenv("TRANSFERIQ_JWT_SECRET", "").strip()
    if env_secret:
        return env_secret.encode("utf-8")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if _SECRET_PATH.exists():
        secret_text = _SECRET_PATH.read_text(encoding="utf-8").strip()
        if len(secret_text) >= 32:
            return secret_text.encode("utf-8")

    generated = secrets.token_urlsafe(48)
    _SECRET_PATH.write_text(generated, encoding="utf-8")
    return generated.encode("utf-8")


def hash_password(password: str) -> str:
    """Hash a password using memory-hard scrypt with a random 16-byte salt."""
    salt = secrets.token_bytes(16)
    n, r, p = 16384, 8, 1
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=64,
    )
    return f"scrypt${n}${r}${p}${_b64u_encode(salt)}${_b64u_encode(derived)}"


def verify_password(password: str, stored_hash: str | None) -> bool:
    if not stored_hash or not stored_hash.startswith("scrypt$"):
        return False
    try:
        _, n_s, r_s, p_s, salt_b64, dk_b64 = stored_hash.split("$", 5)
        salt = _b64u_decode(salt_b64)
        expected = _b64u_decode(dk_b64)
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n_s),
            r=int(r_s),
            p=int(p_s),
            dklen=len(expected),
        )
        return hmac.compare_digest(derived, expected)
    except Exception:
        return False


def validate_password_strength(password: str) -> None:
    if len(password) < 8 or len(password) > 128:
        raise ValueError("Password must be between 8 and 128 characters.")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValueError(
            "Password must include at least one letter and one number."
        )


def create_jwt(payload: dict[str, Any], ttl_seconds: int = JWT_TTL_SECONDS) -> str:
    now = int(time.time())
    full_payload = {
        **payload,
        "iat": now,
        "exp": now + ttl_seconds,
        "jti": payload.get("jti") or secrets.token_urlsafe(16),
    }
    header = _b64u_encode(
        json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8")
    )
    body = _b64u_encode(
        json.dumps(full_payload, separators=(",", ":")).encode("utf-8")
    )
    signing_input = f"{header}.{body}".encode("ascii")
    sig = hmac.new(_get_jwt_secret(), signing_input, hashlib.sha256).digest()
    return f"{header}.{body}.{_b64u_encode(sig)}"


def decode_jwt(token: str) -> dict[str, Any]:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Malformed token")
        header_b64, body_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{body_b64}".encode("ascii")
        expected_sig = hmac.new(
            _get_jwt_secret(), signing_input, hashlib.sha256
        ).digest()
        provided_sig = _b64u_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            raise ValueError("Invalid token signature")

        payload = json.loads(_b64u_decode(body_b64).decode("utf-8"))
        exp = int(payload.get("exp", 0))
        if exp <= int(time.time()):
            raise ValueError("Token expired")

        jti = payload.get("jti")
        if jti:
            with get_db() as conn:
                revoked = conn.execute(
                    "SELECT 1 FROM revoked_tokens WHERE jti = ?",
                    (jti,),
                ).fetchone()
                if revoked:
                    raise ValueError("Token has been revoked")

        return payload
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required or session expired.",
        ) from exc


def revoke_token(token: str) -> None:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return
        payload = json.loads(_b64u_decode(parts[1]).decode("utf-8"))
        jti = payload.get("jti")
        exp = int(payload.get("exp", time.time()))
        if not jti:
            return
        with get_db() as conn:
            conn.execute("DELETE FROM revoked_tokens WHERE expires_at < ?", (int(time.time()),))
            conn.execute(
                "INSERT OR IGNORE INTO revoked_tokens (jti, expires_at) VALUES (?, ?)",
                (jti, exp),
            )
    except Exception:
        pass


def check_rate_limit(key: str) -> None:
    now = time.time()
    cutoff = now - RATE_LIMIT_WINDOW_SECONDS
    with _RATE_LOCK:
        attempts = [t for t in _FAILED_ATTEMPTS.get(key, []) if t > cutoff]
        _FAILED_ATTEMPTS[key] = attempts
        if len(attempts) >= RATE_LIMIT_MAX_ATTEMPTS:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed authentication attempts. Please try again in 5 minutes.",
                headers={"Retry-After": str(RATE_LIMIT_WINDOW_SECONDS)},
            )


def record_failed_attempt(key: str) -> None:
    now = time.time()
    cutoff = now - RATE_LIMIT_WINDOW_SECONDS
    with _RATE_LOCK:
        attempts = [t for t in _FAILED_ATTEMPTS.get(key, []) if t > cutoff]
        attempts.append(now)
        _FAILED_ATTEMPTS[key] = attempts


def clear_failed_attempts(key: str) -> None:
    with _RATE_LOCK:
        _FAILED_ATTEMPTS.pop(key, None)


def _serialize_user(row: Any) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "email": row["email"],
        "full_name": row["full_name"],
        "auth_provider": row["auth_provider"],
        "avatar_url": row["avatar_url"],
        "role": row["role"],
        "preferred_club": row["preferred_club"],
        "has_password": bool(row["password_hash"]),
        "created_at": row["created_at"],
        "last_login_at": row["last_login_at"],
    }


def set_session_cookie(response: Response, user: dict[str, Any]) -> str:
    token = create_jwt(
        {
            "sub": str(user["id"]),
            "email": user["email"],
            "role": user["role"],
        }
    )
    is_prod = os.getenv("TRANSFERIQ_ENV", "dev").lower() == "production"
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=is_prod,
        max_age=JWT_TTL_SECONDS,
        path="/",
    )
    return token


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")


def register_local_user(
    email: str,
    password: str,
    full_name: str,
    role: str = "scout",
    preferred_club: str = "Global Market",
) -> dict[str, Any]:
    norm_email = email.strip().lower()
    clean_name = full_name.strip()
    if len(clean_name) < 2:
        raise ValueError("Full name must be at least 2 characters.")
    validate_password_strength(password)

    allowed_roles = {"scout", "analyst", "director"}
    clean_role = role if role in allowed_roles else "scout"
    clean_club = (preferred_club or "Global Market").strip()[:80] or "Global Market"

    pw_hash = hash_password(password)
    now = _utc_now_iso()

    with get_db() as conn:
        existing = conn.execute(
            "SELECT id, auth_provider FROM users WHERE email = ?",
            (norm_email,),
        ).fetchone()
        if existing:
            raise ValueError("An account with this email already exists.")

        cursor = conn.execute(
            """
            INSERT INTO users (
                email, full_name, password_hash, auth_provider,
                role, preferred_club, is_active, created_at, last_login_at
            ) VALUES (?, ?, ?, 'local', ?, ?, 1, ?, ?)
            """,
            (norm_email, clean_name, pw_hash, clean_role, clean_club, now, now),
        )
        row = conn.execute(
            "SELECT * FROM users WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()

    return _serialize_user(row)


def authenticate_local_user(email: str, password: str, client_ip: str) -> dict[str, Any]:
    norm_email = email.strip().lower()
    rate_key = f"{client_ip}:{norm_email}"
    check_rate_limit(rate_key)

    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (norm_email,),
        ).fetchone()

    if not row or not row["is_active"]:
        record_failed_attempt(rate_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not row["password_hash"]:
        record_failed_attempt(rate_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This account uses Google Sign-In. Please continue with Google.",
        )

    if not verify_password(password, row["password_hash"]):
        record_failed_attempt(rate_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    clear_failed_attempts(rate_key)
    now = _utc_now_iso()
    with get_db() as conn:
        conn.execute(
            "UPDATE users SET last_login_at = ? WHERE id = ?",
            (now, row["id"]),
        )
        updated = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()

    return _serialize_user(updated)


def update_user_profile(
    user_id: int,
    full_name: str | None = None,
    preferred_club: str | None = None,
    role: str | None = None,
) -> dict[str, Any]:
    allowed_roles = {"scout", "analyst", "director"}
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found.")

        new_name = full_name.strip() if full_name and len(full_name.strip()) >= 2 else row["full_name"]
        new_club = (
            preferred_club.strip()[:80]
            if preferred_club and preferred_club.strip()
            else row["preferred_club"]
        )
        new_role = role if role in allowed_roles else row["role"]

        conn.execute(
            "UPDATE users SET full_name = ?, preferred_club = ?, role = ? WHERE id = ?",
            (new_name, new_club, new_role, user_id),
        )
        updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    return _serialize_user(updated)


def change_user_password(
    user_id: int,
    new_password: str,
    current_password: str | None = None,
) -> None:
    validate_password_strength(new_password)
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found.")

        if row["password_hash"]:
            if not current_password or not verify_password(current_password, row["password_hash"]):
                raise ValueError("Current password is incorrect.")

        new_hash = hash_password(new_password)
        new_provider = "both" if row["google_sub"] else "local"
        conn.execute(
            "UPDATE users SET password_hash = ?, auth_provider = ? WHERE id = ?",
            (new_hash, new_provider, user_id),
        )


def _extract_token(request: Request) -> str | None:
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


def get_current_user(request: Request) -> dict[str, Any]:
    token = _extract_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    payload = decode_jwt(token)
    user_id = int(payload["sub"])
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE id = ? AND is_active = 1",
            (user_id,),
        ).fetchone()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )
    return _serialize_user(row)


def get_optional_user(request: Request) -> dict[str, Any] | None:
    token = _extract_token(request)
    if not token:
        return None
    try:
        return get_current_user(request)
    except HTTPException:
        return None


# ---------------------------------------------------------------------------
# Google OAuth 2.0 + PKCE helpers
# ---------------------------------------------------------------------------

def get_google_oauth_config() -> dict[str, str]:
    return {
        "client_id": os.getenv("GOOGLE_CLIENT_ID", "").strip(),
        "client_secret": os.getenv("GOOGLE_CLIENT_SECRET", "").strip(),
        "redirect_uri": os.getenv(
            "GOOGLE_REDIRECT_URI",
            "http://localhost:3000/api/v1/auth/google/callback",
        ).strip(),
        "frontend_url": os.getenv("FRONTEND_URL", "http://localhost:3000").strip().rstrip("/"),
    }


def is_google_oauth_enabled() -> bool:
    cfg = get_google_oauth_config()
    return bool(cfg["client_id"] and cfg["client_secret"])


def build_google_login_redirect() -> tuple[str, str]:
    cfg = get_google_oauth_config()
    if not cfg["client_id"] or not cfg["client_secret"]:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured on the server (missing GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET).",
        )

    state = secrets.token_urlsafe(24)
    code_verifier = secrets.token_urlsafe(48)
    code_challenge = _b64u_encode(
        hashlib.sha256(code_verifier.encode("ascii")).digest()
    )

    signed_state = create_jwt(
        {"state": state, "verifier": code_verifier},
        ttl_seconds=OAUTH_STATE_TTL_SECONDS,
    )

    params = urllib.parse.urlencode(
        {
            "client_id": cfg["client_id"],
            "redirect_uri": cfg["redirect_uri"],
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "access_type": "online",
            "prompt": "select_account",
        }
    )
    auth_url = f"https://accounts.google.com/o/oauth2/v2/auth?{params}"
    return auth_url, signed_state


def exchange_google_callback(
    code: str,
    state: str,
    state_cookie: str | None,
) -> dict[str, Any]:
    if not state_cookie:
        raise HTTPException(status_code=400, detail="Missing OAuth state cookie.")

    state_payload = decode_jwt(state_cookie)
    expected_state = state_payload.get("state", "")
    code_verifier = state_payload.get("verifier", "")

    if not expected_state or not hmac.compare_digest(expected_state, state):
        raise HTTPException(status_code=400, detail="Invalid OAuth CSRF state.")

    cfg = get_google_oauth_config()
    token_data = urllib.parse.urlencode(
        {
            "code": code,
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "redirect_uri": cfg["redirect_uri"],
            "grant_type": "authorization_code",
            "code_verifier": code_verifier,
        }
    ).encode("utf-8")

    token_req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=token_data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(token_req, timeout=10) as resp:
            token_json = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise HTTPException(
            status_code=400,
            detail="Failed to exchange Google authorization code.",
        ) from exc

    access_token = token_json.get("access_token")
    if not access_token:
        raise HTTPException(status_code=400, detail="Google did not return an access token.")

    userinfo_req = urllib.request.Request(
        "https://openidconnect.googleapis.com/v1/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(userinfo_req, timeout=10) as resp:
            userinfo = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise HTTPException(
            status_code=400,
            detail="Failed to retrieve Google user profile.",
        ) from exc

    email = str(userinfo.get("email", "")).strip().lower()
    email_verified = bool(userinfo.get("email_verified"))
    google_sub = str(userinfo.get("sub", "")).strip()
    full_name = str(userinfo.get("name") or email.split("@")[0] or "Scout User").strip()
    avatar_url = userinfo.get("picture")

    if not email or not email_verified or not google_sub:
        raise HTTPException(
            status_code=400,
            detail="Google account must have a verified email address.",
        )

    now = _utc_now_iso()
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE google_sub = ? OR email = ?",
            (google_sub, email),
        ).fetchone()

        if row:
            new_provider = "both" if row["password_hash"] else "google"
            conn.execute(
                """
                UPDATE users
                SET google_sub = ?,
                    avatar_url = COALESCE(?, avatar_url),
                    auth_provider = ?,
                    last_login_at = ?
                WHERE id = ?
                """,
                (google_sub, avatar_url, new_provider, now, row["id"]),
            )
            updated = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
        else:
            cursor = conn.execute(
                """
                INSERT INTO users (
                    email, full_name, password_hash, auth_provider, google_sub,
                    avatar_url, role, preferred_club, is_active, created_at, last_login_at
                ) VALUES (?, ?, NULL, 'google', ?, ?, 'scout', 'Global Market', 1, ?, ?)
                """,
                (email, full_name, google_sub, avatar_url, now, now),
            )
            updated = conn.execute(
                "SELECT * FROM users WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()

    return _serialize_user(updated)
