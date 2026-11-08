"""
backend/app/api/routes/face_recognition_routes.py
=================================================
REST endpoints for Consent-Based Face Recognition, Template Lifecycle,
Biometric Rescan, and Automated Face-Matched Attendance.
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import logging
import time
from typing import Any, Dict, List, Optional

import cv2
from fastapi import APIRouter, Depends, HTTPException, Query
import numpy as np
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DBSession

from backend.app.database import models
from backend.app.database.db import get_db
from backend.app.services.face_recognition_service import face_recognition_service
from backend.app.services.student_registration_service import check_photo_quality, decode_base64_image

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/face", tags=["Face Recognition & Biometrics"])


# -----------------------------------------------------------------------------
# Request & Response Schemas
# -----------------------------------------------------------------------------

class BiometricConsentGrantRequest(BaseModel):
    student_id: str
    authorized_by: str = "STUDENT"
    consent_text: Optional[str] = "I hereby grant consent for ClassVision AI to extract and store mathematical face embedding templates for contactless classroom attendance. I understand I may revoke consent at any time and use QR/ID attendance."
    alternative_method: str = "QR_CODE_CREDENTIAL"


class BiometricConsentRevokeRequest(BaseModel):
    student_id: str
    authorized_by: str = "STUDENT"


class FaceEnrollmentRequest(BaseModel):
    student_id: str
    photo_frontal_base64: str
    photo_left_base64: Optional[str] = None
    photo_right_base64: Optional[str] = None
    authorized_by: str = "STUDENT"
    consent_text: Optional[str] = None


class FaceRescanRequest(BaseModel):
    student_id: str
    photo_frontal_base64: Optional[str] = None
    photo_base64: Optional[str] = None  # Resilient alias for primary frontal photo
    photo_left_base64: Optional[str] = None
    photo_right_base64: Optional[str] = None
    authorized_by: str = "ADMINISTRATOR"
    operator: Optional[str] = None  # Resilient alias for operator
    reason: str = "Routine facial reference update"
    rescan_reason: Optional[str] = None  # Resilient alias for audit justification


class RecognizeFrameRequest(BaseModel):
    photo_base64: str
    session_id: str = "sess_live"
    track_id: str = "track_probe"
    cosine_threshold: float = 0.40
    min_margin: float = 0.08
    min_confirm_frames: int = 1  # 1 for immediate single-frame test, 3 for stream


# -----------------------------------------------------------------------------
# Consent Lifecycle Endpoints
# -----------------------------------------------------------------------------

@router.post("/consent/grant")
def grant_biometric_consent(
    req: BiometricConsentGrantRequest,
    db: DBSession = Depends(get_db),
):
    """
    Records explicit biometric consent for a registered student.
    Enables template generation and facial identification.
    """
    student = db.query(models.Student).filter(models.Student.id == req.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"Student '{req.student_id}' not found.")

    consent = (
        db.query(models.StudentBiometricConsent)
        .filter(models.StudentBiometricConsent.student_id == req.student_id)
        .first()
    )
    now = datetime.now(timezone.utc)
    if not consent:
        consent = models.StudentBiometricConsent(
            id=f"consent_{req.student_id}",
            student_id=req.student_id,
            consent_status="GRANTED",
            consent_version="v1.0-2026",
            consent_text=req.consent_text or "Standard Biometric Consent",
            authorized_by=req.authorized_by,
            institutional_authorization_id="INST-AUTH-2026-CS",
            granted_at=now,
            alternative_method=req.alternative_method,
        )
        db.add(consent)
    else:
        consent.consent_status = "GRANTED"
        consent.revoked_at = None
        consent.authorized_by = req.authorized_by
        consent.updated_at = now

    audit = models.FaceAuditEvent(
        student_id=req.student_id,
        action="CONSENT_GRANTED",
        details={"authorized_by": req.authorized_by, "alternative": req.alternative_method},
        operator=req.authorized_by,
        timestamp=now,
    )
    db.add(audit)
    db.commit()

    return {
        "message": f"Biometric consent granted for {student.name} (Roll: {student.roll_no}).",
        "student_id": student.id,
        "consent_status": "GRANTED",
        "granted_at": consent.granted_at.isoformat() if consent.granted_at else now.isoformat(),
        "alternative_method": consent.alternative_method,
    }


@router.post("/consent/revoke")
def revoke_biometric_consent(
    req: BiometricConsentRevokeRequest,
    db: DBSession = Depends(get_db),
):
    """
    Revokes biometric consent and immediately deactivates all facial templates.
    The student returns to QR/ID card attendance only.
    """
    student = db.query(models.Student).filter(models.Student.id == req.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"Student '{req.student_id}' not found.")

    res = face_recognition_service.revoke_biometric_consent(
        student_id=req.student_id,
        db=db,
        authorized_by=req.authorized_by,
    )
    return {
        "message": f"Biometric consent revoked for {student.name}. Face templates deactivated.",
        "student_id": req.student_id,
        "consent_status": "REVOKED",
        "alternative_available": "QR_CODE_CREDENTIAL",
    }


@router.get("/consent/{student_id}")
def get_biometric_consent_status(
    student_id: str,
    db: DBSession = Depends(get_db),
):
    """Fetches biometric consent status, template count, and audit summary for a student."""
    student = db.query(models.Student).filter(models.Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"Student '{student_id}' not found.")

    consent = (
        db.query(models.StudentBiometricConsent)
        .filter(models.StudentBiometricConsent.student_id == student_id)
        .first()
    )

    templates = (
        db.query(models.FaceTemplateRecord)
        .filter(
            models.FaceTemplateRecord.student_id == student_id,
            models.FaceTemplateRecord.is_active == True,
        )
        .all()
    )

    return {
        "student_id": student.id,
        "name": student.name,
        "roll_no": student.roll_no,
        "consent_status": consent.consent_status if consent else "NOT_ENROLLED",
        "granted_at": consent.granted_at.isoformat() if (consent and consent.granted_at) else None,
        "revoked_at": consent.revoked_at.isoformat() if (consent and consent.revoked_at) else None,
        "active_templates_count": len(templates),
        "active_angles": [t.angle for t in templates],
        "alternative_method": consent.alternative_method if consent else "QR_CODE_CREDENTIAL",
    }


# -----------------------------------------------------------------------------
# Template Enrollment & Rescan Endpoints
# -----------------------------------------------------------------------------

@router.post("/enroll")
def enroll_student_face(
    req: FaceEnrollmentRequest,
    db: DBSession = Depends(get_db),
):
    """
    Enrolls a student into automated face recognition.
    Generates 128-d SFace templates for frontal and optional multi-angle captures.
    """
    student = db.query(models.Student).filter(models.Student.id == req.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"Student '{req.student_id}' not found.")

    images_dict: Dict[str, np.ndarray] = {}
    try:
        frontal_img = decode_base64_image(req.photo_frontal_base64)
        q = check_photo_quality(frontal_img)
        if not q["passed"]:
            raise HTTPException(status_code=400, detail=f"Frontal photo quality check failed: {q['message']}")
        images_dict["frontal"] = frontal_img

        if req.photo_left_base64:
            left_img = decode_base64_image(req.photo_left_base64)
            images_dict["left"] = left_img
        if req.photo_right_base64:
            right_img = decode_base64_image(req.photo_right_base64)
            images_dict["right"] = right_img
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid image data: {str(e)}")

    try:
        res = face_recognition_service.enroll_student_templates(
            student_id=req.student_id,
            images_dict=images_dict,
            db=db,
            authorized_by=req.authorized_by,
            consent_text=req.consent_text or "Biometric face recognition consent",
        )
        return {
            "message": f"Successfully enrolled {student.name} (Roll: {student.roll_no}) in Face Recognition.",
            "data": res,
        }
    except Exception as e:
        logger.error("Face enrollment failed: %s", e)
        raise HTTPException(status_code=500, detail=f"Face enrollment failed: {str(e)}")


@router.post("/rescan")
def rescan_student_face(
    req: FaceRescanRequest,
    db: DBSession = Depends(get_db),
):
    """
    Rescans and updates facial templates for an existing student.
    Validates quality, compares with prior template, and preserves history.
    """
    student = db.query(models.Student).filter(models.Student.id == req.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"Student '{req.student_id}' not found.")

    images_dict: Dict[str, np.ndarray] = {}
    frontal_payload = req.photo_frontal_base64 or req.photo_base64
    operator = req.operator or req.authorized_by or "ADMINISTRATOR"
    reason = req.rescan_reason or req.reason or "Routine facial reference update"

    try:
        if frontal_payload:
            images_dict["frontal"] = decode_base64_image(frontal_payload)
        if req.photo_left_base64:
            images_dict["left"] = decode_base64_image(req.photo_left_base64)
        if req.photo_right_base64:
            images_dict["right"] = decode_base64_image(req.photo_right_base64)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid image data: {str(e)}")

    if not images_dict:
        raise HTTPException(status_code=400, detail="At least one image (frontal, left, or right) must be provided.")

    try:
        res = face_recognition_service.rescan_student_templates(
            student_id=req.student_id,
            images_dict=images_dict,
            db=db,
            authorized_by=operator,
            reason=reason,
        )
        sim_val = 1.0
        if res.get("updated_angles"):
            sim_val = res["updated_angles"][0].get("similarity_with_previous", 1.0)
        return {
            "status": "SUCCESS",
            "message": f"Successfully rescanned facial templates for {student.name}.",
            "data": res,
            "comparative_similarity": sim_val,
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error("Face rescan failed: %s", e)
        raise HTTPException(status_code=500, detail=f"Face rescan error: {str(e)}")


@router.get("/diagnostics")
def get_recognition_diagnostics():
    """
    Returns non-sensitive performance counters and latency metrics (Phase 6).
    Exposes frame rates, success/rejection tallies, and latency without leaking biometric embeddings.
    """
    return face_recognition_service.get_diagnostics()


@router.get("/templates/{student_id}")
def get_student_templates(
    student_id: str,
    db: DBSession = Depends(get_db),
):
    """
    Lists active template metadata for a student.
    Strictly omits raw vector embeddings to prevent privacy leaks.
    """
    student = db.query(models.Student).filter(models.Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    templates = (
        db.query(models.FaceTemplateRecord)
        .filter(models.FaceTemplateRecord.student_id == student_id)
        .order_by(models.FaceTemplateRecord.version.desc())
        .all()
    )

    return {
        "student_id": student.id,
        "name": student.name,
        "roll_no": student.roll_no,
        "templates": [
            {
                "id": t.id,
                "angle": t.angle,
                "version": t.version,
                "model_name": t.model_name,
                "quality_score": t.quality_score,
                "is_active": t.is_active,
                "embedding_hash": t.embedding_hash[:16] + "...",
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in templates
        ],
    }


@router.get("/history/{student_id}")
def get_student_rescan_history(
    student_id: str,
    db: DBSession = Depends(get_db),
):
    """Fetches audit history of facial rescan operations for a student."""
    student = db.query(models.Student).filter(models.Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    rescans = (
        db.query(models.FaceRescanHistory)
        .filter(models.FaceRescanHistory.student_id == student_id)
        .order_by(models.FaceRescanHistory.created_at.desc())
        .all()
    )

    return {
        "student_id": student.id,
        "name": student.name,
        "roll_no": student.roll_no,
        "history": [
            {
                "id": r.id,
                "angle": r.angle,
                "similarity_with_previous": r.similarity_with_previous,
                "quality_score": r.quality_score,
                "approved_by": r.approved_by,
                "reason": r.reason,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rescans
        ],
    }


# -----------------------------------------------------------------------------
# Standalone Recognition & Automated Attendance Endpoint
# -----------------------------------------------------------------------------

@router.post("/recognize-frame")
def recognize_frame_endpoint(
    req: RecognizeFrameRequest,
    db: DBSession = Depends(get_db),
):
    """
    Executes autonomous face recognition on a single camera frame or crop.
    When a student match is confirmed, automatically marks attendance for current session.
    """
    try:
        img = decode_base64_image(req.photo_base64)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid image data: {str(e)}")

    res = face_recognition_service.recognize_face_in_crop(
        frame=img,
        bbox_px=None,
        session_id=req.session_id,
        track_id=req.track_id,
        db=db,
        cosine_threshold=req.cosine_threshold,
        min_margin=req.min_margin,
        min_confirm_frames=req.min_confirm_frames,
    )

    # Log attempt
    attempt = models.FaceRecognitionAttempt(
        id=f"fra_{int(time.time() * 1000)}",
        session_id=req.session_id,
        track_id=req.track_id,
        matched_student_id=res.student_id,
        top_similarity=res.similarity,
        second_similarity=res.second_similarity,
        margin=res.margin,
        consecutive_frames=res.consecutive_frames,
        status=res.status,
    )
    db.add(attempt)

    attendance_marked = False
    if res.matched and res.student_id:
        # Check session attendance and auto-record
        att = (
            db.query(models.StudentAttendance)
            .filter(
                models.StudentAttendance.session_id == req.session_id,
                models.StudentAttendance.student_id == res.student_id,
            )
            .first()
        )
        if not att:
            att = models.StudentAttendance(
                id=f"att_{req.session_id}_{res.student_id}",
                session_id=req.session_id,
                student_id=res.student_id,
                is_present=True,
                verification_status="VERIFIED",
                camera_tracking_status="TRACKED",
                anonymous_track_id=req.track_id,
                teacher_notes="Automatically verified via Face Recognition Engine",
            )
            db.add(att)
            attendance_marked = True
        elif not att.is_present:
            att.is_present = True
            att.verification_status = "VERIFIED"
            att.camera_tracking_status = "TRACKED"
            att.anonymous_track_id = req.track_id
            attendance_marked = True

    db.commit()

    return {
        **res.to_dict(),
        "recognition": res.to_dict(),
        "attendance_automatically_marked": attendance_marked,
        "session_id": req.session_id,
    }


# -----------------------------------------------------------------------------
# System Statistics & Enrollment Seeding
# -----------------------------------------------------------------------------

@router.get("/stats")
def get_face_recognition_stats(db: DBSession = Depends(get_db)):
    """System-wide face recognition statistics for monitoring dashboard."""
    total_students = db.query(models.Student).count()
    consented_count = (
        db.query(models.StudentBiometricConsent)
        .filter(models.StudentBiometricConsent.consent_status == "GRANTED")
        .count()
    )
    active_templates = (
        db.query(models.FaceTemplateRecord)
        .filter(models.FaceTemplateRecord.is_active == True)
        .count()
    )

    return {
        "total_enrolled_students": total_students,
        "biometric_consent_granted": consented_count,
        "active_face_templates": active_templates,
        "face_detector_model": "YuNet (ONNX, 232KB)",
        "face_recognizer_model": "SFace (ONNX, 38.6MB, 128-d L2 vector)",
        "hardware_engine": "OpenCV DNN / CPU & GTX 1650 4GB GPU compatible",
        "default_cosine_threshold": 0.40,
        "default_min_margin": 0.08,
        "min_confirmation_frames": 3,
    }


@router.post("/seed-consented-roster")
def seed_consented_roster(db: DBSession = Depends(get_db)):
    """
    Enrolls all existing registered students who have local reference photos into
    the face recognition system with granted consent.
    Ensures Prashant (stu_18) and peers are ready for live camera testing.
    """
    from backend.app.core.config import REPO_ROOT
    photos_dir = REPO_ROOT / "data" / "student_photos"

    students = db.query(models.Student).filter(models.Student.is_active == True).all()
    enrolled_count = 0

    for stu in students:
        frontal_path = photos_dir / stu.id / "frontal.jpg"
        if not frontal_path.exists():
            continue

        try:
            img = cv2.imread(str(frontal_path))
            if img is None:
                continue

            face_recognition_service.enroll_student_templates(
                student_id=stu.id,
                images_dict={"frontal": img},
                db=db,
                authorized_by=f"{stu.name} (Consent Enrolled)",
                consent_text="Institutional biometric consent for ClassVision AI classroom attendance",
            )
            enrolled_count += 1
        except Exception as e:
            logger.debug("Failed seeding student %s: %s", stu.id, e)

    return {
        "message": f"Successfully enrolled {enrolled_count} students with biometric templates.",
        "enrolled_count": enrolled_count,
    }
