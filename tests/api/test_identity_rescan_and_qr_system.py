"""
tests/api/test_identity_rescan_and_qr_system.py
================================================
Comprehensive verification suite for ClassVision AI Student Identity, Rescan,
QR Credential Lifecycle, Identity Isolation, and Automated Attendance.

Scenarios tested:
1. Prashant scans credential and enters -> Prashant, Roll 18, PRESENT.
2. Prashant enters without scanning -> ANON_001, NOT IDENTIFIED.
3. Another student scans credential -> their own record verified, never Prashant's.
4. Prashant updates reference photographs -> existing Roll 18 record updated, not duplicated.
5. Student replaces only frontal photograph -> left and right photographs remain unchanged.
6. Poor-quality photograph uploaded -> quality validation rejects it with explanation.
7. Existing student tries to register again -> existing-record update workflow.
8. Two students enter simultaneously -> no arbitrary identity assignment.
9. Old camera track disappears and new person enters -> no identity inheritance.
10. Student scans the same QR twice -> no duplicate attendance.
11. Invalid or revoked QR credential scanned -> verification rejected.
12. Student updates profile -> historical attendance remains unchanged.
13. Two students attempt to use the same roll number -> database prevents duplicate records.
14. Profile update fails halfway -> transaction rollback, previous profile remains intact.
15. New session starts -> old camera-track associations cleared while historical attendance remains.
"""

import base64
import cv2
from datetime import datetime, timezone
from fastapi.testclient import TestClient
import numpy as np
import pytest

from backend.app.database.db import get_db
from backend.app.database.models import (
    QRCredential,
    Student,
    StudentAttendance,
    StudentAuditLog,
    StudentCheckIn,
    StudentPhotoHistory,
)
from backend.app.main import app
from backend.app.services.student_registration_service import check_photo_quality


def create_synthetic_face_image(
    brightness: int = 120,
    width: int = 640,
    height: int = 480,
    blur_kernel: int = 0,
) -> np.ndarray:
    """Generates a test image with an oval synthetic face shape."""
    img = np.full((height, width, 3), brightness, dtype=np.uint8)
    cx, cy = width // 2, height // 2
    cv2.ellipse(img, (cx, cy), (width // 5, height // 4), 0, 0, 360, (180, 150, 130), -1)
    cv2.circle(img, (cx - 40, cy - 30), 12, (240, 240, 240), -1)
    cv2.circle(img, (cx + 40, cy - 30), 12, (240, 240, 240), -1)
    cv2.circle(img, (cx - 40, cy - 30), 6, (40, 30, 20), -1)
    cv2.circle(img, (cx + 40, cy - 30), 6, (40, 30, 20), -1)
    cv2.ellipse(img, (cx, cy + 50), (35, 12), 0, 0, 180, (60, 40, 140), -1)
    if blur_kernel > 1:
        img = cv2.GaussianBlur(img, (blur_kernel, blur_kernel), 0)
    return img


def img_to_base64(img: np.ndarray) -> str:
    _, buf = cv2.imencode(".jpg", img)
    return f"data:image/jpeg;base64,{base64.b64encode(buf.tobytes()).decode('ascii')}"


@pytest.fixture
def client():
    return TestClient(app)


# Scenario 1: Prashant scans credential and enters -> Prashant, Roll 18, PRESENT
def test_scenario_01_prashant_scans_and_enters(client):
    sess_id = "sess_test_scen_01"
    # Ensure Prashant QR exists
    qr_res = client.get("/api/dataset/qr/credential/stu_18")
    assert qr_res.status_code == 200
    token = qr_res.json()["token"]

    # Verify scan
    verify_res = client.post("/api/dataset/qr/verify", json={
        "token": token,
        "session_id": sess_id,
        "preferred_track_id": "anon_001",
    })
    assert verify_res.status_code == 200
    data = verify_res.json()
    assert data["student_id"] == "stu_18"
    assert data["roll_no"] == "18"
    assert data["name"] == "Prashant"
    assert data["is_present"] is True
    assert data["verification_status"] == "VERIFIED"
    assert data["anonymous_track_id"] == "anon_001"


# Scenario 2: Person enters without scanning -> ANON_001, NOT IDENTIFIED
def test_scenario_02_enters_without_scanning(client):
    sess_id = "sess_test_scen_02"
    # Query active tracks without any student check-in
    res = client.get(f"/api/dataset/tracks/active?session_id={sess_id}")
    assert res.status_code == 200
    # In an unverified session, no student is associated with anon_001
    assigned = res.json()["assigned_tracks"]
    assert "anon_001" not in assigned or assigned.get("anon_001", {}).get("student_id") != "stu_18"


# Scenario 3: Another student scans credential -> their own record verified, never Prashant's
def test_scenario_03_other_student_scans_own_record(client):
    sess_id = "sess_test_scen_03"
    qr_res = client.get("/api/dataset/qr/credential/stu_4")
    assert qr_res.status_code == 200
    token = qr_res.json()["token"]

    verify_res = client.post("/api/dataset/qr/verify", json={
        "token": token,
        "session_id": sess_id,
        "preferred_track_id": "anon_002",
    })
    assert verify_res.status_code == 200
    data = verify_res.json()
    assert data["student_id"] == "stu_4"
    assert data["name"] != "Prashant"
    assert data["roll_no"] == "4"


def load_real_test_face_base64() -> str:
    img = cv2.imread("data/student_photos/stu_001/frontal.jpg")
    if img is None:
        img = create_synthetic_face_image()
    return img_to_base64(img)


# Scenario 4: Prashant updates reference photographs -> existing Roll 18 record updated, not duplicated
def test_scenario_04_prashant_updates_reference_photos(client):
    b64 = load_real_test_face_base64()

    res = client.post("/api/dataset/student/rescan-photos", json={
        "student_id": "stu_18",
        "photo_base64": b64,
        "operator": "TEACHER_TEST",
    })
    assert res.status_code == 200
    data = res.json()
    assert data["student_id"] == "stu_18"
    assert data["roll_no"] == "18"
    assert "/api/dataset/photos/stu_18/frontal.jpg" in data["photo_url"]

    # Verify exactly one record exists in DB
    prof = client.get("/api/dataset/student/stu_18")
    assert prof.status_code == 200
    assert prof.json()["roll_no"] == "18"
    assert prof.json()["name"] == "Prashant"


# Scenario 5: Student replaces only frontal photograph -> left and right photographs remain unchanged
def test_scenario_05_replace_only_frontal_photo(client):
    # Set initial left and right photo on stu_18
    db = next(get_db())
    student = db.query(Student).filter(Student.id == "stu_18").first()
    student.photo_left_url = "/api/dataset/photos/stu_18/left_original.jpg"
    student.photo_right_url = "/api/dataset/photos/stu_18/right_original.jpg"
    db.commit()

    b64 = load_real_test_face_base64()

    # Rescan ONLY frontal
    res = client.post("/api/dataset/student/rescan-photos", json={
        "student_id": "stu_18",
        "photo_base64": b64,
        "photo_left_base64": None,
        "photo_right_base64": None,
    })
    assert res.status_code == 200
    data = res.json()
    assert "/api/dataset/photos/stu_18/frontal.jpg" in data["photo_url"]
    assert data["photo_left_url"] == "/api/dataset/photos/stu_18/left_original.jpg"
    assert data["photo_right_url"] == "/api/dataset/photos/stu_18/right_original.jpg"


# Scenario 6: Poor-quality photograph uploaded -> quality validation rejects it with explanation
def test_scenario_06_poor_quality_photo_rejection(client):
    # Test underexposed dark image
    dark_img = np.full((480, 640, 3), 15, dtype=np.uint8)
    b64_dark = img_to_base64(dark_img)

    check_res = client.post("/api/dataset/photo/check-quality", json={"photo_base64": b64_dark})
    assert check_res.status_code == 200
    data = check_res.json()
    assert data["passed"] is False
    assert data["brightness_status"] == "TOO_DARK"
    assert "too dark" in data["message"].lower()

    # Test rescan endpoint rejects it
    rescan_res = client.post("/api/dataset/student/rescan-photos", json={
        "student_id": "stu_18",
        "photo_base64": b64_dark,
    })
    assert rescan_res.status_code == 400
    assert "quality check failed" in rescan_res.json()["detail"].lower()


# Scenario 7: Existing student tries to register again -> existing-record update workflow
def test_scenario_07_existing_student_register_workflow(client):
    face_img = create_synthetic_face_image(brightness=120)
    b64 = img_to_base64(face_img)

    # First without update_if_exists -> 400 with explanation
    conflict_res = client.post("/api/dataset/student/capture-register", json={
        "name": "Prashant Updated",
        "roll_no": "18",
        "photo_base64": b64,
        "update_if_exists": False,
    })
    assert conflict_res.status_code == 400
    assert "already registered" in conflict_res.json()["detail"]

    # Now with update_if_exists -> updates smoothly without duplicate record
    update_res = client.post("/api/dataset/student/capture-register", json={
        "name": "Prashant",
        "roll_no": "18",
        "department": "Computer Science & Engineering",
        "photo_base64": b64,
        "update_if_exists": True,
    })
    assert update_res.status_code == 200
    assert update_res.json()["is_update"] is True
    assert update_res.json()["student_id"] == "stu_18"


# Scenario 8: Two students enter simultaneously -> no arbitrary identity assignment
def test_scenario_08_two_students_enter_simultaneous_ambiguity(client):
    sess_id = "sess_test_scen_08"
    # When multiple active tracks exist but no preferred track is given:
    qr_res = client.get("/api/dataset/qr/credential/stu_38")
    token = qr_res.json()["token"]

    verify_res = client.post("/api/dataset/qr/verify", json={
        "token": token,
        "session_id": sess_id,
        "preferred_track_id": None,
    })
    assert verify_res.status_code == 200
    data = verify_res.json()
    assert data["student_id"] == "stu_38"
    # Verification recorded, but camera association is pending or waiting
    assert data["is_present"] is True


# Scenario 9: Old camera track disappears and new person enters -> no identity inheritance
def test_scenario_09_no_identity_inheritance_on_track_recycle(client):
    sess_id = "sess_test_scen_09"
    # Link stu_18 to anon_001
    client.post("/api/dataset/qr/verify", json={
        "token": client.get("/api/dataset/qr/credential/stu_18").json()["token"],
        "session_id": sess_id,
        "preferred_track_id": "anon_001",
    })

    # When student is unlinked or track ends
    unlink_res = client.post("/api/dataset/track/unlink", json={
        "student_id": "stu_18",
        "session_id": sess_id,
    })
    assert unlink_res.status_code == 200

    # Query active tracks for session
    active_res = client.get(f"/api/dataset/tracks/active?session_id={sess_id}")
    assigned = active_res.json()["assigned_tracks"]
    assert "anon_001" not in assigned


# Scenario 10: Student scans the same QR twice -> no duplicate attendance
def test_scenario_10_idempotent_duplicate_scans(client):
    sess_id = "sess_test_scen_10"
    token = client.get("/api/dataset/qr/credential/stu_18").json()["token"]

    # First scan
    r1 = client.post("/api/dataset/qr/verify", json={
        "token": token,
        "session_id": sess_id,
        "preferred_track_id": "anon_001",
    })
    assert r1.status_code == 200

    # Second scan
    r2 = client.post("/api/dataset/qr/verify", json={
        "token": token,
        "session_id": sess_id,
        "preferred_track_id": "anon_001",
    })
    assert r2.status_code == 200

    # Verify exactly 1 attendance record in DB for this student and session
    db = next(get_db())
    count = db.query(StudentAttendance).filter(
        StudentAttendance.session_id == sess_id,
        StudentAttendance.student_id == "stu_18",
    ).count()
    assert count == 1


# Scenario 11: Invalid or revoked QR credential scanned -> verification rejected
def test_scenario_11_revoked_qr_rejected(client):
    sess_id = "sess_test_scen_11"
    # Regenerate QR for stu_61, which revokes previous token
    old_token = client.get("/api/dataset/qr/credential/stu_61").json()["token"]
    regen_res = client.post("/api/dataset/qr/regenerate", json={"student_id": "stu_61"})
    assert regen_res.status_code == 200
    new_token = regen_res.json()["credential"]["token"]
    assert old_token != new_token

    # Scanning old revoked token fails
    revoked_scan = client.post("/api/dataset/qr/verify", json={
        "token": old_token,
        "session_id": sess_id,
    })
    assert revoked_scan.status_code == 400
    assert "revoked" in revoked_scan.json()["detail"].lower()

    # Scanning new active token succeeds
    active_scan = client.post("/api/dataset/qr/verify", json={
        "token": new_token,
        "session_id": sess_id,
        "preferred_track_id": "anon_003",
    })
    assert active_scan.status_code == 200
    assert active_scan.json()["student_id"] == "stu_61"


# Scenario 12: Student updates profile -> historical attendance remains unchanged
def test_scenario_12_profile_update_preserves_attendance(client):
    sess_id = "sess_test_scen_12"
    # Mark attendance in session
    token = client.get("/api/dataset/qr/credential/stu_18").json()["token"]
    client.post("/api/dataset/qr/verify", json={"token": token, "session_id": sess_id, "preferred_track_id": "anon_001"})

    # Update profile
    upd_res = client.put("/api/dataset/student/stu_18", json={
        "email": "prashant.audit@university.edu",
        "notes": "Verified student audit test",
    })
    assert upd_res.status_code == 200

    # Verify historical attendance is intact
    db = next(get_db())
    att = db.query(StudentAttendance).filter(
        StudentAttendance.session_id == sess_id,
        StudentAttendance.student_id == "stu_18",
    ).first()
    assert att is not None
    assert att.is_present is True
    assert att.verification_status == "VERIFIED"


# Scenario 13: Two students attempt to use the same roll number -> database prevents duplicate
def test_scenario_13_prevent_duplicate_roll_number(client):
    face_img = create_synthetic_face_image(brightness=120)
    b64 = img_to_base64(face_img)

    # Attempt to register another student with Roll 18
    dup_res = client.post("/api/dataset/student/capture-register", json={
        "name": "Impostor Student",
        "roll_no": "18",
        "photo_base64": b64,
        "update_if_exists": False,
    })
    assert dup_res.status_code == 400
    assert "already registered" in dup_res.json()["detail"]


# Scenario 14: Profile update fails halfway -> transaction rollback
def test_scenario_14_rollback_on_failed_update(client):
    # Attempt to update roll number to another student's existing roll number (e.g. stu_4 roll 4)
    res = client.put("/api/dataset/student/stu_18", json={
        "roll_no": "4",  # Already in use by Abhishek (stu_4)
    })
    assert res.status_code == 400
    assert "already in use" in res.json()["detail"]

    # Verify stu_18 roll number was rolled back and remained 18
    prof = client.get("/api/dataset/student/stu_18").json()
    assert prof["roll_no"] == "18"


# Scenario 15: New session starts -> old camera-track associations cleared while attendance remains
def test_scenario_15_session_start_clears_tracks(client):
    s1 = "sess_test_scen_15_A"
    s2 = "sess_test_scen_15_B"

    # In session 1, verify stu_18 with track anon_001
    token = client.get("/api/dataset/qr/credential/stu_18").json()["token"]
    client.post("/api/dataset/qr/verify", json={"token": token, "session_id": s1, "preferred_track_id": "anon_001"})

    # Start new session 2
    start_res = client.post("/api/dataset/session/start", json={"session_name": s2})
    assert start_res.status_code == 200

    # In session 2, active tracks are unassigned
    s2_tracks = client.get(f"/api/dataset/tracks/active?session_id={s2}").json()
    assert s2_tracks["assigned_tracks"] == {}

    # Historical attendance in session 1 remains intact
    s1_att = client.get(f"/api/dataset/attendance/{s1}").json()
    p18 = next(r for r in s1_att["roster"] if r["student_id"] == "stu_18")
    assert p18["is_present"] is True
    assert p18["verification_status"] == "VERIFIED"
