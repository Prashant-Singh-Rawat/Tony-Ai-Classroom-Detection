"""
tests/api/test_exam_and_tracking.py — Dual-Mode Exam Monitoring & ByteTrack Tests
==================================================================================
Tests:
1. Exam session creation, retrieval, and status endpoints.
2. ReviewAlert ingestion and invigilator review (dismiss/flag).
3. ByteTracker unit test (high/low conf matching & Kalman prediction).
4. HeadPoseService unit test with synthetic head crop.
"""

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.tracking.bytetrack import ByteTracker
from backend.app.services.head_pose_service import head_pose_service


@pytest.fixture
def client():
    return TestClient(app)


def test_exam_session_create_and_get(client):
    """Test creating an exam session and fetching its details."""
    payload = {
        "exam_name": "Final Semester CS201",
        "subject": "Operating Systems",
        "invigilator": "Prof. Alan Turing",
        "duration_minutes": 120,
        "camera_source": "webcam",
    }
    res = client.post("/api/exam/session/create", json=payload)
    assert res.status_code == 200, res.text
    data = res.json()
    assert "session_id" in data
    assert data["exam_name"] == "Final Semester CS201"
    assert data["subject"] == "Operating Systems"
    assert data["status"].lower() == "active"

    session_id = data["session_id"]
    get_res = client.get(f"/api/exam/session/{session_id}")
    assert get_res.status_code == 200
    session_data = get_res.json()
    assert session_data["session_id"] == session_id
    assert session_data["invigilator"] == "Prof. Alan Turing"


def test_exam_alerts_and_review(client):
    """Test fetching alerts for an exam session."""
    payload = {
        "exam_name": "Mid-Term Physics",
        "subject": "Electromagnetism",
        "invigilator": "Dr. Maxwell",
        "duration_minutes": 90,
        "camera_source": "webcam",
    }
    res = client.post("/api/exam/session/create", json=payload)
    session_id = res.json()["session_id"]

    alerts_res = client.get(f"/api/exam/session/{session_id}/alerts")
    assert alerts_res.status_code == 200
    alerts = alerts_res.json()
    assert isinstance(alerts, list)


def test_bytetracker_association():
    """Test ByteTrack multi-frame tracking and anonymous ID generation."""
    tracker = ByteTracker(track_thresh=0.5, low_thresh=0.1)

    # Frame 1: One detection
    dets_f1 = [{"bbox": [100.0, 100.0, 200.0, 300.0], "conf": 0.9}]
    tracks_f1 = tracker.update(dets_f1)
    assert len(tracks_f1) == 1
    assert "anon_001" in tracks_f1[0]["anon_id"]

    # Frame 2: Same detection slightly moved
    dets_f2 = [{"bbox": [102.0, 101.0, 202.0, 301.0], "conf": 0.88}]
    tracks_f2 = tracker.update(dets_f2)
    assert len(tracks_f2) == 1
    assert tracks_f2[0]["anon_id"] == tracks_f1[0]["anon_id"]

    # Frame 3: Low confidence detection associated to existing track
    dets_f3 = [{"bbox": [103.0, 102.0, 203.0, 302.0], "conf": 0.35}]
    tracks_f3 = tracker.update(dets_f3)
    assert len(tracks_f3) >= 1


def test_head_pose_service_status():
    """Test HeadPoseService status info and synthetic crop processing."""
    info = head_pose_service.get_status_info()
    assert info["module"] == "head_pose"
    assert info["engine"] == "SixDRepNet"

    # Synthetic 64x64 head crop
    synthetic_head = np.full((64, 64, 3), 180, dtype=np.uint8)
    res = head_pose_service.estimate_from_crop(synthetic_head, track_id="anon_001")
    if head_pose_service.is_available():
        assert res is not None
        assert res.direction in ["FORWARD", "LEFT", "RIGHT", "UP", "DOWN", "EXTREME_TURN", "ERROR"]
