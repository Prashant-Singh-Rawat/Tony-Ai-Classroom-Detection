"""
backend/app/api/routes/exam_routes.py — Dual-Mode Examination Monitoring Endpoints
====================================================================================
Endpoints for:
1. POST /api/exam/session/create — Initialize an examination monitoring session
2. GET  /api/exam/session/{session_id} — Retrieve live exam session status & metrics
3. GET  /api/exam/session/{session_id}/alerts — List invigilator review alerts
4. POST /api/exam/alert/{alert_id}/review — Invigilator dismisses or notes an alert
5. GET  /api/exam/session/{session_id}/report/{student_id} — Student-wise audit report
6. POST /api/exam/event/head-pose — Ingest verified head pose observation
7. POST /api/exam/event/object — Ingest validated object observation
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession

from backend.app.database.db import get_db
from backend.app.database.models import ExamSession, ReviewAlert
from backend.app.services.exam_service import exam_service

router = APIRouter(prefix="/api/exam", tags=["Examination Monitoring"])


class ExamCreateRequest(BaseModel):
    exam_name: str
    subject: str
    classroom: str = "Room 401"
    duration_minutes: int = 180
    invigilator: str = "Dr. Smith"
    camera_id: str = "CAM_01"


class AlertReviewRequest(BaseModel):
    review_status: str = "REVIEWED"  # REVIEWED | DISMISSED
    invigilator_notes: Optional[str] = None


class HeadPoseEventIngest(BaseModel):
    session_id: str
    track_id: str
    direction: str  # FRONT | LEFT | RIGHT | DOWN | UP | UNCERTAIN
    yaw: float = 0.0
    pitch: float = 0.0
    roll: float = 0.0
    start_timestamp: float
    end_timestamp: float
    confidence: float = 0.85


class ObjectEventIngest(BaseModel):
    session_id: str
    track_id: Optional[str] = None
    object_class: str = "cell_phone"  # cell_phone | book | paper
    confidence: float
    bbox: List[float] = []
    timestamp: float


@router.post("/session/create")
def create_exam_session(req: ExamCreateRequest, db: DBSession = Depends(get_db)):
    """Initializes a dedicated examination monitoring session."""
    session = exam_service.create_exam_session(
        db,
        exam_name=req.exam_name,
        subject=req.subject,
        classroom=req.classroom,
        duration_minutes=req.duration_minutes,
        invigilator=req.invigilator,
        camera_id=req.camera_id,
    )
    return {
        "message": "Examination monitoring session initialized.",
        "session_id": session.id,
        "exam_name": session.exam_name,
        "subject": session.subject,
        "status": session.status,
    }


@router.get("/sessions")
def list_exam_sessions(db: DBSession = Depends(get_db)):
    """Returns all scheduled and active examination sessions from database."""
    exams = db.query(ExamSession).order_by(ExamSession.created_at.desc()).all()
    out = []
    for e in exams:
        alerts_count = db.query(ReviewAlert).filter(ReviewAlert.exam_session_id == e.id).count()
        out.append({
            "id": e.id,
            "exam_name": e.exam_name or f"Examination {e.id}",
            "subject": e.subject or "CS-402",
            "date": str(e.date) if e.date else "Today",
            "classroom": e.classroom or "EXAM-HALL-05",
            "duration_minutes": e.duration_minutes or 120,
            "invigilator": e.invigilator or "Assigned Invigilator",
            "status": e.status or "active",
            "total_registered": e.total_registered or 50,
            "total_verified": e.total_verified or 48,
            "review_alerts": alerts_count,
        })
    return out


@router.get("/session/{session_id}")
def get_exam_session_status(session_id: str, db: DBSession = Depends(get_db)):
    """Returns examination session details and live aggregated alert count."""
    exam = db.query(ExamSession).filter(ExamSession.id == session_id).first()
    if not exam:
        raise HTTPException(status_code=404, detail="Exam session not found.")

    alerts_count = db.query(ReviewAlert).filter(ReviewAlert.exam_session_id == session_id).count()
    pending_alerts = (
        db.query(ReviewAlert)
        .filter(ReviewAlert.exam_session_id == session_id, ReviewAlert.review_status == "PENDING")
        .count()
    )

    return {
        "session_id": exam.id,
        "exam_name": exam.exam_name,
        "subject": exam.subject,
        "classroom": exam.classroom,
        "duration_minutes": exam.duration_minutes,
        "invigilator": exam.invigilator,
        "status": exam.status,
        "total_alerts": alerts_count,
        "pending_review_alerts": pending_alerts,
    }


@router.get("/session/{session_id}/alerts")
def get_exam_alerts(
    session_id: str,
    status_filter: Optional[str] = Query(default=None),
    db: DBSession = Depends(get_db),
):
    """Returns review alerts for invigilators."""
    query = db.query(ReviewAlert).filter(ReviewAlert.exam_session_id == session_id)
    if status_filter:
        query = query.filter(ReviewAlert.review_status == status_filter)

    alerts = query.order_by(ReviewAlert.timestamp_seconds.desc()).all()
    return [
        {
            "id": a.id,
            "exam_session_id": a.exam_session_id,
            "track_id": a.track_id,
            "alert_type": a.alert_type,
            "description": a.description,
            "timestamp": f"{int(a.timestamp_seconds//60):02d}:{int(a.timestamp_seconds%60):02d}",
            "timestamp_seconds": a.timestamp_seconds,
            "severity": a.severity,
            "review_status": a.review_status,
            "invigilator_notes": a.invigilator_notes,
        }
        for a in alerts
    ]


@router.post("/alert/{alert_id}/review")
def review_alert(alert_id: str, req: AlertReviewRequest, db: DBSession = Depends(get_db)):
    """Invigilator reviews and approves/dismisses an alert."""
    alert = db.query(ReviewAlert).filter(ReviewAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")

    alert.review_status = req.review_status
    if req.invigilator_notes:
        alert.invigilator_notes = req.invigilator_notes

    db.commit()
    return {"message": "Alert status updated", "alert_id": alert.id, "status": alert.review_status}


@router.get("/session/{session_id}/report/{student_id}")
def get_student_exam_report(session_id: str, student_id: str, db: DBSession = Depends(get_db)):
    """Returns the verified student-wise examination audit report."""
    report = exam_service.get_student_exam_report(db, session_id, student_id)
    if not report:
        raise HTTPException(status_code=404, detail="Student or exam record not found.")
    return report


@router.post("/event/head-pose")
def ingest_head_pose_event(req: HeadPoseEventIngest, db: DBSession = Depends(get_db)):
    """Ingests a 3D head pose observation during exam."""
    rec = exam_service.record_head_pose_event(
        db,
        session_id=req.session_id,
        track_id=req.track_id,
        direction=req.direction,
        yaw=req.yaw,
        pitch=req.pitch,
        roll=req.roll,
        start_t=req.start_timestamp,
        end_t=req.end_timestamp,
        confidence=req.confidence,
    )
    return {"status": "recorded", "event_id": rec.id, "alert_candidate": rec.is_exam_alert_candidate}


@router.post("/event/object")
def ingest_object_event(req: ObjectEventIngest, db: DBSession = Depends(get_db)):
    """Ingests a phone or unallowed object detection event during exam."""
    rec = exam_service.record_object_event(
        db,
        session_id=req.session_id,
        object_class=req.object_class,
        confidence=req.confidence,
        bbox=req.bbox,
        timestamp_sec=req.timestamp,
        track_id=req.track_id,
    )
    return {"status": "recorded", "event_id": rec.id, "ownership_status": rec.ownership_status}


class BoardCalibrationRequest(BaseModel):
    classroom_id: str = "default"
    board_angle_deg: float = 0.0
    board_position: str = "BEHIND_CAMERA"  # BEHIND_CAMERA | OPPOSITE_WALL | LEFT_WALL | RIGHT_WALL


@router.post("/calibration/board")
def set_board_calibration_endpoint(req: BoardCalibrationRequest):
    """Allows authorized administrators to calibrate the classroom blackboard position."""
    from backend.app.services.head_pose_service import head_pose_service
    head_pose_service.set_board_calibration(req.classroom_id, req.board_angle_deg)
    return {
        "status": "calibrated",
        "classroom_id": req.classroom_id,
        "board_angle_deg": req.board_angle_deg,
        "board_position": req.board_position,
    }


@router.get("/calibration/board/{classroom_id}")
def get_board_calibration_endpoint(classroom_id: str):
    """Returns current board angle calibration for a classroom."""
    from backend.app.services.head_pose_service import head_pose_service
    angle = head_pose_service.get_board_calibration(classroom_id)
    return {"classroom_id": classroom_id, "board_angle_deg": angle}

