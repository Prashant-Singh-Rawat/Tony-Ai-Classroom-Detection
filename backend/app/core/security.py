"""
backend/app/core/security.py
============================
Enterprise Security & Cryptography Subsystem for ClassVision AI.
Handles:
- Bcrypt password hashing and verification
- JWT Access and Refresh token generation & validation
- Login attempt throttling and account lockout protection
- Password complexity verification
- Role-based permission definitions
"""

from __future__ import annotations

import datetime
from datetime import timezone
import hashlib
import os
import secrets
from typing import Any, Dict, List, Optional, Tuple

import bcrypt
import jwt

# Secret keys for signing tokens
JWT_SECRET_KEY = os.getenv("CLASSVISION_JWT_SECRET", "cv-ai-institutional-enterprise-secret-key-2026-hod-demo")
JWT_REFRESH_SECRET_KEY = os.getenv("CLASSVISION_JWT_REFRESH_SECRET", "cv-ai-institutional-refresh-key-2026-hod-demo")
JWT_ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = 60
REFRESH_TOKEN_EXPIRE_DAYS = 7
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 15


class Role:
    ADMINISTRATOR = "ADMINISTRATOR"
    FACULTY = "FACULTY"
    INVIGILATOR = "INVIGILATOR"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies plaintext password against stored bcrypt hash."""
    try:
        if not plain_password or not hashed_password:
            return False
        pwd_bytes = plain_password.encode("utf-8")[:72]
        hash_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(pwd_bytes, hash_bytes)
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    """Generates bcrypt salt and hash for password."""
    pwd_bytes = password.encode("utf-8")[:72]
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def validate_password_strength(password: str) -> Tuple[bool, str]:
    """
    Enforces university password complexity policy:
    - Minimum 8 characters
    - At least one uppercase letter
    - At least one lowercase letter
    - At least one numeric digit
    - At least one special character
    """
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not any(c.isupper() for c in password):
        return False, "Password must contain at least one uppercase letter."
    if not any(c.islower() for c in password):
        return False, "Password must contain at least one lowercase letter."
    if not any(c.isdigit() for c in password):
        return False, "Password must contain at least one digit."
    if not any(not c.isalnum() for c in password):
        return False, "Password must contain at least one special character."
    return True, "Password meets institutional requirements"


def create_access_token(data: Dict[str, Any], expires_delta: Optional[datetime.timedelta] = None) -> str:
    """Generates short-lived signed JWT access token."""
    to_encode = data.copy()
    now = datetime.datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + datetime.timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "iat": now, "type": "access"})
    return jwt.encode(to_encode, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def create_refresh_token(data: Dict[str, Any], expires_delta: Optional[datetime.timedelta] = None) -> Tuple[str, str, datetime.datetime]:
    """Generates cryptographically random refresh token, its SHA-256 hash, and expiration timestamp."""
    now = datetime.datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + datetime.timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)

    token = secrets.token_urlsafe(64)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    return token, token_hash, expire


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decodes and validates signed JWT access token."""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "access":
            return None
        return payload
    except jwt.PyJWTError:
        return None


def hash_token(token: str) -> str:
    """Computes SHA-256 digest of refresh token string."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
