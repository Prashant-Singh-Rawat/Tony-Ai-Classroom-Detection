import pytest
import numpy as np
from backend.app.schemas.detections import (
    PersonDetection,
    PersonPoseDetection,
    Keypoint,
    DetectedObjectBox,
    ObservablePosture,
)
from backend.app.services.computer_vision.service import ComputerVisionService
from backend.app.services.tracking.temporal_tracker import (
    TemporalTracker,
    TrackedPerson,
    suppress_duplicate_detections,
)
from backend.app.api.routes.websocket import (
    get_verified_track_map,
    invalidate_verified_track_cache,
)
from backend.app.database.db import SessionLocal


def test_suppress_duplicate_detections_nms():
    # Two heavily overlapping detections (IoU > 0.60)
    det1 = PersonPoseDetection(
        id="det_1",
        bbox=PersonDetection(id="b1", x=100, y=100, width=100, height=200, x1=100, y1=100, x2=200, y2=300, confidence=0.88),
        posture=ObservablePosture.ARMS_NOT_RAISED,
        confidence=0.88,
    )
    det2 = PersonPoseDetection(
        id="det_2",
        bbox=PersonDetection(id="b2", x=105, y=102, width=98, height=198, x1=105, y1=102, x2=203, y2=300, confidence=0.65),
        posture=ObservablePosture.ARMS_NOT_RAISED,
        confidence=0.65,
    )
    # A separate detection far away
    det3 = PersonPoseDetection(
        id="det_3",
        bbox=PersonDetection(id="b3", x=400, y=100, width=100, height=200, x1=400, y1=100, x2=500, y2=300, confidence=0.92),
        posture=ObservablePosture.ARMS_NOT_RAISED,
        confidence=0.92,
    )

    filtered = suppress_duplicate_detections([det1, det2, det3], iou_thresh=0.60)
    assert len(filtered) == 2
    # Should keep det3 and the higher confidence det1
    ids = [d.id for d in filtered]
    assert "det_3" in ids
    assert "det_1" in ids
    assert "det_2" not in ids


def test_classroom_object_detection_schema():
    cv = ComputerVisionService()
    # Create a 640x480 test image
    test_img = np.zeros((480, 640, 3), dtype=np.uint8)
    # Draw simple shapes to ensure valid processing
    test_img[100:300, 200:400] = [200, 200, 200]

    detected = cv.detect_classroom_objects(test_img, confidence_threshold=0.10)
    assert isinstance(detected, list)
    for obj in detected:
        assert isinstance(obj, DetectedObjectBox)
        assert obj.className in ("cell phone", "laptop", "book", "object")
        assert obj.statusColor in ("RED", "ORANGE", "BLUE")
        assert 0.0 <= obj.confidence <= 1.0
        assert 0.0 <= obj.x <= 100.0
        assert 0.0 <= obj.y <= 100.0


def test_phone_temporal_confirmation_lifecycle():
    tracker = TemporalTracker()
    tracker.reset_session("sess_test_lifecycle")

    # Person at x=100, y=100, w=200, h=400
    person_det = PersonPoseDetection(
        id="p1",
        bbox=PersonDetection(id="p1_box", x=100, y=100, width=200, height=400, x1=100, y1=100, x2=300, y2=500, confidence=0.90),
        posture=ObservablePosture.ARMS_NOT_RAISED,
        confidence=0.90,
    )
    # Update tracker frame 1
    tracker.update([person_det], timestamp_seconds=0.033)
    assert "anon_001" in tracker.tracks

    # Object: Cell Phone inside person bbox
    phone_obj_frame1 = DetectedObjectBox(
        id="obj_phone_01",
        className="cell phone",
        label="POSSIBLE PHONE — REVIEW REQUIRED",
        confidence=0.75,
        x=20.0,
        y=25.0,
        w=10.0,
        h=15.0,
        x_px=150.0,
        y_px=200.0,
        w_px=60.0,
        h_px=100.0,
        statusColor="ORANGE",
        timestamp="2026-11-06T12:00:00Z",
    )

    # Frame 1: 1st observation -> Needs confirmation (ORANGE / POSSIBLE PHONE)
    tracker.associate_objects_with_tracks([phone_obj_frame1])
    p1 = tracker.tracks["anon_001"]
    assert p1.phone_consecutive_frames == 1
    assert p1.has_phone is True
    assert p1.activity_label == "POSSIBLE_PHONE_REVIEW"
    assert p1.status_color == "ORANGE"

    # Frame 2: 2nd observation -> Confirmed phone (RED / PHONE DETECTED)
    phone_obj_frame2 = DetectedObjectBox(
        id="obj_phone_02",
        className="cell phone",
        label="POSSIBLE PHONE — REVIEW REQUIRED",
        confidence=0.78,
        x=20.0,
        y=25.0,
        w=10.0,
        h=15.0,
        x_px=152.0,
        y_px=202.0,
        w_px=60.0,
        h_px=100.0,
        statusColor="ORANGE",
        timestamp="2026-11-06T12:00:01Z",
    )
    tracker.update([person_det], timestamp_seconds=0.066)
    tracker.associate_objects_with_tracks([phone_obj_frame2])
    assert p1.phone_consecutive_frames == 2
    assert p1.has_phone is True
    assert p1.activity_label == "PHONE_VISIBLE"
    assert p1.status_color == "RED"
    assert phone_obj_frame2.label == "PHONE DETECTED"
    assert phone_obj_frame2.statusColor == "RED"

    # Frame 3: Phone removed -> consecutive frames decay
    tracker.update([person_det], timestamp_seconds=0.099)
    tracker.associate_objects_with_tracks([])
    assert p1.phone_consecutive_frames == 1
    assert p1.has_phone is False

    # Frame 4: Phone still absent -> decays to 0, resets status to GREEN
    tracker.update([person_det], timestamp_seconds=0.132)
    tracker.associate_objects_with_tracks([])
    assert p1.phone_consecutive_frames == 0
    assert p1.has_phone is False
    assert p1.activity_label == "NO_FLAG_OBSERVED"
    assert p1.status_color == "GREEN"


def test_verified_track_resolver_for_prashant():
    from fastapi.testclient import TestClient
    from backend.app.main import app
    client = TestClient(app)
    client.post(
        "/api/dataset/check-in",
        json={
            "roll_no": "18",
            "session_id": "sess_live",
            "verified_method": "TEACHER_CONFIRMATION",
            "anonymous_track_id": "anon_001",
        },
    )
    invalidate_verified_track_cache("sess_live")
    db = SessionLocal()
    try:
        track_map = get_verified_track_map(db, "sess_live")
        # anon_001 should resolve to Prashant, Roll 18
        assert "anon_001" in track_map or "1" in track_map or "track_1" in track_map
        stu = track_map.get("anon_001")
        assert stu is not None
        assert stu.name == "Prashant"
        assert str(stu.roll_no) == "18"
        assert stu.id == "stu_18"

        # Unverified track (e.g. anon_099)
        assert "anon_099" not in track_map
    finally:
        db.close()
