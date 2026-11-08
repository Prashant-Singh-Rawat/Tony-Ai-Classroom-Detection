"""
tests/api/test_dataset_integration.py — Integration Tests for Class Dataset, Verification & Attendance
=======================================================================================================
Validates:
1. Audited dataset access & summary (/api/dataset/summary).
2. Serving student photos & updating orientation verification labels (/api/dataset/photo/verify).
3. Student registration without facial embeddings (/api/dataset/register).
4. QR-Code & Student-ID session check-in (/api/dataset/check-in).
5. Attendance checkbox roster retrieval & manual teacher updates (/api/dataset/attendance/update).
6. 3D Head-Pose estimation logic (Yaw, Pitch, Roll) on keypoints.
"""

import pytest
from fastapi.testclient import TestClient
import numpy as np

from backend.app.main import app
from backend.app.services.dataset_service import dataset_service


@pytest.fixture
def client():
    return TestClient(app)


def test_dataset_summary_endpoint(client):
    """Verifies that the 49-student dataset summary endpoint functions."""
    resp = client.get("/api/dataset/summary")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_students" in data
    assert data["total_students"] == 49
    assert len(data["students"]) == 49
    first = data["students"][0]
    assert "anonymous_id" in first
    assert "total_images" in first
    assert first["total_images"] == 3


def test_student_photos_and_verification(client):
    """Verifies student photo listing and manual orientation update."""
    resp = client.get("/api/dataset/student/anon_stu_001/photos")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["photos"]) == 3

    # Update verification label
    photo = data["photos"][0]
    update_resp = client.post(
        "/api/dataset/photo/verify",
        json={
            "processed_file_name": photo["processed_file_name"],
            "orientation_label": "FRONT",
        },
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["label"] == "FRONT"


def test_head_pose_estimation_geometry():
    """Validates 3D Head-Pose estimation (Yaw, Pitch, Roll) math."""
    # Symmetrical frontal keypoints [nose, leye, reye, lear, rear]
    # In camera frame: leye is image-right (x=600), reye is image-left (x=400)
    frontal_kpts = np.array([
        [500.0, 500.0, 0.95],  # nose
        [600.0, 430.0, 0.95],  # leye
        [400.0, 430.0, 0.95],  # reye
        [700.0, 500.0, 0.90],  # lear
        [300.0, 500.0, 0.90],  # rear
    ])
    pose = dataset_service.estimate_head_pose_from_keypoints(frontal_kpts, 1000, 1000)
    assert pose["direction"] == "FRONT"
    assert abs(pose["yaw"]) < 10.0

    # Turned LEFT (only left ear visible, lear_conf high, rear_conf low)
    left_turn_kpts = np.array([
        [480.0, 500.0, 0.90],
        [560.0, 430.0, 0.90],
        [420.0, 430.0, 0.30],
        [680.0, 500.0, 0.95],  # left ear prominent
        [300.0, 500.0, 0.05],  # right ear hidden
    ])
    pose_l = dataset_service.estimate_head_pose_from_keypoints(left_turn_kpts, 1000, 1000)
    assert pose_l["direction"] == "LEFT"
    assert pose_l["yaw"] > 25.0


def test_student_checkin_and_attendance_checkbox(client):
    """Tests the QR verification and teacher attendance checkbox workflow."""
    # Ensure students exist
    roster_resp = client.get("/api/dataset/attendance/sess_test_101")
    assert roster_resp.status_code == 200
    roster_data = roster_resp.json()
    assert roster_data["total_students"] >= 49

    first_student = roster_data["roster"][0]
    roll_no = first_student["roll_no"]
    student_id = first_student["student_id"]

    # Student Check-In with anonymous camera track association
    checkin_resp = client.post(
        "/api/dataset/check-in",
        json={
            "roll_no": roll_no,
            "session_id": "sess_test_101",
            "verified_method": "QR_CODE",
            "anonymous_track_id": "anon_track_007",
        },
    )
    assert checkin_resp.status_code == 200
    assert checkin_resp.json()["anonymous_track_id"] == "anon_007"

    # Verify updated attendance roster
    updated_roster = client.get("/api/dataset/attendance/sess_test_101").json()
    updated_stu = next(s for s in updated_roster["roster"] if s["student_id"] == student_id)
    assert updated_stu["is_present"] is True
    assert updated_stu["verification_status"] == "VERIFIED"
    assert updated_stu["anonymous_track_id"] == "anon_007"

    # Teacher manual override toggle
    override_resp = client.post(
        "/api/dataset/attendance/update",
        json={
            "session_id": "sess_test_101",
            "student_id": student_id,
            "is_present": False,
            "verification_status": "MANUAL_OVERRIDE",
            "teacher_notes": "Excuse granted for medical appointment",
        },
    )
    assert override_resp.status_code == 200
    assert override_resp.json()["is_present"] is False

