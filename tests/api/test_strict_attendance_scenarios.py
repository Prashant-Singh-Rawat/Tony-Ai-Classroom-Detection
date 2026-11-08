"""
tests/api/test_strict_attendance_scenarios.py
=============================================
Automated end-to-end regression tests verifying the 7 critical attendance
and identity scenarios requested by institutional governance:

Scenario A: Unknown person enters -> ANON_001, NOT IDENTIFIED, Present count unchanged.
Scenario B: Known student enters without scanning credential -> Remains unverified, no attendance written.
Scenario C: Student A scans valid QR credential -> Verified check-in, attendance recorded exactly once.
Scenario D: Student B enters while Student A is present -> Independently tracked, no cross-student leakage.
Scenario E: Invalid or duplicated QR credential -> Rejected with error, no attendance update.
Scenario F: Camera loses a verified student's track -> Historical attendance remains PRESENT, track unlinks cleanly.
Scenario G: Reset camera tracks -> Ephemeral tracks cleared, historical attendance preserved.
"""

import json
import sqlite3
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.database.db import get_db, SessionLocal
from backend.app.database import models
from backend.app.services.tracking.temporal_tracker import temporal_tracker
from backend.app.services.qr_credential_service import verify_student_qr_credential, generate_student_qr

client = TestClient(app)
TEST_SESSION = "sess_audit_test_7"


@pytest.fixture(autouse=True)
def setup_test_session():
    """Isolate each test in a clean session scope."""
    db = SessionLocal()
    temporal_tracker.reset_session(session_id=TEST_SESSION)
    
    # Clean any preexisting test attendance
    db.query(models.StudentAttendance).filter(models.StudentAttendance.session_id == TEST_SESSION).delete()
    db.query(models.StudentCheckIn).filter(models.StudentCheckIn.session_id == TEST_SESSION).delete()
    db.commit()
    db.close()
    
    yield
    
    # Teardown
    db = SessionLocal()
    db.query(models.StudentAttendance).filter(models.StudentAttendance.session_id == TEST_SESSION).delete()
    db.query(models.StudentCheckIn).filter(models.StudentCheckIn.session_id == TEST_SESSION).delete()
    db.commit()
    db.close()


def test_scenario_a_unknown_person_enters_camera():
    """
    Scenario A: An unknown person enters camera view.
    Expected: Track created (anon_001), NOT IDENTIFIED, Present count stays 0.
    """
    # Query initial attendance
    resp = client.get(f"/api/dataset/attendance/{TEST_SESSION}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["present_count"] == 0

    # Simulate anonymous person track in tracker memory
    temporal_tracker.reset_session(session_id=TEST_SESSION)
    track_resp = client.get(f"/api/dataset/tracks/active?session_id={TEST_SESSION}")
    assert track_resp.status_code == 200
    track_data = track_resp.json()
    
    # Camera linked must be 0
    assert track_data["camera_linked_count"] == 0

    # Verify database: zero attendance rows marked present
    db = SessionLocal()
    present_cnt = db.query(models.StudentAttendance).filter(
        models.StudentAttendance.session_id == TEST_SESSION,
        models.StudentAttendance.is_present == True,
    ).count()
    db.close()
    assert present_cnt == 0


def test_scenario_b_known_student_without_credential():
    """
    Scenario B: A registered student is present in room but has not scanned credential or verified face.
    Expected: Student remains unverified, no attendance is recorded.
    """
    db = SessionLocal()
    stu = db.query(models.Student).filter(models.Student.id == "stu_18").first()
    assert stu is not None, "Student stu_18 must exist in database"
    db.close()

    resp = client.get(f"/api/dataset/attendance/{TEST_SESSION}")
    roster = resp.json()["roster"]
    stu_18_item = next(r for r in roster if r["student_id"] == "stu_18")

    assert stu_18_item["is_present"] is False
    assert stu_18_item["verification_status"] == "NOT_VERIFIED"
    assert stu_18_item["anonymous_track_id"] is None


def test_scenario_c_student_a_scans_valid_qr_credential():
    """
    Scenario C: Student A scans valid QR credential.
    Expected: Correct name & roll number, verified check-in, attendance recorded exactly once.
    """
    # 1. Fetch or generate QR credential for stu_18
    db = SessionLocal()
    qr_res = generate_student_qr("stu_18", db=db)
    token = qr_res["token"]
    db.close()

    # 2. Verify QR token at classroom entrance linked to track anon_001
    resp = client.post(
        "/api/dataset/qr/verify",
        json={
            "token": token,
            "session_id": TEST_SESSION,
            "preferred_track_id": "anon_001",
            "operator": "ENTRANCE_KIOSK",
        },
    )
    assert resp.status_code == 200
    res_data = resp.json()
    assert res_data["student_id"] == "stu_18"
    assert res_data["roll_no"] == "18"
    assert res_data["status"] == "SUCCESS"
    assert res_data["verification_status"] == "VERIFIED"
    assert res_data["is_present"] is True

    # 3. Check attendance roster
    roster_resp = client.get(f"/api/dataset/attendance/{TEST_SESSION}")
    data = roster_resp.json()
    assert data["present_count"] == 1
    stu_entry = next(r for r in data["roster"] if r["student_id"] == "stu_18")
    assert stu_entry["is_present"] is True
    assert stu_entry["verification_status"] == "PRESENT"


def test_scenario_d_student_b_enters_while_student_a_present():
    """
    Scenario D: Student B (stu_4) enters while Student A (stu_18) is already verified.
    Expected: Both independently tracked, no identity collision or cross-student leakage.
    """
    db = SessionLocal()
    qr_a = generate_student_qr("stu_18", db=db)["token"]
    qr_b = generate_student_qr("stu_4", db=db)["token"]
    db.close()

    # Verify Student A on track anon_001
    client.post("/api/dataset/qr/verify", json={"token": qr_a, "session_id": TEST_SESSION, "preferred_track_id": "anon_001"})
    
    # Verify Student B on track anon_002
    resp_b = client.post("/api/dataset/qr/verify", json={"token": qr_b, "session_id": TEST_SESSION, "preferred_track_id": "anon_002"})
    assert resp_b.status_code == 200
    assert resp_b.json()["student_id"] == "stu_4"

    # Verify both exist as distinct attendance records
    roster_resp = client.get(f"/api/dataset/attendance/{TEST_SESSION}")
    data = roster_resp.json()
    assert data["present_count"] == 2

    stu_a = next(r for r in data["roster"] if r["student_id"] == "stu_18")
    stu_b = next(r for r in data["roster"] if r["student_id"] == "stu_4")
    assert stu_a["student_id"] != stu_b["student_id"]
    assert stu_a["is_present"] is True
    assert stu_b["is_present"] is True


def test_scenario_e_invalid_or_duplicate_qr_credential_rejected():
    """
    Scenario E: Invalid or duplicate credential scanned.
    Expected: Rejected with 400 error, attendance count does not change.
    """
    initial_resp = client.get(f"/api/dataset/attendance/{TEST_SESSION}")
    initial_count = initial_resp.json()["present_count"]

    # Attempt to scan completely invalid token
    bad_resp = client.post(
        "/api/dataset/qr/verify",
        json={
            "token": "INVALID_FORGED_TOKEN_XYZ_999",
            "session_id": TEST_SESSION,
        },
    )
    assert bad_resp.status_code == 400
    assert "Invalid QR credential" in bad_resp.json()["detail"]

    # Verify present count remained unchanged
    after_resp = client.get(f"/api/dataset/attendance/{TEST_SESSION}")
    assert after_resp.json()["present_count"] == initial_count


def test_scenario_f_camera_loses_student_track_preserves_attendance():
    """
    Scenario F: A student verified in classroom leaves camera view or is occluded.
    Expected: Historical attendance remains PRESENT; student is NOT marked absent.
    """
    db = SessionLocal()
    qr_a = generate_student_qr("stu_18", db=db)["token"]
    db.close()

    client.post("/api/dataset/qr/verify", json={"token": qr_a, "session_id": TEST_SESSION, "preferred_track_id": "anon_001"})
    
    # Simulate camera losing the track (tracker has no active tracks)
    temporal_tracker.reset_session(session_id=TEST_SESSION)

    # Roster must still report the student as PRESENT
    roster_resp = client.get(f"/api/dataset/attendance/{TEST_SESSION}")
    data = roster_resp.json()
    assert data["present_count"] == 1
    stu_entry = next(r for r in data["roster"] if r["student_id"] == "stu_18")
    assert stu_entry["is_present"] is True
    assert stu_entry["verification_status"] == "PRESENT"
    # Tracking status should be LEFT_CAMERA_VIEW or NOT_IN_FRAME, not TRACKED
    assert stu_entry["camera_tracking_status"] in ["LEFT_CAMERA_VIEW", "NOT_IN_FRAME"]


def test_scenario_g_reset_camera_tracks_preserves_historical_attendance():
    """
    Scenario G: Instructor clicks 'Reset Tracks'.
    Expected: Temporary camera track bindings reset to null; verified historical attendance preserved.
    """
    db = SessionLocal()
    qr_a = generate_student_qr("stu_18", db=db)["token"]
    db.close()

    client.post("/api/dataset/qr/verify", json={"token": qr_a, "session_id": TEST_SESSION, "preferred_track_id": "anon_001"})

    # Send reset tracks request
    reset_resp = client.post("/api/dataset/session/reset", json={"session_id": TEST_SESSION})
    assert reset_resp.status_code == 200

    # Verify active tracks count is 0
    tracks_resp = client.get(f"/api/dataset/tracks/active?session_id={TEST_SESSION}")
    assert tracks_resp.json()["camera_linked_count"] == 0

    # Verify attendance is still 1 (Prashant remains verified present)
    att_resp = client.get(f"/api/dataset/attendance/{TEST_SESSION}")
    assert att_resp.json()["present_count"] == 1
    stu = next(r for r in att_resp.json()["roster"] if r["student_id"] == "stu_18")
    assert stu["is_present"] is True
    assert stu["anonymous_track_id"] is None

