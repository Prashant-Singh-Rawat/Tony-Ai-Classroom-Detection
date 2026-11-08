"""
backend/app/core/deps.py
========================
FastAPI Dependencies for Role-Based Access Control and Token Validation.
"""

from __future__ import annotations

from typing import Optional
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session as DBSession

from backend.app.core.security import Role, decode_access_token
from backend.app.database.db import get_db
from backend.app.database import models

security_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security_bearer),
    db: DBSession = Depends(get_db),
) -> models.User:
    """
    Extracts and validates JWT Bearer token from request Authorization header.
    Returns authenticated active User model or raises HTTP 401.
    """
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token payload.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(models.User).filter(models.User.user_id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account has been deactivated. Please contact administrator.",
        )

    return user


def require_admin(current_user: models.User = Depends(get_current_user)) -> models.User:
    """Restricts endpoint strictly to users with ADMINISTRATOR role."""
    if current_user.role != Role.ADMINISTRATOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: Administrator privileges required.",
        )
    return current_user


def require_faculty(current_user: models.User = Depends(get_current_user)) -> models.User:
    """Restricts endpoint to users with FACULTY or ADMINISTRATOR role."""
    if current_user.role not in (Role.FACULTY, Role.ADMINISTRATOR):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: Faculty privileges required.",
        )
    return current_user


def require_invigilator(current_user: models.User = Depends(get_current_user)) -> models.User:
    """Restricts endpoint to users with INVIGILATOR or ADMINISTRATOR role."""
    if current_user.role not in (Role.INVIGILATOR, Role.ADMINISTRATOR):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: Examination Invigilator privileges required.",
        )
    return current_user

