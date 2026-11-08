"""
tests/api/test_student_verification.py — Tests for Student Verification & Camera Overlay Association
=====================================================================================================
Validates:
1. Student QR/ID check-in correctly links anonymous camera track ID.
2. Attendance roster reflects the verified identity and track.
3. BoundingBox schema contains studentName, rollNo, and verificationStatus.
4. Anonymous track mapping assigns VERIFIED identity without face recognition.
"""

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.schemas.detections import BoundingBox
from backend.app.database.db import SessionLocal
from backend.app.database import models


@pytest.fixture
def client():
    return TestClient(app)


def test_bounding_box_student_fields():
    """Validates BoundingBox schema has studentName, rollNo, and verificationStatus."""
    b = BoundingBox(
        id="anon_001",
        x=10.0,
        y=20.0,
        w=30.0,
        h=40.0,
        studentName="Prashant",
        rollNo="018",
        verificationStatus="VERIFIED",
    )
    dumped = b.model_dump(by_alias=True)
    assert dumped["studentName"] == "Prashant"
    assert dumped["rollNo"] == "018"
    assert dumped["verificationStatus"] == "VERIFIED"


def test_student_checkin_and_attendance_link(client):
    """Verifies student check-in links student to anonymous track and attendance."""
    session_id = "test_sess_verify"
    roster_resp = client.get(f"/api/dataset/attendance/{session_id}")
    assert roster_resp.status_code == 200
    roster_data = roster_resp.json()
    assert roster_data["total_students"] >= 49

    first_student = roster_data["roster"][0]
    roll_no = first_student["roll_no"]
    track_id = "anon_001"

    # Check in student with roll_no and track anon_001
    checkin_resp = client.post(
        "/api/dataset/check-in",
        json={
            "roll_no": roll_no,
            "session_id": session_id,
            "verified_method": "QR_CODE",
            "anonymous_track_id": track_id,
        },
    )
    assert checkin_resp.status_code == 200
    data = checkin_resp.json()
    assert data["verification_status"] == "VERIFIED"
    assert data["roll_no"] == roll_no
    assert data["anonymous_track_id"] == track_id

    # Verify session attendance roster returns this link
    att_resp = client.get(f"/api/dataset/attendance/{session_id}")
    assert att_resp.status_code == 200
    att_data = att_resp.json()
    assert att_data["present_count"] >= 1

    matched = next((s for s in att_data["roster"] if s["roll_no"] == roll_no), None)
    assert matched is not None
    assert matched["is_present"] is True
    assert matched["verification_status"] == "VERIFIED"
    assert matched["anonymous_track_id"] == track_id


def test_verified_track_lookup_mapping(client):
    """Validates database lookup correctly resolves track IDs to student records."""
    session_id = "test_sess_verify"
    # Ensure checkin is done
    roster = client.get(f"/api/dataset/attendance/{session_id}").json()
    first_student = roster["roster"][0]
    roll_no = first_student["roll_no"]
    track_id = "anon_001"

    client.post(
        "/api/dataset/check-in",
        json={
            "roll_no": roll_no,
            "session_id": session_id,
            "verified_method": "QR_CODE",
            "anonymous_track_id": track_id,
        },
    )

    db = SessionLocal()
    try:
        checkins = (
            db.query(models.StudentCheckIn, models.Student)
            .join(models.Student, models.StudentCheckIn.student_id == models.Student.id)
            .filter(
                models.StudentCheckIn.session_id == session_id,
                models.StudentCheckIn.verification_status == "VERIFIED",
                models.Student.roll_no == roll_no,
            )
            .all()
        )
        assert len(checkins) >= 1
        chk, stu = checkins[0]
        assert chk.anonymous_track_id == track_id
        assert stu.roll_no == roll_no
        assert stu.name is not None
    finally:
        db.close()
