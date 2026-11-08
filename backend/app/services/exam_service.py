"""
backend/app/services/exam_service.py — Dual-Mode Examination Monitoring Engine
================================================================================
Handles:
1. Exam Session creation & state management.
2. Temporal event analysis:
   - Repeated head turns (Left/Right/Down/Up)
   - Sustained sideways look (> 3s)
   - Object presence (phone / unallowed materials)
   - Tracking disruptions & occlusions
3. Generating human-reviewable "REVIEW REQUIRED" alerts (never automated accusations).
4. Generating student-wise examination audit reports with observable metrics.
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session as DBSession

from backend.app.database.models import (
    ExamSession,
    HeadPoseEventRecord,
    ObjectDetectionEventRecord,
    ReviewAlert,
    Student,
    StudentAttendance,
    StudentCheckIn,
)


class ExaminationMonitoringService:
    """Manages examination sessions, human review alerts, and student exam reports."""

    def create_exam_session(
        self,
        db: DBSession,
        exam_name: str,
        subject: str,
        classroom: str = "Room 401",
        duration_minutes: int = 180,
        invigilator: str = "Dr. Smith",
        camera_id: str = "CAM_01",
    ) -> ExamSession:
        exam_id = f"exam_{uuid.uuid4().hex[:8]}"
        session = ExamSession(
            id=exam_id,
            exam_name=exam_name,
            subject=subject,
            classroom=classroom,
            duration_minutes=duration_minutes,
            invigilator=invigilator,
            camera_id=camera_id,
            status="ACTIVE",
            total_registered=db.query(Student).count(),
            total_verified=0,
        )
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    def record_head_pose_event(
        self,
        db: DBSession,
        session_id: str,
        track_id: str,
        direction: str,
        yaw: float,
        pitch: float,
        roll: float,
        start_t: float,
        end_t: float,
        confidence: float,
    ) -> HeadPoseEventRecord:
        duration = max(0.1, end_t - start_t)
        evt_id = f"hp_{uuid.uuid4().hex[:10]}"

        # Alert criteria: sustained turn (> 3.0s) or rapid lateral movement
        is_candidate = (direction in ["LEFT", "RIGHT"] and duration >= 3.0) or (direction == "DOWN" and duration >= 15.0)

        record = HeadPoseEventRecord(
            id=evt_id,
            session_id=session_id,
            track_id=track_id,
            direction=direction,
            yaw=round(yaw, 1),
            pitch=round(pitch, 1),
            roll=round(roll, 1),
            start_timestamp_seconds=round(start_t, 2),
            end_timestamp_seconds=round(end_t, 2),
            duration_seconds=round(duration, 2),
            confidence=round(confidence, 3),
            is_exam_alert_candidate=is_candidate,
        )
        db.add(record)

        # Trigger Review Alert if candidate and exam session exists
        if is_candidate:
            exam = db.query(ExamSession).filter(ExamSession.id == session_id).first()
            if exam:
                alert_desc = f"Sustained {direction.lower()}-facing head orientation observed ({round(duration, 1)}s) from track {track_id}."
                self.create_review_alert(
                    db,
                    exam_session_id=session_id,
                    track_id=track_id,
                    alert_type=f"SUSTAINED_{direction}_HEAD_ORIENTATION",
                    description=alert_desc,
                    timestamp_sec=start_t,
                    severity="LOW" if duration < 5.0 else "MEDIUM",
                )

        db.commit()
        return record

    def record_object_event(
        self,
        db: DBSession,
        session_id: str,
        object_class: str,
        confidence: float,
        bbox: List[float],
        timestamp_sec: float,
        track_id: Optional[str] = None,
    ) -> ObjectDetectionEventRecord:
        evt_id = f"obj_{uuid.uuid4().hex[:10]}"
        ownership = "ASSOCIATED" if track_id else "UNCERTAIN"

        record = ObjectDetectionEventRecord(
            id=evt_id,
            session_id=session_id,
            track_id=track_id,
            object_class=object_class,
            confidence=round(confidence, 3),
            bbox=bbox,
            timestamp_seconds=round(timestamp_sec, 2),
            ownership_status=ownership,
        )
        db.add(record)

        exam = db.query(ExamSession).filter(ExamSession.id == session_id).first()
        if exam:
            self.create_review_alert(
                db,
                exam_session_id=session_id,
                track_id=track_id or "UNASSIGNED",
                alert_type="PROHIBITED_OBJECT_DETECTION",
                description=f"Observable {object_class} detected ({round(confidence*100, 0)}% conf). Ownership status: {ownership}.",
                timestamp_sec=timestamp_sec,
                severity="HIGH" if object_class == "cell_phone" else "MEDIUM",
            )

        db.commit()
        return record

    def create_review_alert(
        self,
        db: DBSession,
        exam_session_id: str,
        track_id: str,
        alert_type: str,
        description: str,
        timestamp_sec: float,
        severity: str = "MEDIUM",
        student_id: Optional[str] = None,
    ) -> ReviewAlert:
        alert_id = f"alt_{uuid.uuid4().hex[:8]}"
        alert = ReviewAlert(
            id=alert_id,
            exam_session_id=exam_session_id,
            track_id=track_id,
            student_id=student_id,
            alert_type=alert_type,
            description=description,
            timestamp_seconds=round(timestamp_sec, 2),
            severity=severity,
            review_status="PENDING",
        )
        db.add(alert)
        return alert

    def get_student_exam_report(self, db: DBSession, exam_session_id: str, student_id: str) -> Dict[str, Any]:
        """Generates an objective, observable examination audit report for a student."""
        student = db.query(Student).filter(Student.id == student_id).first()
        if not student:
            return {}

        exam = db.query(ExamSession).filter(ExamSession.id == exam_session_id).first()

        # Find linked checkin track
        checkin = (
            db.query(StudentCheckIn)
            .filter(StudentCheckIn.session_id == exam_session_id, StudentCheckIn.student_id == student_id)
            .first()
        )
        track_id = checkin.anonymous_track_id if checkin else None

        # Gather objective events
        head_events = []
        object_events = []
        alerts = []

        if track_id:
            head_events = (
                db.query(HeadPoseEventRecord)
                .filter(HeadPoseEventRecord.session_id == exam_session_id, HeadPoseEventRecord.track_id == track_id)
                .all()
            )
            object_events = (
                db.query(ObjectDetectionEventRecord)
                .filter(ObjectDetectionEventRecord.session_id == exam_session_id, ObjectDetectionEventRecord.track_id == track_id)
                .all()
            )
            alerts = (
                db.query(ReviewAlert)
                .filter(ReviewAlert.exam_session_id == exam_session_id, ReviewAlert.track_id == track_id)
                .all()
            )

        left_turns = sum(1 for e in head_events if e.direction == "LEFT")
        right_turns = sum(1 for e in head_events if e.direction == "RIGHT")
        down_duration = sum(e.duration_seconds for e in head_events if e.direction == "DOWN")

        return {
            "student_name": student.name,
            "roll_no": student.roll_no,
            "exam_name": exam.exam_name if exam else "Classroom Examination",
            "subject": exam.subject if exam else "General",
            "classroom": exam.classroom if exam else "Hall 1",
            "camera_track_id": track_id or "NOT_LINKED",
            "verification_status": "VERIFIED" if checkin else "UNVERIFIED",
            "observations": {
                "head_turns_left": left_turns,
                "head_turns_right": right_turns,
                "head_down_duration_seconds": round(down_duration, 1),
                "phone_detections": sum(1 for o in object_events if o.object_class == "cell_phone"),
                "total_events_recorded": len(head_events) + len(object_events),
            },
            "review_alerts": [
                {
                    "id": a.id,
                    "alert_type": a.alert_type,
                    "description": a.description,
                    "timestamp": f"{int(a.timestamp_seconds//60):02d}:{int(a.timestamp_seconds%60):02d}",
                    "severity": a.severity,
                    "status": a.review_status,
                }
                for a in alerts
            ],
            "human_review_notice": (
                "Notice: All recorded events represent observable physical postures and object geometries. "
                "ClassVision AI does NOT conclude cheating; human invigilator review and approval are mandatory."
            ),
        }


exam_service = ExaminationMonitoringService()

