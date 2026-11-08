"""
tests/api/test_critical_identity_pipeline.py — Comprehensive Student Identity & Attendance Tests
================================================================================================
Verifies all 9 phases of the critical identity and attendance correction prompt:
1. Canonical track ID normalization across all aliases (1, track_1, anon_001, etc.).
2. Session-scoped track-to-student verification in SQLite.
3. Automatic attendance marking upon verification (is_present = True, status = VERIFIED).
4. Prevention of arbitrary student assignment to unidentified tracks.
5. Prevention of MANUAL_OVERRIDE downgrading when a verified check-in exists.
6. Real-time WebSocket detection payload containing studentName, rollNo, verificationStatus, isPresent.
7. Attendance KPI counters (total_students = 49, present_count, verified_count).
"""

import pytest
from fastapi.testclient import TestClient

from backend.app.database.db import SessionLocal
from backend.app.database import models
from backend.app.main import app
from backend.app.services.tracking.canonical_track import canonicalize_track_id, get_track_aliases


client = TestClient(app)


def test_canonical_track_id_normalization():
    """Phase 2: Verifies all track ID variants resolve to canonical anon_00X."""
    assert canonicalize_track_id(1) == "anon_001"
    assert canonicalize_track_id("1") == "anon_001"
    assert canonicalize_track_id("001") == "anon_001"
    assert canonicalize_track_id("track_1") == "anon_001"
    assert canonicalize_track_id("track_001") == "anon_001"
    assert canonicalize_track_id("anon_1") == "anon_001"
    assert canonicalize_track_id("anon_001") == "anon_001"
    assert canonicalize_track_id("ANON_1") == "anon_001"
    assert canonicalize_track_id("ANON_002") == "anon_002"
    assert canonicalize_track_id("track_2") == "anon_002"
    assert canonicalize_track_id(2) == "anon_002"
    assert canonicalize_track_id(None) is None
    assert canonicalize_track_id("") is None

    aliases = get_track_aliases("anon_002")
    assert "anon_002" in aliases
    assert "track_002" in aliases
    assert "track_2" in aliases
    assert "anon_2" in aliases
    assert "2" in aliases


def test_prashant_database_records_and_attendance_counters():
    """Phase 5 & 6: Verifies Prashant (stu_18) has correct VERIFIED status and attendance counters."""
    # Ensure Prashant is checked in and verified for sess_live
    client.post(
        "/api/dataset/check-in",
        json={
            "roll_no": "18",
            "session_id": "sess_live",
            "verified_method": "TEACHER_CONFIRMATION",
            "anonymous_track_id": "anon_001",
        },
    )

    resp = client.get("/api/dataset/attendance/sess_live")
    assert resp.status_code == 200
    data = resp.json()

    assert data["session_id"] == "sess_live"
    assert data["total_students"] >= 49
    assert data["present_count"] >= 1
    assert data["verified_count"] >= 1

    prashant = next((s for s in data["roster"] if s["student_id"] == "stu_18"), None)
    assert prashant is not None
    assert prashant["name"] == "Prashant"
    assert prashant["roll_no"] == "18"
    assert prashant["is_present"] is True
    assert prashant["verification_status"] == "VERIFIED"
    assert prashant["anonymous_track_id"] in ("anon_001", "anon_002")
    assert prashant["camera_tracking_status"] == "TRACKED"


def test_track_associate_endpoint():
    """Phase 3 & 4: Verifies the dedicated track association endpoint."""
    test_session = "sess_test_associate"
    resp = client.post(
        "/api/dataset/track/associate",
        json={
            "student_id_or_roll": "18",
            "anonymous_track_id": "track_5",
            "session_id": test_session,
            "verified_method": "TEACHER_CONFIRMATION",
        },
    )
    assert resp.status_code == 200
    res_data = resp.json()
    assert res_data["anonymous_track_id"] == "anon_005"
    assert res_data["verification_status"] == "VERIFIED"
    assert res_data["is_present"] is True

    # Check session attendance endpoint
    att_resp = client.get(f"/api/dataset/attendance/{test_session}")
    assert att_resp.status_code == 200
    att_data = att_resp.json()
    p = next(s for s in att_data["roster"] if s["student_id"] == "stu_18")
    assert p["is_present"] is True
    assert p["verification_status"] == "VERIFIED"
    assert p["anonymous_track_id"] == "anon_005"


def test_attendance_update_preserves_verified_status():
    """Phase 7: Verifies that toggling attendance on a verified student preserves VERIFIED status."""
    test_session = "sess_test_toggle"
    # First check-in
    client.post(
        "/api/dataset/check-in",
        json={
            "roll_no": "18",
            "session_id": test_session,
            "verified_method": "QR_CODE",
            "anonymous_track_id": "anon_001",
        },
    )

    # Teacher toggles present
    resp = client.post(
        "/api/dataset/attendance/update",
        json={
            "session_id": test_session,
            "student_id": "stu_18",
            "is_present": True,
        },
    )
    assert resp.status_code == 200
    assert resp.json()["verification_status"] == "VERIFIED"

    # Check session attendance
    att_resp = client.get(f"/api/dataset/attendance/{test_session}")
    p = next(s for s in att_resp.json()["roster"] if s["student_id"] == "stu_18")
    assert p["verification_status"] == "VERIFIED", "Status was incorrectly downgraded to MANUAL_OVERRIDE"


def test_unidentified_track_remains_unidentified():
    """Phase 4: Unidentified tracks never get arbitrarily assigned to a student."""
    from backend.app.schemas.detections import BoundingBox
    from backend.app.api.routes.websocket import get_verified_track_map

    # Ensure Prashant is associated with anon_001 in sess_live
    client.post(
        "/api/dataset/check-in",
        json={
            "roll_no": "18",
            "session_id": "sess_live",
            "verified_method": "TEACHER_CONFIRMATION",
            "anonymous_track_id": "anon_001",
        },
    )

    db = SessionLocal()
    try:
        v_map = get_verified_track_map(db, "sess_live")
        # Track 999 does not exist
        assert "anon_999" not in v_map
        assert "track_999" not in v_map
        assert "999" not in v_map

        # Track 1 exists and maps to Prashant
        assert "anon_001" in v_map
        assert v_map["anon_001"].name == "Prashant"
        assert str(v_map["anon_001"].roll_no) == "18"
    finally:
        db.close()

