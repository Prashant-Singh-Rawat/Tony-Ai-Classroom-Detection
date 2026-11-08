import base64
import numpy as np
import cv2
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.database.db import SessionLocal
from backend.app.database.models import Student, StudentAttendance, StudentCheckIn
from backend.app.services.tracking.temporal_tracker import temporal_tracker
from backend.app.services.student_registration_service import check_photo_quality, save_student_profile_photo

client = TestClient(app)


def generate_test_face_image_base64() -> str:
    """Generates a synthetic 640x480 test image with balanced lighting and a simple face-like pattern."""
    img = np.full((480, 640, 3), 128, dtype=np.uint8)
    # Draw oval head and eyes/mouth to trigger Haar Cascade / framing check
    cv2.ellipse(img, (320, 240), (90, 130), 0, 0, 360, (200, 180, 160), -1)
    cv2.circle(img, (285, 210), 12, (50, 40, 30), -1)
    cv2.circle(img, (355, 210), 12, (50, 40, 30), -1)
    cv2.ellipse(img, (320, 290), (35, 15), 0, 0, 180, (80, 40, 40), -1)
    _, buffer = cv2.imencode(".jpg", img)
    return "data:image/jpeg;base64," + base64.b64encode(buffer).decode("utf-8")


def test_photo_quality_check_endpoint():
    """Validates photo quality analysis endpoint (lighting, sharpness, face framing)."""
    photo_b64 = generate_test_face_image_base64()
    resp = client.post("/api/dataset/photo/check-quality", json={"photo_base64": photo_b64})
    assert resp.status_code == 200
    data = resp.json()

    assert "brightness" in data
    assert data["brightness_status"] in ("OPTIMAL", "TOO_DARK", "TOO_BRIGHT")
    assert "blur_score" in data
    assert data["blur_status"] in ("SHARP", "BLURRY")
    assert "face_detected" in data


def test_student_capture_registration_and_duplicate_prevention():
    """Validates instant student registration with reference portrait and duplicate roll prevention."""
    test_roll = "TEST_999"
    photo_b64 = generate_test_face_image_base64()

    # Clean up test student if existed
    db = SessionLocal()
    try:
        db.query(Student).filter(Student.roll_no == test_roll).delete()
        db.commit()
    finally:
        db.close()

    # 1. Register new student
    req_payload = {
        "name": "Test Student New",
        "roll_no": test_roll,
        "class_name": "ClassVision-2026",
        "section": "A",
        "department": "Computer Science",
        "semester": "6th",
        "email": "test999@institution.edu",
        "photo_base64": photo_b64,
        "session_id": "sess_test_reg",
        "link_track_id": "anon_003",
        "mark_present": True,
        "notes": "Registered via automated test",
    }
    resp = client.post("/api/dataset/student/capture-register", json=req_payload)
    assert resp.status_code == 200
    res_data = resp.json()
    assert res_data["name"] == "Test Student New"
    assert res_data["roll_no"] == test_roll
    assert res_data["anonymous_track_id"] == "anon_003"
    assert res_data["is_present"] is True
    assert res_data["verification_status"] == "VERIFIED"
    assert res_data["photo_url"] is not None

    # Verify student is in roster immediately
    att_resp = client.get("/api/dataset/attendance/sess_test_reg")
    assert att_resp.status_code == 200
    roster = att_resp.json()["roster"]
    found = next((s for s in roster if s["roll_no"] == test_roll), None)
    assert found is not None
    assert found["anonymous_track_id"] == "anon_003"
    assert found["is_present"] is True

    # 2. Try registering duplicate roll number -> Expect 400 Bad Request
    dup_resp = client.post("/api/dataset/student/capture-register", json=req_payload)
    assert dup_resp.status_code == 400
    assert "already registered" in dup_resp.json()["detail"]


def test_serve_student_photo_endpoint():
    """Validates serving registered reference photos."""
    test_roll = "TEST_999"
    stu_id = f"stu_{test_roll}"
    resp = client.get(f"/api/dataset/photos/{stu_id}/frontal.jpg")
    assert resp.status_code == 200
    assert resp.headers["content-type"] in ("image/jpeg", "image/jpg")


def test_dynamic_active_tracks_and_unassigned_calculation():
    """Validates /api/dataset/tracks/active returns active, assigned, and unassigned tracks."""
    resp = client.get("/api/dataset/tracks/active?session_id=sess_live")
    assert resp.status_code == 200
    data = resp.json()

    assert "active_tracks" in data
    assert "assigned_tracks" in data
    assert "unassigned_tracks" in data
    # No unassigned track should appear in assigned tracks
    for u in data["unassigned_tracks"]:
        assert u not in data["assigned_tracks"]


def test_one_to_one_track_ownership_and_duplicate_prevention():
    """Validates that one active track can only be linked to one student per session."""
    session_id = "sess_test_1to1"
    # Ensure fresh session state
    client.post("/api/dataset/session/reset", json={"session_id": session_id})

    # Link anon_005 to Prashant (stu_18)
    res_link = client.post(
        "/api/dataset/track/associate",
        json={
            "student_id_or_roll": "18",
            "anonymous_track_id": "anon_005",
            "session_id": session_id,
        },
    )
    assert res_link.status_code == 200

    # Check that anon_005 is linked to Prashant
    att1 = client.get(f"/api/dataset/attendance/{session_id}").json()
    p18 = next((s for s in att1["roster"] if s["student_id"] == "stu_18"), None)
    assert p18["anonymous_track_id"] == "anon_005"

    # Now attempt to link anon_005 to Abhishek (stu_4, Roll 4) -> Expect 409 Conflict due to track exclusivity
    resp_conflict = client.post(
        "/api/dataset/track/associate",
        json={
            "student_id_or_roll": "4",
            "anonymous_track_id": "anon_005",
            "session_id": session_id,
        },
    )
    assert resp_conflict.status_code == 409
    assert "already assigned" in resp_conflict.json()["detail"]

    # Explicitly unlink from Prashant first
    unlink_res = client.post(
        "/api/dataset/track/unlink",
        json={"student_id": "stu_18", "session_id": session_id},
    )
    assert unlink_res.status_code == 200

    # Now linking to Abhishek succeeds
    link_res = client.post(
        "/api/dataset/track/associate",
        json={
            "student_id_or_roll": "4",
            "anonymous_track_id": "anon_005",
            "session_id": session_id,
        },
    )
    assert link_res.status_code == 200

    # Verify anon_005 is now linked to Abhishek and unlinked from Prashant
    att2 = client.get(f"/api/dataset/attendance/{session_id}").json()
    p18_after = next((s for s in att2["roster"] if s["student_id"] == "stu_18"), None)
    s4_after = next((s for s in att2["roster"] if s["student_id"] == "stu_4"), None)

    assert s4_after["anonymous_track_id"] == "anon_005"
    assert p18_after["anonymous_track_id"] is None
    assert p18_after["camera_tracking_status"] == "NOT_IN_FRAME"


def test_unlink_track_endpoint():
    """Validates unlinking a track while preserving student verification record."""
    session_id = "sess_test_unlink"
    client.post(
        "/api/dataset/track/associate",
        json={
            "student_id_or_roll": "18",
            "anonymous_track_id": "anon_008",
            "session_id": session_id,
        },
    )

    # Unlink
    resp = client.post(
        "/api/dataset/track/unlink",
        json={"student_id": "stu_18", "session_id": session_id},
    )
    assert resp.status_code == 200

    # Verify track is unlinked
    att = client.get(f"/api/dataset/attendance/{session_id}").json()
    p18 = next((s for s in att["roster"] if s["student_id"] == "stu_18"), None)
    assert p18["anonymous_track_id"] is None
    assert p18["camera_tracking_status"] == "NOT_IN_FRAME"


def test_session_reset_and_start_endpoints():
    """Validates session track reset and new session initialization."""
    session_id = "sess_test_reset"
    client.post(
        "/api/dataset/track/associate",
        json={
            "student_id_or_roll": "18",
            "anonymous_track_id": "anon_009",
            "session_id": session_id,
        },
    )

    # Reset session tracks
    reset_resp = client.post("/api/dataset/session/reset", json={"session_id": session_id})
    assert reset_resp.status_code == 200

    # Verify tracks cleared
    att = client.get(f"/api/dataset/attendance/{session_id}").json()
    for s in att["roster"]:
        assert s["anonymous_track_id"] is None

    # Start new session
    start_resp = client.post("/api/dataset/session/start", json={"session_name": "sess_fresh_test"})
    assert start_resp.status_code == 200
    assert start_resp.json()["session_id"] == "sess_fresh_test"


def test_student_profile_management_lifecycle():
    """Validates get, update, and deactivation of student profiles."""
    test_roll = "TEST_999"
    stu_id = f"stu_{test_roll}"

    # Get Profile
    get_resp = client.get(f"/api/dataset/student/{stu_id}")
    assert get_resp.status_code == 200
    prof = get_resp.json()
    assert prof["roll_no"] == test_roll

    # Update Profile
    upd_resp = client.put(
        f"/api/dataset/student/{stu_id}",
        json={"name": "Test Student Updated", "department": "Data Science"},
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()["student"]["name"] == "Test Student Updated"
    assert upd_resp.json()["student"]["department"] == "Data Science"

    # Deactivate Student
    del_resp = client.delete(f"/api/dataset/student/{stu_id}")
    assert del_resp.status_code == 200
    assert "deactivated" in del_resp.json()["message"]

    # Verify deactivation reflected
    prof_after = client.get(f"/api/dataset/student/{stu_id}").json()
    assert prof_after["is_active"] is False

    # Clean up test student from DB
    db = SessionLocal()
    try:
        db.query(StudentAttendance).filter(StudentAttendance.student_id == stu_id).delete()
        db.query(StudentCheckIn).filter(StudentCheckIn.student_id == stu_id).delete()
        db.query(Student).filter(Student.id == stu_id).delete()
        db.commit()
    finally:
        db.close()

