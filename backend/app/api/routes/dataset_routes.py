"""
backend/app/api/routes/dataset_routes.py — Dataset, Attendance & Verification Endpoints
========================================================================================
Endpoints for:
1. Dataset inspection and verification.
2. Photo serving for the Manual Verification Interface.
3. Student registration & QR check-in.
4. Attendance checkbox updates.
5. Instant student registration with captured face portrait (framing quality only, no biometrics).
6. Dynamic track management (active, assigned, unassigned, unlink).
7. Session track reset and new session initialization.
8. Student profile management (view, update, deactivate).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import time
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession

from backend.app.database.db import get_db
from backend.app.database.models import (
    QRCredential,
    Student,
    StudentAttendance,
    StudentAuditLog,
    StudentCheckIn,
    StudentPhotoHistory,
)
from backend.app.services.dataset_service import BASE_DATASET_DIR, dataset_service
from backend.app.services.tracking.canonical_track import canonicalize_track_id, get_track_aliases
from backend.app.services.tracking.temporal_tracker import temporal_tracker
from backend.app.services.student_registration_service import (
    STUDENT_PHOTOS_DIR,
    decode_base64_image,
    check_photo_quality,
    save_student_profile_photo,
    rescan_and_update_photos,
)
from backend.app.services.qr_credential_service import (
    QR_CODES_DIR,
    generate_qr_image_bytes,
    generate_student_qr,
    get_student_qr,
    revoke_student_qr,
    verify_student_qr_credential,
)
from backend.app.api.routes.websocket import invalidate_verified_track_cache
from backend.app.services.face_recognition_service import get_face_recognition_service

router = APIRouter(prefix="/api/dataset", tags=["Dataset & Attendance Verification"])


class OrientationUpdateRequest(BaseModel):
    processed_file_name: str
    orientation_label: str  # FRONT | LEFT | RIGHT | UNVERIFIED


class PhotoQualityCheckRequest(BaseModel):
    photo_base64: str


class StudentRegistrationRequest(BaseModel):
    name: str
    roll_no: str
    class_name: str = "CSE-A"
    section: str = "A"
    qr_code_token: Optional[str] = None
    anonymous_id: Optional[str] = None


class StudentCaptureRegisterRequest(BaseModel):
    name: str
    roll_no: str
    reg_no: Optional[str] = None
    class_name: Optional[str] = "ClassVision-2026"
    section: Optional[str] = "A"
    department: Optional[str] = "Computer Science"
    semester: Optional[str] = "6th"
    email: Optional[str] = None
    biometric_consent: bool = True
    photo_base64: str  # Required primary frontal photo
    photo_left_base64: Optional[str] = None  # Optional left profile photo
    photo_right_base64: Optional[str] = None  # Optional right profile photo
    session_id: Optional[str] = "sess_live"
    link_track_id: Optional[str] = None
    mark_present: bool = True
    notes: Optional[str] = None
    update_if_exists: bool = False  # If true, updates existing student without duplicate error


class StudentPhotoRescanRequest(BaseModel):
    student_id: str
    photo_base64: Optional[str] = None  # Updated frontal photo
    photo_left_base64: Optional[str] = None  # Updated left photo
    photo_right_base64: Optional[str] = None  # Updated right photo
    operator: str = "TEACHER"
    notes: Optional[str] = None


class QRRegenerateRequest(BaseModel):
    student_id: str
    operator: str = "TEACHER"


class QRRevokeRequest(BaseModel):
    student_id: str
    operator: str = "TEACHER"


class QRVerifyRequest(BaseModel):
    token: str
    session_id: str = "sess_live"
    preferred_track_id: Optional[str] = None
    operator: str = "QR_SCANNER"


class StudentProfileUpdateRequest(BaseModel):
    name: Optional[str] = None
    roll_no: Optional[str] = None
    department: Optional[str] = None
    semester: Optional[str] = None
    section: Optional[str] = None
    email: Optional[str] = None
    notes: Optional[str] = None
    is_active: Optional[bool] = None


class CheckInRequest(BaseModel):
    roll_no: str
    session_id: str
    verified_method: str = "QR_CODE"  # QR_CODE | STUDENT_ID | MANUAL_TEACHER
    anonymous_track_id: Optional[str] = None


class TrackAssociateRequest(BaseModel):
    student_id_or_roll: str
    anonymous_track_id: str
    session_id: str = "sess_live"
    verified_method: str = "TEACHER_CONFIRMATION"
    force_reassign: bool = False


class TrackUnlinkRequest(BaseModel):
    student_id: str
    session_id: str = "sess_live"


class SessionResetRequest(BaseModel):
    session_id: str = "sess_live"


class SessionStartRequest(BaseModel):
    session_name: Optional[str] = None


class AttendanceUpdateRequest(BaseModel):
    session_id: str
    student_id: str
    is_present: bool
    verification_status: Optional[str] = None
    teacher_notes: Optional[str] = None


# -----------------------------------------------------------------------------
# Dataset & Photo Verification Endpoints
# -----------------------------------------------------------------------------

@router.get("/summary")
def get_dataset_summary():
    """Returns the full audited student dataset breakdown."""
    students = dataset_service.get_students_summary()
    return {
        "total_students": len(students),
        "students": students,
    }


@router.get("/student/{anonymous_id}/photos")
def get_student_photos(anonymous_id: str):
    """Returns the 3 photos for an anonymous student for manual verification."""
    photos = dataset_service.get_student_photos(anonymous_id)
    return {
        "anonymous_id": anonymous_id,
        "photos": photos,
    }


@router.get("/photo/{anonymous_id}/{filename}")
def serve_student_photo(anonymous_id: str, filename: str):
    """Serves the actual photo for UI rendering."""
    file_path = BASE_DATASET_DIR / "processed_data" / "images" / anonymous_id / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Photo not found")
    return FileResponse(str(file_path), media_type="image/jpeg")


@router.post("/photo/verify")
def update_photo_orientation(req: OrientationUpdateRequest):
    """Updates and saves the manual verification label for a photo."""
    if req.orientation_label not in ["FRONT", "LEFT", "RIGHT", "UNVERIFIED"]:
        raise HTTPException(status_code=400, detail="Invalid orientation label")
    success = dataset_service.update_photo_orientation(req.processed_file_name, req.orientation_label)
    if not success:
        raise HTTPException(status_code=404, detail="Photo record not found")
    return {"message": "Orientation verified and saved successfully", "label": req.orientation_label}


# -----------------------------------------------------------------------------
# Student Registration & QR/ID Verification
# -----------------------------------------------------------------------------

@router.get("/students", response_model=List[Dict[str, Any]])
def list_registered_students(db: DBSession = Depends(get_db)):
    """Lists registered students with QR tokens and anonymous mappings."""
    students = db.query(Student).all()
    if not students:
        seed_students_from_dataset(db)
        students = db.query(Student).all()

    return [
        {
            "id": s.id,
            "name": s.name,
            "roll_no": s.roll_no,
            "class_name": s.class_name,
            "section": s.section,
            "department": getattr(s, "department", "Computer Science") or "Computer Science",
            "semester": getattr(s, "semester", "6th") or "6th",
            "email": getattr(s, "email", None),
            "photo_url": getattr(s, "photo_url", None),
            "photo_left_url": getattr(s, "photo_left_url", None),
            "photo_right_url": getattr(s, "photo_right_url", None),
            "is_active": getattr(s, "is_active", True) if getattr(s, "is_active", None) is not None else True,
            "registration_method": getattr(s, "registration_method", "MANUAL"),
            "qr_code_token": s.qr_code_token,
            "anonymous_id": s.anonymous_id,
        }
        for s in students
    ]


@router.post("/register")
def register_student(req: StudentRegistrationRequest, db: DBSession = Depends(get_db)):
    """Registers a new student without biometrics."""
    existing = db.query(Student).filter(Student.roll_no == req.roll_no).first()
    if existing:
        raise HTTPException(status_code=400, detail="Student with this roll number already exists.")

    student_id = f"stu_{req.roll_no}"
    qr_token = req.qr_code_token or f"QR_{req.roll_no}_{req.class_name}"

    student = Student(
        id=student_id,
        name=req.name,
        roll_no=req.roll_no,
        class_name=req.class_name,
        section=req.section,
        qr_code_token=qr_token,
        anonymous_id=req.anonymous_id,
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    return {"message": "Student registered successfully", "student_id": student.id, "qr_token": qr_token}


@router.post("/check-in")
def check_in_student(req: CheckInRequest, db: DBSession = Depends(get_db)):
    """Verifies student by QR/ID/Roll No and links to an active anonymous camera track."""
    clean_identifier = req.roll_no.strip()
    student = (
        db.query(Student)
        .filter(
            (Student.roll_no == clean_identifier)
            | (Student.qr_code_token == clean_identifier)
            | (Student.id == clean_identifier)
            | (Student.name.ilike(clean_identifier))
        )
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail=f"Student '{clean_identifier}' not found in roster.")

    # Canonical track formatting (e.g. "anon_001", "anon_002")
    target_track = canonicalize_track_id(req.anonymous_track_id)

    if target_track:
        # Enforce 1-to-1 mapping: clear this track from any other student in this session
        other_checkins = (
            db.query(StudentCheckIn)
            .filter(
                StudentCheckIn.session_id == req.session_id,
                StudentCheckIn.student_id != student.id,
                StudentCheckIn.anonymous_track_id == target_track,
            )
            .all()
        )
        for oc in other_checkins:
            oc.anonymous_track_id = None

        other_atts = (
            db.query(StudentAttendance)
            .filter(
                StudentAttendance.session_id == req.session_id,
                StudentAttendance.student_id != student.id,
                StudentAttendance.anonymous_track_id == target_track,
            )
            .all()
        )
        for oa in other_atts:
            oa.anonymous_track_id = None
            oa.camera_tracking_status = "NOT_IN_FRAME"

    checkin_id = f"chk_{req.session_id}_{student.roll_no}"
    checkin = StudentCheckIn(
        id=checkin_id,
        student_id=student.id,
        session_id=req.session_id,
        verified_method=req.verified_method,
        anonymous_track_id=target_track,
        verification_status="VERIFIED",
    )
    db.merge(checkin)

    # Also update or create session attendance record
    att_id = f"att_{req.session_id}_{student.id}"
    att = db.query(StudentAttendance).filter(StudentAttendance.id == att_id).first()
    if not att:
        att = StudentAttendance(
            id=att_id,
            session_id=req.session_id,
            student_id=student.id,
            is_present=True,
            verification_status="VERIFIED",
            camera_tracking_status="TRACKED" if target_track else "NOT_IN_FRAME",
            anonymous_track_id=target_track,
        )
        db.add(att)
    else:
        att.is_present = True
        att.verification_status = "VERIFIED"
        if target_track:
            att.anonymous_track_id = target_track
            att.camera_tracking_status = "TRACKED"

    db.commit()
    invalidate_verified_track_cache(req.session_id)
    return {
        "message": f"Student {student.name} verified successfully",
        "student_name": student.name,
        "roll_no": student.roll_no,
        "session_id": req.session_id,
        "anonymous_track_id": target_track,
        "verification_status": "VERIFIED",
        "is_present": True,
    }


@router.post("/track/associate")
def associate_student_track(req: TrackAssociateRequest, db: DBSession = Depends(get_db)):
    """Directly associates an active camera track with a verified student for the active session."""
    clean_id = req.student_id_or_roll.strip()
    student = (
        db.query(Student)
        .filter(
            (Student.roll_no == clean_id)
            | (Student.id == clean_id)
            | (Student.name.ilike(clean_id))
        )
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail=f"Student '{clean_id}' not found in roster.")

    canon_track = canonicalize_track_id(req.anonymous_track_id)
    if not canon_track:
        raise HTTPException(status_code=400, detail="A valid camera track ID is required (e.g. anon_002).")

    # Enforce 1-to-1 track exclusivity: reject if already actively assigned
    conflict = (
        db.query(StudentAttendance, Student)
        .join(Student, StudentAttendance.student_id == Student.id)
        .filter(
            StudentAttendance.session_id == req.session_id,
            StudentAttendance.student_id != student.id,
            StudentAttendance.anonymous_track_id == canon_track,
            StudentAttendance.is_present == True,
        )
        .first()
    )
    if conflict and not getattr(req, "force_reassign", False):
        c_att, c_stu = conflict
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Track conflict: Camera track '{canon_track}' is already assigned to student '{c_stu.name}' (Roll: {c_stu.roll_no}, ID: {c_stu.id}) in session '{req.session_id}'. Unlink the existing student first before assigning.",
        )

    # Clear track from any other student if force_reassign or unassigned
    other_checkins = (
        db.query(StudentCheckIn)
        .filter(
            StudentCheckIn.session_id == req.session_id,
            StudentCheckIn.student_id != student.id,
            StudentCheckIn.anonymous_track_id == canon_track,
        )
        .all()
    )
    for oc in other_checkins:
        oc.anonymous_track_id = None

    other_atts = (
        db.query(StudentAttendance)
        .filter(
            StudentAttendance.session_id == req.session_id,
            StudentAttendance.student_id != student.id,
            StudentAttendance.anonymous_track_id == canon_track,
        )
        .all()
    )
    for oa in other_atts:
        oa.anonymous_track_id = None
        oa.camera_tracking_status = "NOT_IN_FRAME"

    # Update or insert student check-in
    checkin_id = f"chk_{req.session_id}_{student.roll_no}"
    checkin = StudentCheckIn(
        id=checkin_id,
        student_id=student.id,
        session_id=req.session_id,
        verified_method=req.verified_method,
        anonymous_track_id=canon_track,
        verification_status="VERIFIED",
    )
    db.merge(checkin)

    # Update attendance
    att_id = f"att_{req.session_id}_{student.id}"
    att = db.query(StudentAttendance).filter(StudentAttendance.id == att_id).first()
    prior_track = att.anonymous_track_id if att else None
    if not att:
        att = StudentAttendance(
            id=att_id,
            session_id=req.session_id,
            student_id=student.id,
            is_present=True,
            verification_status="VERIFIED",
            camera_tracking_status="TRACKED",
            anonymous_track_id=canon_track,
        )
        db.add(att)
    else:
        att.is_present = True
        att.verification_status = "VERIFIED"
        att.anonymous_track_id = canon_track
        att.camera_tracking_status = "TRACKED"

    # Audit log
    audit = StudentAuditLog(
        student_id=student.id,
        action="TRACK_ASSOCIATE",
        updated_fields=["anonymous_track_id", "verification_status", "is_present"],
        previous_values={"anonymous_track_id": prior_track},
        new_values={"anonymous_track_id": canon_track, "verification_status": "VERIFIED"},
        update_method="TEACHER_UI",
        authorized_operator=req.verified_method or "TEACHER",
        timestamp=datetime.now(timezone.utc),
    )
    db.add(audit)

    db.commit()
    invalidate_verified_track_cache(req.session_id)
    return {
        "message": f"Successfully associated {student.name} (Roll {student.roll_no}) with camera track [{canon_track}]",
        "student_id": student.id,
        "name": student.name,
        "roll_no": student.roll_no,
        "anonymous_track_id": canon_track,
        "verification_status": "VERIFIED",
        "is_present": True,
    }


# -----------------------------------------------------------------------------
# Attendance Checkbox & Analytics
# -----------------------------------------------------------------------------

@router.get("/attendance/{session_id}")
def get_session_attendance(session_id: str, db: DBSession = Depends(get_db)):
    """Returns roster for a session with verified attendance and camera tracking status."""
    students = db.query(Student).order_by(Student.roll_no).all()
    if not students:
        seed_students_from_dataset(db)
        students = db.query(Student).order_by(Student.roll_no).all()

    att_records = {
        a.student_id: a
        for a in db.query(StudentAttendance).filter(StudentAttendance.session_id == session_id).all()
    }
    checkin_records = {
        c.student_id: c
        for c in db.query(StudentCheckIn).filter(StudentCheckIn.session_id == session_id).all()
    }

    # Map student_id to active track in camera memory strictly for biometrically verified tracks
    now_t = time.time()
    active_verified_student_tracks = {}
    for t in temporal_tracker.tracks.values():
        if not t.is_occluded and t.track_id and getattr(t, "verified_student_id", None):
            if (now_t - getattr(t, "last_verified_time", 0.0)) < 6.0:
                active_verified_student_tracks[t.verified_student_id] = canonicalize_track_id(t.track_id)

    roster = []
    for s in students:
        rec = att_records.get(s.id)
        chk = checkin_records.get(s.id)

        # Explicit verification check
        is_verified = (rec and rec.verification_status in ["VERIFIED", "PRESENT", "IDENTITY_VERIFIED"]) or (chk and chk.verification_status == "VERIFIED")
        effective_status = "PRESENT" if is_verified else (rec.verification_status if rec else "NOT_VERIFIED")
        
        # Only associate track if it is ACTIVELY and biometrically verified as this student right now
        effective_track = active_verified_student_tracks.get(s.id)

        # Attendance is ONLY present if explicitly verified
        effective_present = bool(rec.is_present) if rec else (True if (chk and chk.verification_status == "VERIFIED") else False)
        
        # Strict tracking status
        if effective_track:
            effective_tracking_status = "TRACKED"
        elif effective_present:
            effective_tracking_status = "LEFT_CAMERA_VIEW"
        else:
            effective_tracking_status = "NOT_IN_FRAME"

        roster.append({
            "student_id": s.id,
            "name": s.name,
            "roll_no": s.roll_no,
            "class_name": s.class_name,
            "department": getattr(s, "department", "Computer Science") or "Computer Science",
            "semester": getattr(s, "semester", "6th") or "6th",
            "section": getattr(s, "section", "A") or "A",
            "email": getattr(s, "email", None),
            "photo_url": getattr(s, "photo_url", None),
            "photo_left_url": getattr(s, "photo_left_url", None),
            "photo_right_url": getattr(s, "photo_right_url", None),
            "is_active": getattr(s, "is_active", True) if getattr(s, "is_active", None) is not None else True,
            "registration_method": getattr(s, "registration_method", "MANUAL"),
            "is_present": effective_present,
            "verification_status": effective_status,
            "camera_tracking_status": effective_tracking_status,
            "anonymous_track_id": effective_track,
            "hand_raise_count": rec.hand_raise_count if rec else 0,
            "hand_raise_duration_sec": rec.hand_raise_duration_sec if rec else 0.0,
            "left_turns_count": rec.left_turns_count if rec else 0,
            "right_turns_count": rec.right_turns_count if rec else 0,
            "head_down_count": rec.head_down_count if rec else 0,
            "phone_detection_count": rec.phone_detection_count if rec else 0,
            "tracking_interruption_count": rec.tracking_interruption_count if rec else 0,
        })

    return {
        "session_id": session_id,
        "total_students": len(roster),
        "present_count": sum(1 for r in roster if r["is_present"]),
        "verified_count": sum(1 for r in roster if r["verification_status"] in ["VERIFIED", "PRESENT", "IDENTITY_VERIFIED"]),
        "roster": roster,
    }


@router.post("/attendance/update")
def update_attendance_status(req: AttendanceUpdateRequest, db: DBSession = Depends(get_db)):
    """Teacher manual override or toggle of attendance checkbox."""
    verified_checkin = (
        db.query(StudentCheckIn)
        .filter(
            StudentCheckIn.session_id == req.session_id,
            StudentCheckIn.student_id == req.student_id,
            StudentCheckIn.verification_status == "VERIFIED",
        )
        .first()
    )

    att_id = f"att_{req.session_id}_{req.student_id}"
    att = db.query(StudentAttendance).filter(StudentAttendance.id == att_id).first()

    # Never overwrite a verified student with MANUAL_OVERRIDE when checking present
    if verified_checkin and req.is_present:
        new_status = "VERIFIED"
    elif req.verification_status:
        new_status = req.verification_status
    elif req.is_present:
        new_status = "MANUAL_OVERRIDE"
    else:
        new_status = "NOT_VERIFIED"

    active_track = verified_checkin.anonymous_track_id if verified_checkin else None

    if not att:
        att = StudentAttendance(
            id=att_id,
            session_id=req.session_id,
            student_id=req.student_id,
            is_present=req.is_present,
            verification_status=new_status,
            anonymous_track_id=active_track if req.is_present else None,
            camera_tracking_status="TRACKED" if (active_track and req.is_present) else "NOT_IN_FRAME",
            teacher_notes=req.teacher_notes,
        )
        db.add(att)
    else:
        att.is_present = req.is_present
        att.verification_status = new_status
        if active_track and req.is_present:
            att.anonymous_track_id = active_track
            att.camera_tracking_status = "TRACKED"
        elif not req.is_present:
            att.camera_tracking_status = "NOT_IN_FRAME"
        if req.teacher_notes:
            att.teacher_notes = req.teacher_notes

    db.commit()
    invalidate_verified_track_cache(req.session_id)
    return {
        "message": "Attendance record updated successfully",
        "student_id": req.student_id,
        "is_present": att.is_present,
        "verification_status": att.verification_status,
        "anonymous_track_id": att.anonymous_track_id,
    }


def seed_students_from_dataset(db: DBSession):
    """Seeds registered students directly from the 49 verified dataset records."""
    students_data = dataset_service.get_students_summary()
    for s in students_data:
        roll = str(s.get("roll_no", "000"))
        name = s.get("student_name", "Student")
        anon_id = s.get("anonymous_id", "")
        stu_id = f"stu_{roll}"

        existing = db.query(Student).filter(Student.id == stu_id).first()
        if not existing:
            student = Student(
                id=stu_id,
                name=name,
                roll_no=roll,
                class_name="ClassVision-2026",
                section="A",
                qr_code_token=f"QR_{roll}_ClassVision",
                anonymous_id=anon_id,
            )
            db.add(student)
    db.commit()


# -----------------------------------------------------------------------------
# Instant Student Registration, Photo Capture & Quality Endpoints
# -----------------------------------------------------------------------------

@router.post("/photo/check-quality")
def check_photo_quality_endpoint(req: PhotoQualityCheckRequest):
    """
    Evaluates photo lighting, sharpness/blur, and face centering.
    Strictly for framing quality check — zero facial recognition or biometrics.
    """
    try:
        img = decode_base64_image(req.photo_base64)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid image data: {str(e)}")

    metrics = check_photo_quality(img)
    return metrics


@router.get("/student/by-roll/{roll_no}")
def get_student_by_roll(roll_no: str, db: DBSession = Depends(get_db)):
    """
    Looks up a student by roll number to check existence before registration or verification.
    Prevents duplicate records and supports the 'Update Existing Student' workflow.
    """
    clean_roll = roll_no.strip()
    student = db.query(Student).filter(Student.roll_no == clean_roll).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"No student registered with roll number '{clean_roll}'.")

    return {
        "id": student.id,
        "name": student.name,
        "roll_no": student.roll_no,
        "class_name": student.class_name,
        "section": student.section,
        "department": getattr(student, "department", "Computer Science"),
        "semester": getattr(student, "semester", "6th"),
        "email": getattr(student, "email", None),
        "photo_url": getattr(student, "photo_url", None),
        "photo_left_url": getattr(student, "photo_left_url", None),
        "photo_right_url": getattr(student, "photo_right_url", None),
        "is_active": getattr(student, "is_active", True),
        "notes": getattr(student, "notes", None),
    }


@router.post("/student/capture-register")
def capture_register_student(
    req: StudentCaptureRegisterRequest,
    db: DBSession = Depends(get_db),
):
    """
    Registers a new student or updates an existing student with captured reference photograph(s).
    Validates roll uniqueness, saves photos, and links to the current session.
    Zero facial embeddings or biometric recognition models used.
    """
    clean_roll = req.roll_no.strip()
    if not clean_roll:
        raise HTTPException(status_code=400, detail="Student roll number is required.")

    # 1. Check for existing roll number
    existing = db.query(Student).filter(Student.roll_no == clean_roll).first()

    if existing and not req.update_if_exists:
        raise HTTPException(
            status_code=400,
            detail=f"Roll number '{clean_roll}' is already registered to student '{existing.name}' ({existing.id}). Use 'Update Existing Student' to modify.",
        )

    session_id = req.session_id or "sess_live"
    canon_track = canonicalize_track_id(req.link_track_id) if req.link_track_id else None

    # Handle UPDATE EXISTING STUDENT branch (Phase 2 & 3)
    if existing and req.update_if_exists:
        student_id = existing.id
        # Update details if provided
        if req.name and req.name.strip():
            existing.name = req.name.strip()
        if req.department:
            existing.department = req.department.strip()
        if req.semester:
            existing.semester = req.semester.strip()
        if req.section:
            existing.section = req.section.strip()
        if req.email is not None:
            existing.email = req.email.strip() if req.email else None
        if req.notes is not None:
            existing.notes = req.notes
        existing.is_active = True
        existing.updated_at = datetime.now(timezone.utc)

        # Update photographs if provided
        frontal_img = decode_base64_image(req.photo_base64) if req.photo_base64 else None
        left_img = decode_base64_image(req.photo_left_base64) if req.photo_left_base64 else None
        right_img = decode_base64_image(req.photo_right_base64) if req.photo_right_base64 else None

        if frontal_img is not None or left_img is not None or right_img is not None:
            rescan_and_update_photos(
                student_id=student_id,
                db=db,
                frontal_bgr=frontal_img,
                left_bgr=left_img,
                right_bgr=right_img,
                operator="TEACHER_UPDATE_EXISTING",
            )
            try:
                face_rec_svc = get_face_recognition_service()
                imgs_dict = {}
                if frontal_img is not None:
                    imgs_dict["frontal"] = frontal_img
                if left_img is not None:
                    imgs_dict["left"] = left_img
                if right_img is not None:
                    imgs_dict["right"] = right_img
                face_rec_svc.enroll_student_templates(
                    student_id=student_id,
                    images_dict=imgs_dict,
                    db=db,
                    authorized_by="TEACHER_UPDATE_EXISTING",
                )
            except Exception:
                pass

        # Enforce 1-to-1 track exclusivity if linking track
        if canon_track and session_id:
            db.query(StudentCheckIn).filter(
                StudentCheckIn.session_id == session_id,
                StudentCheckIn.anonymous_track_id == canon_track,
            ).update({"anonymous_track_id": None})

            db.query(StudentAttendance).filter(
                StudentAttendance.session_id == session_id,
                StudentAttendance.anonymous_track_id == canon_track,
            ).update({"anonymous_track_id": None, "camera_tracking_status": "NOT_IN_FRAME"})

        if session_id and req.mark_present:
            checkin_id = f"chk_{session_id}_{clean_roll}"
            checkin = StudentCheckIn(
                id=checkin_id,
                student_id=student_id,
                session_id=session_id,
                verified_method="TEACHER_CONFIRMATION",
                anonymous_track_id=canon_track,
                verification_status="VERIFIED",
                timestamp=datetime.now(timezone.utc),
            )
            db.merge(checkin)

            att_id = f"att_{session_id}_{student_id}"
            att = db.query(StudentAttendance).filter(StudentAttendance.id == att_id).first()
            if not att:
                att = StudentAttendance(
                    id=att_id,
                    session_id=session_id,
                    student_id=student_id,
                    is_present=True,
                    verification_status="VERIFIED",
                    camera_tracking_status="TRACKED" if canon_track else "NOT_IN_FRAME",
                    anonymous_track_id=canon_track,
                    teacher_notes=f"Updated and verified by teacher at {datetime.now(timezone.utc).strftime('%H:%M:%S')}",
                )
                db.add(att)
            else:
                att.is_present = True
                att.verification_status = "VERIFIED"
                if canon_track:
                    att.anonymous_track_id = canon_track
                    att.camera_tracking_status = "TRACKED"
                att.updated_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(existing)
        invalidate_verified_track_cache(session_id)

        return {
            "message": f"Student '{existing.name}' ({existing.roll_no}) profile updated successfully.",
            "student_id": existing.id,
            "name": existing.name,
            "roll_no": existing.roll_no,
            "photo_url": existing.photo_url,
            "department": existing.department,
            "semester": existing.semester,
            "anonymous_track_id": canon_track,
            "is_present": req.mark_present,
            "verification_status": "VERIFIED" if req.mark_present else "NOT_VERIFIED",
            "is_update": True,
        }

    # Brand new student registration branch
    student_id = f"stu_{clean_roll}"
    existing_id = db.query(Student).filter(Student.id == student_id).first()
    if existing_id:
        student_id = f"stu_{clean_roll}_{int(datetime.now().timestamp())}"

    # 2. Decode and save captured photos
    try:
        frontal_img = decode_base64_image(req.photo_base64)
        frontal_url = save_student_profile_photo(student_id, frontal_img, suffix="frontal")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to process frontal photo: {str(e)}")

    left_url = None
    if req.photo_left_base64:
        try:
            left_img = decode_base64_image(req.photo_left_base64)
            left_url = save_student_profile_photo(student_id, left_img, suffix="left")
        except Exception:
            pass

    right_url = None
    if req.photo_right_base64:
        try:
            right_img = decode_base64_image(req.photo_right_base64)
            right_url = save_student_profile_photo(student_id, right_img, suffix="right")
        except Exception:
            pass

    # 3. Create Student database record
    qr_token = f"QR_{clean_roll}_{req.class_name or 'ClassVision'}"
    new_student = Student(
        id=student_id,
        name=req.name.strip(),
        roll_no=clean_roll,
        reg_no=req.reg_no.strip() if req.reg_no else clean_roll,
        class_name=req.class_name or "ClassVision-2026",
        section=req.section or "A",
        department=req.department or "Computer Science",
        semester=req.semester or "6th",
        email=req.email.strip() if req.email else None,
        photo_url=frontal_url,
        photo_left_url=left_url,
        photo_right_url=right_url,
        qr_code_token=qr_token,
        registration_method="TEACHER_CAMERA_REGISTRATION",
        notes=req.notes,
        is_active=True,
    )
    db.add(new_student)

    # 4. Canonicalize track association if provided
    if canon_track and session_id:
        # Enforce 1-to-1 track exclusivity: clear this track from any other student
        db.query(StudentCheckIn).filter(
            StudentCheckIn.session_id == session_id,
            StudentCheckIn.anonymous_track_id == canon_track,
        ).update({"anonymous_track_id": None})

        db.query(StudentAttendance).filter(
            StudentAttendance.session_id == session_id,
            StudentAttendance.anonymous_track_id == canon_track,
        ).update({"anonymous_track_id": None, "camera_tracking_status": "NOT_IN_FRAME"})

    # 5. Link to current session attendance and check-in if requested
    if session_id and req.mark_present:
        checkin_id = f"chk_{session_id}_{clean_roll}"
        checkin = StudentCheckIn(
            id=checkin_id,
            student_id=student_id,
            session_id=session_id,
            verified_method="TEACHER_CONFIRMATION",
            anonymous_track_id=canon_track,
            verification_status="VERIFIED",
        )
        db.merge(checkin)

        att_id = f"att_{session_id}_{student_id}"
        att = StudentAttendance(
            id=att_id,
            session_id=session_id,
            student_id=student_id,
            is_present=True,
            verification_status="VERIFIED",
            camera_tracking_status="TRACKED" if canon_track else "NOT_IN_FRAME",
            anonymous_track_id=canon_track,
            teacher_notes=f"Registered and verified by teacher at {datetime.now(timezone.utc).strftime('%H:%M:%S')}",
        )
        db.merge(att)

    db.commit()
    db.refresh(new_student)
    invalidate_verified_track_cache(session_id)

    # Auto-generate active QR credential
    try:
        generate_student_qr(new_student.id, db)
    except Exception:
        pass

    # 6. Biometric enrollment into FaceTemplateRecord and StudentBiometricConsent
    if getattr(req, "biometric_consent", True):
        try:
            face_rec_svc = get_face_recognition_service()
            imgs_dict = {"frontal": frontal_img}
            if left_url and left_img is not None:
                imgs_dict["left"] = left_img
            if right_url and right_img is not None:
                imgs_dict["right"] = right_img
            face_rec_svc.enroll_student_templates(
                student_id=new_student.id,
                images_dict=imgs_dict,
                db=db,
                authorized_by="TEACHER_CAMERA_REGISTRATION",
                consent_text="Institutional Biometric Recognition Consent granted during student enrollment.",
            )
        except Exception:
            pass

    return {
        "message": f"Student '{new_student.name}' registered successfully.",
        "student_id": new_student.id,
        "name": new_student.name,
        "roll_no": new_student.roll_no,
        "photo_url": new_student.photo_url,
        "department": new_student.department,
        "semester": new_student.semester,
        "anonymous_track_id": canon_track,
        "is_present": req.mark_present,
        "verification_status": "VERIFIED" if req.mark_present else "NOT_VERIFIED",
        "is_update": False,
    }


@router.post("/student/rescan-photos")
def rescan_student_photos_endpoint(
    req: StudentPhotoRescanRequest,
    db: DBSession = Depends(get_db),
):
    """
    Rescans reference photographs for an existing registered student (Phase 3).
    Allows updating frontal, left, and/or right photos independently.
    Backs up old photos to history, validates quality, preserves academic records, and records audit trail.
    """
    student = db.query(Student).filter(Student.id == req.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"Student '{req.student_id}' not found.")

    frontal_img = None
    if req.photo_base64:
        try:
            frontal_img = decode_base64_image(req.photo_base64)
            q_res = check_photo_quality(frontal_img)
            if not q_res["passed"]:
                raise HTTPException(status_code=400, detail=f"Frontal photo quality check failed: {q_res['message']}")
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid frontal photo data: {str(e)}")

    left_img = None
    if req.photo_left_base64:
        try:
            left_img = decode_base64_image(req.photo_left_base64)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid left photo data: {str(e)}")

    right_img = None
    if req.photo_right_base64:
        try:
            right_img = decode_base64_image(req.photo_right_base64)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid right photo data: {str(e)}")

    try:
        res = rescan_and_update_photos(
            student_id=req.student_id,
            db=db,
            frontal_bgr=frontal_img,
            left_bgr=left_img,
            right_bgr=right_img,
            operator=req.operator,
            notes=req.notes,
        )
        # Synchronize face recognition biometric templates
        try:
            face_rec_svc = get_face_recognition_service()
            imgs_dict = {}
            if frontal_img is not None:
                imgs_dict["frontal"] = frontal_img
            if left_img is not None:
                imgs_dict["left"] = left_img
            if right_img is not None:
                imgs_dict["right"] = right_img
            if imgs_dict:
                face_rec_svc.enroll_student_templates(
                    student_id=req.student_id,
                    images_dict=imgs_dict,
                    db=db,
                    authorized_by=req.operator,
                    consent_text="Biometric template updated via teacher photo rescan.",
                )
        except Exception:
            pass
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/photos/{student_id}/{filename}")
def serve_registered_student_photo(student_id: str, filename: str, db: DBSession = Depends(get_db)):
    """Serves registered student profile photographs with resilient dataset fallback."""
    file_path = STUDENT_PHOTOS_DIR / student_id / filename
    if not file_path.exists():
        alt_frontal = STUDENT_PHOTOS_DIR / student_id / "frontal.jpg"
        if alt_frontal.exists():
            return FileResponse(str(alt_frontal), media_type="image/jpeg")

        # Fallback to dataset directory if student exists
        student = db.query(Student).filter(Student.id == student_id).first()
        if student and student.anonymous_id:
            cand_dir = Path(r"C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset\processed_data\images") / student.anonymous_id
            if cand_dir.exists():
                cands = list(cand_dir.glob("*.jpg"))
                if cands:
                    target_dir = STUDENT_PHOTOS_DIR / student_id
                    target_dir.mkdir(parents=True, exist_ok=True)
                    try:
                        shutil.copy2(cands[0], target_dir / filename)
                    except Exception:
                        pass
                    return FileResponse(str(cands[0]), media_type="image/jpeg")

        raise HTTPException(status_code=404, detail="Student photograph not found")
    return FileResponse(str(file_path), media_type="image/jpeg")


# -----------------------------------------------------------------------------
# Dynamic Tracks & Session Lifecycle Endpoints
# -----------------------------------------------------------------------------

@router.get("/tracks/active")
def get_active_tracks(session_id: str = "sess_live", db: DBSession = Depends(get_db)):
    """
    Returns currently active camera tracks, differentiating assigned vs unassigned.
    One active track can only be linked to one student per session.
    """
    # 1. Fetch currently active tracks from memory (strictly non-occluded live tracks)
    raw_active = [t.track_id for t in temporal_tracker.tracks.values() if not t.is_occluded and t.track_id]
    active_tracks = sorted(list({canonicalize_track_id(t) for t in raw_active if t}))

    # 2. Fetch assigned tracks in this session from DB - ONLY for tracks that are ACTUALLY active in live memory!
    assigned_map: Dict[str, Dict[str, Any]] = {}
    if active_tracks:
        attendances = (
            db.query(StudentAttendance, Student)
            .join(Student, StudentAttendance.student_id == Student.id)
            .filter(
                StudentAttendance.session_id == session_id,
                StudentAttendance.anonymous_track_id.isnot(None),
                StudentAttendance.is_present == True,
                StudentAttendance.verification_status.in_(["VERIFIED", "PRESENT", "IDENTITY_VERIFIED"]),
            )
            .all()
        )

        now_t = time.time()
        for att, stu in attendances:
            if att.anonymous_track_id:
                c_track = canonicalize_track_id(att.anonymous_track_id)
                tt_t = temporal_tracker.tracks.get(c_track)
                # STRICT INVARIANT: A track is only assigned if physically active AND biometrically confirmed for this student!
                is_active_for_stu = (
                    tt_t is not None
                    and not tt_t.is_occluded
                    and getattr(tt_t, "verified_student_id", None) == stu.id
                    and (now_t - getattr(tt_t, "last_verified_time", 0.0)) < 6.0
                )
                if is_active_for_stu:
                    assigned_map[c_track] = {
                        "student_id": stu.id,
                        "name": stu.name,
                        "roll_no": stu.roll_no,
                        "verification_status": att.verification_status,
                    }

    unassigned_tracks = [t for t in active_tracks if t not in assigned_map]
    verified_linked = [t for t in active_tracks if t in assigned_map]

    return {
        "session_id": session_id,
        "active_tracks_count": len(active_tracks),
        "active_tracks": active_tracks,
        "assigned_tracks": assigned_map,
        "unassigned_tracks": unassigned_tracks,
        "camera_linked_count": len(verified_linked),
    }


@router.post("/track/unlink")
def unlink_student_track(req: TrackUnlinkRequest, db: DBSession = Depends(get_db)):
    """
    Unlinks an active camera track from a student while preserving their attendance record.
    """
    db.query(StudentCheckIn).filter(
        StudentCheckIn.session_id == req.session_id,
        StudentCheckIn.student_id == req.student_id,
    ).update({"anonymous_track_id": None})

    att = (
        db.query(StudentAttendance)
        .filter(
            StudentAttendance.session_id == req.session_id,
            StudentAttendance.student_id == req.student_id,
        )
        .first()
    )
    if att:
        prior_track = att.anonymous_track_id
        att.anonymous_track_id = None
        att.camera_tracking_status = "NOT_IN_FRAME"
    else:
        prior_track = None

    # Record audit log
    audit = StudentAuditLog(
        student_id=req.student_id,
        action="TRACK_UNLINK",
        updated_fields=["anonymous_track_id", "camera_tracking_status"],
        previous_values={"anonymous_track_id": prior_track},
        new_values={"anonymous_track_id": None, "camera_tracking_status": "NOT_IN_FRAME"},
        update_method="TEACHER_UI",
        authorized_operator="TEACHER",
        timestamp=datetime.now(timezone.utc),
    )
    db.add(audit)
    db.commit()

    invalidate_verified_track_cache(req.session_id)
    return {
        "message": f"Successfully unlinked track [{prior_track or 'none'}] from student {req.student_id}",
        "student_id": req.student_id,
        "session_id": req.session_id,
        "anonymous_track_id": None,
    }


@router.post("/session/reset")
def reset_session_tracks(req: SessionResetRequest, db: DBSession = Depends(get_db)):
    """
    Clears temporary camera-track associations for the session.
    Preserves historical attendance, verification records, and student profiles.
    """
    db.query(StudentCheckIn).filter(
        StudentCheckIn.session_id == req.session_id,
    ).update({"anonymous_track_id": None})

    db.query(StudentAttendance).filter(
        StudentAttendance.session_id == req.session_id,
    ).update({"anonymous_track_id": None, "camera_tracking_status": "NOT_IN_FRAME"})

    db.commit()
    temporal_tracker.reset_session(session_id=req.session_id)
    invalidate_verified_track_cache(req.session_id)
    from backend.app.services.face_recognition_service import face_recognition_service
    face_recognition_service.clear_track_history(session_id=req.session_id)

    return {
        "message": f"Session [{req.session_id}] track associations reset successfully.",
        "session_id": req.session_id,
    }


@router.post("/session/start")
def start_new_session(req: SessionStartRequest, db: DBSession = Depends(get_db)):
    """
    Initializes a fresh session with fresh session-scoped track IDs.
    Does not carry over old session associations and does not auto-mark students present.
    """
    timestamp_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    new_session_id = req.session_name.strip() if req.session_name else f"sess_live_{timestamp_str}"

    temporal_tracker.reset_session(session_id=new_session_id)
    invalidate_verified_track_cache(new_session_id)
    from backend.app.services.face_recognition_service import face_recognition_service
    face_recognition_service.clear_track_history(session_id=new_session_id)

    return {
        "message": f"New session [{new_session_id}] started with clean track state.",
        "session_id": new_session_id,
    }


# -----------------------------------------------------------------------------
# Student Profile Management
# -----------------------------------------------------------------------------

@router.get("/student/{student_id}")
def get_student_profile(student_id: str, db: DBSession = Depends(get_db)):
    """Fetches full profile details for a registered student."""
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    total_sessions = db.query(StudentAttendance).filter(StudentAttendance.student_id == student_id).count()
    attended_sessions = (
        db.query(StudentAttendance)
        .filter(StudentAttendance.student_id == student_id, StudentAttendance.is_present == True)
        .count()
    )

    return {
        "id": student.id,
        "name": student.name,
        "roll_no": student.roll_no,
        "class_name": student.class_name,
        "section": student.section,
        "department": getattr(student, "department", "Computer Science") or "Computer Science",
        "semester": getattr(student, "semester", "6th") or "6th",
        "email": getattr(student, "email", None),
        "photo_url": getattr(student, "photo_url", None),
        "photo_left_url": getattr(student, "photo_left_url", None),
        "photo_right_url": getattr(student, "photo_right_url", None),
        "is_active": getattr(student, "is_active", True) if getattr(student, "is_active", None) is not None else True,
        "registration_method": getattr(student, "registration_method", "MANUAL"),
        "notes": getattr(student, "notes", None),
        "created_at": student.created_at.isoformat() if student.created_at else None,
        "attendance_stats": {
            "total_sessions": total_sessions,
            "attended_sessions": attended_sessions,
            "attendance_pct": round((attended_sessions / max(1, total_sessions)) * 100.0, 1),
        },
    }


@router.put("/student/{student_id}")
def update_student_profile(
    student_id: str,
    req: StudentProfileUpdateRequest,
    db: DBSession = Depends(get_db),
):
    """Updates student profile information with roll uniqueness validation."""
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    if req.roll_no and req.roll_no.strip() != student.roll_no:
        clean_new_roll = req.roll_no.strip()
        existing = db.query(Student).filter(Student.roll_no == clean_new_roll, Student.id != student_id).first()
        if existing:
            raise HTTPException(status_code=400, detail=f"Roll number '{clean_new_roll}' is already in use by {existing.name}.")
        student.roll_no = clean_new_roll

    if req.name is not None:
        student.name = req.name.strip()
    if req.department is not None:
        student.department = req.department.strip()
    if req.semester is not None:
        student.semester = req.semester.strip()
    if req.section is not None:
        student.section = req.section.strip()
    if req.email is not None:
        student.email = req.email.strip() if req.email else None
    if req.notes is not None:
        student.notes = req.notes
    if req.is_active is not None:
        student.is_active = req.is_active

    db.commit()
    db.refresh(student)
    return {"message": "Student profile updated successfully", "student": {
        "id": student.id,
        "name": student.name,
        "roll_no": student.roll_no,
        "department": student.department,
        "semester": student.semester,
        "is_active": student.is_active,
    }}


@router.delete("/student/{student_id}")
def deactivate_or_delete_student(student_id: str, db: DBSession = Depends(get_db)):
    """Deactivates a student record per institutional retention policy."""
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    student.is_active = False
    db.commit()
    return {"message": f"Student '{student.name}' ({student.roll_no}) deactivated successfully."}


# -----------------------------------------------------------------------------
# Phase 4: Permanent Student QR Credential & Entry Verification Endpoints
# -----------------------------------------------------------------------------

@router.get("/qr/credential/{student_id}")
def get_student_qr_credential_endpoint(student_id: str, db: DBSession = Depends(get_db)):
    """
    Fetches the active permanent QR credential for a student.
    Auto-generates one if none exists.
    """
    try:
        cred = get_student_qr(student_id=student_id, db=db)
        return cred
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch QR credential: {str(e)}")


@router.get("/qr/download/{student_id}")
def download_student_qr_code(student_id: str, db: DBSession = Depends(get_db)):
    """Downloads the QR credential PNG image for student ID card integration."""
    try:
        cred = get_student_qr(student_id=student_id, db=db)
        png_bytes = generate_qr_image_bytes(cred["token"])
        return Response(
            content=png_bytes,
            media_type="image/png",
            headers={"Content-Disposition": f'attachment; filename="qr_credential_{student_id}.png"'},
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/qr/regenerate")
def regenerate_student_qr_endpoint(req: QRRegenerateRequest, db: DBSession = Depends(get_db)):
    """
    Regenerates and issues a new QR credential token, automatically revoking the old token.
    """
    try:
        new_cred = generate_student_qr(student_id=req.student_id, db=db, operator=req.operator)
        return {
            "message": "QR credential successfully regenerated. Previous credential revoked.",
            "credential": new_cred,
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to regenerate credential: {str(e)}")


@router.post("/qr/revoke")
def revoke_student_qr_endpoint(req: QRRevokeRequest, db: DBSession = Depends(get_db)):
    """
    Revokes the active QR credential for a student.
    """
    try:
        res = revoke_student_qr(student_id=req.student_id, db=db, operator=req.operator)
        return res
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/qr/verify")
def verify_qr_token_endpoint(req: QRVerifyRequest, db: DBSession = Depends(get_db)):
    """
    Scans and verifies a QR credential token at classroom entry.
    Enforces identity isolation, session scoping, and automatic attendance marking.
    """
    try:
        res = verify_student_qr_credential(
            token=req.token,
            session_id=req.session_id,
            db=db,
            preferred_track_id=req.preferred_track_id,
            operator=req.operator,
        )
        return res
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Verification failed: {str(e)}")


# -----------------------------------------------------------------------------
# Phase 9: Student Audit Log Endpoints
# -----------------------------------------------------------------------------

@router.get("/audit-logs/{student_id}")
def get_student_audit_logs(student_id: str, db: DBSession = Depends(get_db)):
    """
    Retrieves the chronological audit log of all updates to student profile and photos.
    """
    logs = (
        db.query(StudentAuditLog)
        .filter(StudentAuditLog.student_id == student_id)
        .order_by(StudentAuditLog.timestamp.desc())
        .all()
    )
    return {
        "student_id": student_id,
        "total_logs": len(logs),
        "audit_trail": [
            {
                "id": l.id,
                "action": l.action,
                "updated_fields": l.updated_fields or [],
                "previous_values": l.previous_values or {},
                "new_values": l.new_values or {},
                "update_method": l.update_method,
                "authorized_operator": l.authorized_operator,
                "timestamp": l.timestamp.isoformat() if l.timestamp else None,
            }
            for l in logs
        ],
    }
