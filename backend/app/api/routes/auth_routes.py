"""
backend/app/api/routes/auth_routes.py
=====================================
Enterprise Authentication & Session Lifecycle REST Endpoints for ClassVision AI.
"""

from __future__ import annotations

import datetime
from datetime import timezone
import logging
from typing import Any, Dict, List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DBSession

from backend.app.core.deps import get_current_user
from backend.app.core.security import (
    LOCKOUT_DURATION_MINUTES,
    MAX_FAILED_ATTEMPTS,
    Role,
    create_access_token,
    create_refresh_token,
    get_password_hash,
    hash_token,
    validate_password_strength,
    verify_password,
)
from backend.app.database import models
from backend.app.database.db import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["Authentication & User Security"])


class LoginRequest(BaseModel):
    user_id: str = Field(..., description="Institutional User ID (e.g. ADMIN-001, FAC-001, INV-001) or Email")
    password: str = Field(..., description="Account password")
    role: Optional[str] = Field(None, description="Optional role hint (ADMINISTRATOR | FACULTY | INVIGILATOR)")


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_seconds: int = 3600
    user: Dict[str, Any]
    must_change_password: bool = False


class RefreshRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str


class UserProfileResponse(BaseModel):
    id: str
    user_id: str
    name: str
    email: str
    role: str
    department: str
    is_active: bool
    must_change_password: bool
    last_login_at: Optional[str] = None
    permissions: List[str] = []


def _get_role_permissions(role: str) -> List[str]:
    """Returns permission list for given role."""
    if role == Role.ADMINISTRATOR:
        return [
            "MANAGE_STUDENTS", "MANAGE_FACULTY", "MANAGE_INVIGILATORS",
            "MANAGE_DEPARTMENTS", "MANAGE_COURSES", "MANAGE_CLASSROOMS",
            "VIEW_ALL_ATTENDANCE", "MANAGE_EXAMS", "MANAGE_LECTURE_NOTES",
            "VIEW_ALL_REPORTS", "MANAGE_USERS", "VIEW_AUDIT_LOGS", "SYSTEM_SETTINGS"
        ]
    elif role == Role.FACULTY:
        return [
            "VIEW_MY_SUBJECTS", "VIEW_MY_CLASSROOMS", "START_LECTURE_SESSION",
            "SMART_ATTENDANCE", "UPLOAD_LECTURE_VIDEO", "GENERATE_LECTURE_NOTES",
            "PUBLISH_LECTURE_NOTES", "VIEW_MY_STUDENTS", "EXPORT_SUBJECT_REPORTS"
        ]
    elif role == Role.INVIGILATOR:
        return [
            "VIEW_ASSIGNED_EXAMS", "START_EXAM_SESSION", "VERIFY_CANDIDATES",
            "LIVE_EXAM_MONITORING", "REVIEW_DETECTION_EVENTS", "ADD_INVIGILATOR_REMARKS",
            "EXPORT_EXAM_REPORTS"
        ]
    return []


@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest, db: DBSession = Depends(get_db)):
    """
    Authenticates institutional user ID & password.
    Enforces login attempt throttling and account lockout after 5 failed attempts.
    Returns signed JWT access token and refresh token.
    """
    now = datetime.datetime.now(timezone.utc)
    identifier = req.user_id.strip()

    # Query user by user_id or email
    user = (
        db.query(models.User)
        .filter((models.User.user_id == identifier) | (models.User.email == identifier.lower()))
        .first()
    )

    if not user:
        # Constant-time mitigation against timing attacks
        get_password_hash("dummy_fallback_security_probe")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid institutional User ID or password.",
        )

    # Check account lockout
    if user.locked_until and user.locked_until > now:
        remaining_minutes = int((user.locked_until - now).total_seconds() / 60) + 1
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account temporarily locked due to excessive failed attempts. Please retry in {remaining_minutes} minutes.",
        )

    # Verify password
    if not verify_password(req.password, user.hashed_password):
        user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
        if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
            user.locked_until = now + datetime.timedelta(minutes=LOCKOUT_DURATION_MINUTES)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Account locked for {LOCKOUT_DURATION_MINUTES} minutes due to {MAX_FAILED_ATTEMPTS} consecutive failed login attempts.",
            )
        db.commit()
        remaining = MAX_FAILED_ATTEMPTS - user.failed_login_attempts
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid password. {remaining} attempt(s) remaining before temporary lockout.",
        )

    # Optional role check if requested
    if req.role and req.role.upper() != user.role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account is registered as {user.role}, not {req.role}.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account has been deactivated. Please contact the administrator.",
        )

    # Reset failure counters
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now

    # Issue tokens
    token_data = {
        "sub": user.user_id,
        "name": user.name,
        "role": user.role,
        "email": user.email,
        "department": user.department,
    }
    access_token = create_access_token(token_data)
    raw_refresh, refresh_hash, refresh_exp = create_refresh_token(token_data)

    # Store refresh token
    new_rf = models.RefreshToken(
        id=f"rt_{user.user_id}_{uuid.uuid4().hex[:12]}",
        user_id=user.id,
        token_hash=refresh_hash,
        expires_at=refresh_exp,
        revoked=False,
    )
    db.add(new_rf)
    db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        token_type="bearer",
        expires_in_seconds=3600,
        user={
            "id": user.id,
            "user_id": user.user_id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "department": user.department,
            "permissions": _get_role_permissions(user.role),
        },
        must_change_password=bool(user.must_change_password),
    )


@router.post("/refresh")
def refresh_token(req: RefreshRequest, db: DBSession = Depends(get_db)):
    """Rotates refresh token and issues a fresh JWT access token."""
    now = datetime.datetime.now(timezone.utc)
    thash = hash_token(req.refresh_token)

    rf_record = (
        db.query(models.RefreshToken)
        .filter(models.RefreshToken.token_hash == thash, models.RefreshToken.revoked == False)
        .first()
    )

    if not rf_record:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token. Please re-authenticate.",
        )

    exp = rf_record.expires_at
    is_expired = (exp < now) if exp.tzinfo is not None else (exp < now.replace(tzinfo=None))
    if is_expired:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token. Please re-authenticate.",
        )

    user = db.query(models.User).filter(models.User.id == rf_record.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account inactive or not found.",
        )

    # Revoke used token (token rotation)
    rf_record.revoked = True

    # Generate fresh pair
    token_data = {
        "sub": user.user_id,
        "name": user.name,
        "role": user.role,
        "email": user.email,
        "department": user.department,
    }
    new_access = create_access_token(token_data)
    new_raw_rf, new_rf_hash, new_rf_exp = create_refresh_token(token_data)

    new_record = models.RefreshToken(
        id=f"rt_{user.user_id}_{uuid.uuid4().hex[:12]}",
        user_id=user.id,
        token_hash=new_rf_hash,
        expires_at=new_rf_exp,
        revoked=False,
    )
    db.add(new_record)
    db.commit()

    return {
        "access_token": new_access,
        "refresh_token": new_raw_rf,
        "token_type": "bearer",
        "expires_in_seconds": 3600,
    }


@router.get("/me", response_model=UserProfileResponse)
def get_current_user_profile(current_user: models.User = Depends(get_current_user)):
    """Returns profile and role permissions of currently authenticated user."""
    return UserProfileResponse(
        id=current_user.id,
        user_id=current_user.user_id,
        name=current_user.name,
        email=current_user.email,
        role=current_user.role,
        department=current_user.department,
        is_active=current_user.is_active,
        must_change_password=bool(current_user.must_change_password),
        last_login_at=current_user.last_login_at.isoformat() if current_user.last_login_at else None,
        permissions=_get_role_permissions(current_user.role),
    )


@router.post("/change-password")
def change_password(
    req: ChangePasswordRequest,
    current_user: models.User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    """Allows user to change password. Enforces password complexity rules."""
    if not verify_password(req.old_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password entered is incorrect.",
        )

    is_strong, reason = validate_password_strength(req.new_password)
    if not is_strong:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=reason,
        )

    if req.old_password == req.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password cannot be identical to current password.",
        )

    current_user.hashed_password = get_password_hash(req.new_password)
    current_user.must_change_password = False
    current_user.updated_at = datetime.datetime.now(timezone.utc)
    db.commit()

    return {"message": "Password updated successfully. Password change flag cleared."}


@router.post("/logout")
def logout(
    req: RefreshRequest,
    current_user: models.User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    """Revokes refresh token upon logout."""
    thash = hash_token(req.refresh_token)
    db.query(models.RefreshToken).filter(
        models.RefreshToken.token_hash == thash,
        models.RefreshToken.user_id == current_user.id,
    ).update({"revoked": True})
    db.commit()
    return {"message": "Logged out successfully."}
