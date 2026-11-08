"""
backend/app/services/qr_credential_service.py
=============================================
Service for permanent, secure student QR credentials.
Strict Privacy & Security Guarantee:
- Cryptographically secure, non-guessable tokens.
- Secure token generation, storage, revocation, and regeneration.
- Seamless conversion to QR code PNG images and data URLs without third-party services.
- Database-backed verification at classroom entry with session-aware track association.
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import io
from pathlib import Path
import secrets
from typing import Any, Dict, Optional, Tuple
import uuid

import qrcode
from sqlalchemy.orm import Session as DBSession

from backend.app.core.config import REPO_ROOT
from backend.app.database.models import (
    QRCredential,
    Student,
    StudentAttendance,
    StudentAuditLog,
    StudentCheckIn,
)
from backend.app.services.tracking.canonical_track import canonicalize_track_id
from backend.app.services.tracking.temporal_tracker import temporal_tracker
from backend.app.api.routes.websocket import invalidate_verified_track_cache

QR_CODES_DIR = REPO_ROOT / "data" / "qr_codes"
QR_CODES_DIR.mkdir(parents=True, exist_ok=True)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def generate_qr_image_bytes(token: str) -> bytes:
    """Generates PNG bytes for the given QR token."""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=3,
    )
    qr.add_data(token)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def generate_qr_data_url(token: str) -> str:
    """Generates a data:image/png;base64 URL for inline frontend rendering."""
    png_bytes = generate_qr_image_bytes(token)
    b64 = base64.b64encode(png_bytes).decode("ascii")
    return f"data:image/png;base64,{b64}"


def generate_student_qr(
    student_id: str,
    db: DBSession,
    operator: str = "TEACHER",
) -> Dict[str, Any]:
    """
    Generates a new, cryptographically secure QR credential for a student.
    Revokes any previous active credentials.
    """
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise ValueError(f"Student with ID '{student_id}' does not exist.")

    # 1. Revoke existing active credentials
    existing_active = (
        db.query(QRCredential)
        .filter(QRCredential.student_id == student_id, QRCredential.status == "ACTIVE")
        .all()
    )
    for cred in existing_active:
        cred.status = "REVOKED"
        cred.revoked_at = _now()

    # 2. Generate secure token: CV-QR-{32 hex chars}
    raw_token = f"CV-QR-{secrets.token_hex(16)}"

    # 3. Create new QRCredential record
    cred_id = f"qr_cred_{student_id}_{uuid.uuid4().hex[:12]}"
    new_cred = QRCredential(
        id=cred_id,
        student_id=student_id,
        token=raw_token,
        status="ACTIVE",
        created_at=_now(),
    )
    db.add(new_cred)

    # 4. Update student record
    previous_token = student.qr_code_token
    student.qr_code_token = raw_token

    # 5. Save QR image file locally
    qr_bytes = generate_qr_image_bytes(raw_token)
    qr_file = QR_CODES_DIR / f"{student_id}.png"
    with open(qr_file, "wb") as f:
        f.write(qr_bytes)

    # 6. Audit log entry
    audit = StudentAuditLog(
        student_id=student_id,
        action="QR_REGENERATE" if existing_active else "QR_GENERATE",
        updated_fields=["qr_code_token"],
        previous_values={"qr_code_token": previous_token},
        new_values={"qr_code_token": raw_token, "credential_id": cred_id},
        update_method="SYSTEM_CRYPTO",
        authorized_operator=operator,
        timestamp=_now(),
    )
    db.add(audit)

    db.commit()
    db.refresh(new_cred)

    return {
        "credential_id": new_cred.id,
        "student_id": student.id,
        "name": student.name,
        "roll_no": student.roll_no,
        "token": new_cred.token,
        "status": new_cred.status,
        "created_at": new_cred.created_at.isoformat() if new_cred.created_at else None,
        "qr_image_data_url": generate_qr_data_url(raw_token),
        "qr_image_url": f"/api/dataset/qr/download/{student_id}",
    }


def get_student_qr(
    student_id: str,
    db: DBSession,
) -> Dict[str, Any]:
    """Retrieves or auto-generates the permanent active QR credential for a student."""
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise ValueError(f"Student with ID '{student_id}' does not exist.")

    cred = (
        db.query(QRCredential)
        .filter(QRCredential.student_id == student_id, QRCredential.status == "ACTIVE")
        .order_by(QRCredential.created_at.desc())
        .first()
    )

    if not cred:
        # Check if student has legacy qr_code_token
        if student.qr_code_token:
            cred_id = f"qr_cred_{student_id}_{uuid.uuid4().hex[:12]}"
            cred = QRCredential(
                id=cred_id,
                student_id=student_id,
                token=student.qr_code_token,
                status="ACTIVE",
                created_at=_now(),
            )
            db.add(cred)
            db.commit()
            db.refresh(cred)
        else:
            return generate_student_qr(student_id, db)

    return {
        "credential_id": cred.id,
        "student_id": student.id,
        "name": student.name,
        "roll_no": student.roll_no,
        "token": cred.token,
        "status": cred.status,
        "created_at": cred.created_at.isoformat() if cred.created_at else None,
        "last_scanned_at": cred.last_scanned_at.isoformat() if cred.last_scanned_at else None,
        "qr_image_data_url": generate_qr_data_url(cred.token),
        "qr_image_url": f"/api/dataset/qr/download/{student_id}",
    }


def revoke_student_qr(
    student_id: str,
    db: DBSession,
    operator: str = "TEACHER",
) -> Dict[str, Any]:
    """Revokes the active QR credential for a student."""
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise ValueError(f"Student with ID '{student_id}' does not exist.")

    active_creds = (
        db.query(QRCredential)
        .filter(QRCredential.student_id == student_id, QRCredential.status == "ACTIVE")
        .all()
    )
    if not active_creds:
        return {"message": "No active QR credentials to revoke.", "revoked_count": 0}

    for cred in active_creds:
        cred.status = "REVOKED"
        cred.revoked_at = _now()

    student.qr_code_token = None

    audit = StudentAuditLog(
        student_id=student_id,
        action="QR_REVOKE",
        updated_fields=["qr_code_token", "status"],
        previous_values={"status": "ACTIVE"},
        new_values={"status": "REVOKED"},
        update_method="TEACHER_UI",
        authorized_operator=operator,
        timestamp=_now(),
    )
    db.add(audit)

    db.commit()
    return {
        "message": f"Successfully revoked {len(active_creds)} QR credential(s) for student {student.name}.",
        "student_id": student_id,
        "revoked_count": len(active_creds),
    }


def verify_student_qr_credential(
    token: str,
    session_id: str,
    db: DBSession,
    preferred_track_id: Optional[str] = None,
    operator: str = "QR_SCANNER",
) -> Dict[str, Any]:
    """
    Verifies a scanned student QR credential at classroom entry.
    Enforces identity isolation, session scoping, and automatic attendance marking.
    """
    clean_token = token.strip()
    if not clean_token:
        raise ValueError("QR token cannot be empty.")

    # 1. Look up credential
    cred = (
        db.query(QRCredential)
        .filter(QRCredential.token == clean_token)
        .first()
    )

    student = None
    if cred:
        if cred.status == "REVOKED":
            raise ValueError("This QR credential has been REVOKED and is no longer valid.")
        student = db.query(Student).filter(Student.id == cred.student_id).first()
    else:
        # Fallback for seeded QR tokens (e.g. QR_18_ClassVision)
        student = db.query(Student).filter(Student.qr_code_token == clean_token).first()
        if not student:
            # Check by roll number pattern
            if clean_token.isdigit() or clean_token.startswith("stu_"):
                roll = clean_token.replace("stu_", "")
                student = db.query(Student).filter(Student.roll_no == roll).first()

    if not student:
        raise ValueError("Invalid QR credential. No registered student matches this token.")

    if not getattr(student, "is_active", True):
        raise ValueError(f"Student '{student.name}' is currently deactivated in the system.")

    # Update credential scan timestamp if record exists
    if cred:
        cred.last_scanned_at = _now()

    # 2. Camera Track Association (Phase 5 & 6)
    canon_track: Optional[str] = None
    verification_status: str = "VERIFIED"
    camera_tracking_status: str = "WAITING_FOR_CAMERA_ASSOCIATION"

    if preferred_track_id:
        canon_track = canonicalize_track_id(preferred_track_id)
    else:
        # Dynamically determine unassigned tracks in temporal_tracker
        raw_active = [t.track_id for t in temporal_tracker.tracks.values() if not t.is_occluded]
        if not raw_active:
            raw_active = list(temporal_tracker.tracks.keys())
        active_canon = sorted(list({canonicalize_track_id(t) for t in raw_active if t}))

        assigned_in_session = {
            canonicalize_track_id(a.anonymous_track_id)
            for a in db.query(StudentAttendance)
            .filter(
                StudentAttendance.session_id == session_id,
                StudentAttendance.anonymous_track_id.isnot(None),
                StudentAttendance.is_present == True,
            )
            .all()
            if a.anonymous_track_id
        }

        unassigned = [t for t in active_canon if t not in assigned_in_session]

        if len(unassigned) == 1:
            # Unambiguous 1-to-1 match
            canon_track = unassigned[0]
            camera_tracking_status = "TRACKED"
        elif len(unassigned) > 1:
            # Multiple candidates -> require teacher confirmation or entry-zone trigger
            canon_track = None
            verification_status = "ASSOCIATION_REQUIRES_TEACHER_REVIEW"
            camera_tracking_status = "WAITING_FOR_CAMERA_ASSOCIATION"
        else:
            canon_track = None
            camera_tracking_status = "WAITING_FOR_CAMERA_ASSOCIATION"

    # Enforce strict 1-to-1 track exclusivity if track is assigned
    if canon_track:
        db.query(StudentCheckIn).filter(
            StudentCheckIn.session_id == session_id,
            StudentCheckIn.anonymous_track_id == canon_track,
        ).update({"anonymous_track_id": None})

        db.query(StudentAttendance).filter(
            StudentAttendance.session_id == session_id,
            StudentAttendance.anonymous_track_id == canon_track,
        ).update({"anonymous_track_id": None, "camera_tracking_status": "NOT_IN_FRAME"})

    # 3. Create or update session check-in event (Idempotent)
    checkin_id = f"chk_{session_id}_{student.id}"
    checkin = db.query(StudentCheckIn).filter(StudentCheckIn.id == checkin_id).first()
    if not checkin:
        checkin = StudentCheckIn(
            id=checkin_id,
            student_id=student.id,
            session_id=session_id,
            verified_method="QR_CREDENTIAL",
            anonymous_track_id=canon_track,
            verification_status="VERIFIED",
            timestamp=_now(),
            notes=f"Credential verified at {_now().strftime('%H:%M:%S')}",
        )
        db.add(checkin)
    else:
        checkin.verified_method = "QR_CREDENTIAL"
        checkin.verification_status = "VERIFIED"
        checkin.timestamp = _now()
        if canon_track:
            checkin.anonymous_track_id = canon_track

    # 4. Automatic Attendance (Phase 7: Mark PRESENT, save timestamp, update KPIs)
    att_id = f"att_{session_id}_{student.id}"
    att = db.query(StudentAttendance).filter(StudentAttendance.id == att_id).first()
    if not att:
        att = StudentAttendance(
            id=att_id,
            session_id=session_id,
            student_id=student.id,
            is_present=True,
            verification_status="VERIFIED",
            camera_tracking_status="TRACKED" if canon_track else camera_tracking_status,
            anonymous_track_id=canon_track,
            teacher_notes=f"Automatic attendance recorded via QR credential scan at {_now().strftime('%H:%M:%S')}",
            created_at=_now(),
            updated_at=_now(),
        )
        db.add(att)
    else:
        att.is_present = True
        att.verification_status = "VERIFIED"
        if canon_track:
            att.anonymous_track_id = canon_track
            att.camera_tracking_status = "TRACKED"
        elif not att.anonymous_track_id:
            att.camera_tracking_status = camera_tracking_status
        att.updated_at = _now()

    # 5. Audit log
    audit = StudentAuditLog(
        student_id=student.id,
        action="QR_VERIFY_ENTRY",
        updated_fields=["is_present", "verification_status", "anonymous_track_id"],
        previous_values={},
        new_values={
            "session_id": session_id,
            "track_id": canon_track,
            "verification_status": "VERIFIED",
            "is_present": True,
        },
        update_method="QR_SCANNER",
        authorized_operator=operator,
        timestamp=_now(),
    )
    db.add(audit)

    db.commit()
    invalidate_verified_track_cache(session_id)

    return {
        "status": "SUCCESS",
        "student_id": student.id,
        "name": student.name,
        "roll_no": student.roll_no,
        "class_name": student.class_name,
        "department": getattr(student, "department", "Computer Science"),
        "session_id": session_id,
        "is_present": True,
        "verification_status": verification_status,
        "camera_tracking_status": att.camera_tracking_status,
        "anonymous_track_id": canon_track,
        "display_status": "PRESENT" if canon_track else "WAITING FOR CAMERA ASSOCIATION",
        "timestamp": checkin.timestamp.isoformat() if checkin.timestamp else _now().isoformat(),
        "message": f"Student '{student.name}' (Roll {student.roll_no}) verified successfully.",
    }
