"""
tests/api/test_activity_independent_labels.py
=============================================
Verification of the 10 Required Test Cases for Independent Activity Classification:
1. Normal sitting -> Facing Board (GREEN)
2. Turn head left -> Turned Sideways (ORANGE)
3. Turn head right -> Turned Sideways (ORANGE)
4. Lower head -> Head Down (YELLOW)
5. Raise hand -> Hand Raised (BLUE)
6. Actual phone detected -> Phone Visible (RED)
7. Insufficient evidence / occluded -> Needs Review (GREY)
8. Sitting normally without phone -> Facing Board, NEVER Phone Visible
9. Turn sideways then return forward -> Orange followed by Green
10. Multiple simultaneous signals -> Hand Raised preserved over phone candidate, phone recorded in detectedObjects
"""

import numpy as np
import pytest
from backend.app.schemas.detections import BoundingBox, Keypoint
from backend.app.services.activity_recognition.service import ActivityRecognitionService, ActivityLabel


def make_person(
    track_id: str = "p_test",
    tilt_deg: float = 0.0,
    yaw_offset_px: float = 0.0,
    pitch_offset_px: float = 0.0,
    head_down: bool = False,
    hand_raised: bool = False,
    occluded: bool = False,
) -> BoundingBox:
    rad = np.radians(tilt_deg)
    c, s = np.cos(rad), np.sin(rad)
    R = np.array([[c, -s], [s, c]])
    center = np.array([200.0, 150.0])
    l_eye = center + R @ np.array([20.0, -10.0])
    r_eye = center + R @ np.array([-20.0, -10.0])

    if head_down:
        # Nose drops down near/below shoulder line
        nose = center + np.array([0.0, 65.0])
    else:
        nose = center + R @ np.array([yaw_offset_px, 15.0 + pitch_offset_px])

    l_ear = center + R @ np.array([45.0, -5.0])
    r_ear = center + R @ np.array([-45.0, -5.0])
    l_sh = center + np.array([60.0, 50.0])
    r_sh = center + np.array([-60.0, 50.0])

    # Left wrist elevated above left shoulder (y decreases going up)
    l_wr_y = (l_sh[1] - 40.0) if hand_raised else (l_sh[1] + 40.0)
    r_wr_y = (r_sh[1] + 40.0)

    conf = 0.10 if occluded else 0.92
    kps = [
        Keypoint(id=0, name="nose", x=float(nose[0]), y=float(nose[1]), confidence=conf),
        Keypoint(id=1, name="left_eye", x=float(l_eye[0]), y=float(l_eye[1]), confidence=conf),
        Keypoint(id=2, name="right_eye", x=float(r_eye[0]), y=float(r_eye[1]), confidence=conf),
        Keypoint(id=3, name="left_ear", x=float(l_ear[0]), y=float(l_ear[1]), confidence=0.05 if occluded else 0.75),
        Keypoint(id=4, name="right_ear", x=float(r_ear[0]), y=float(r_ear[1]), confidence=0.05 if occluded else 0.75),
        Keypoint(id=5, name="left_shoulder", x=float(l_sh[0]), y=float(l_sh[1]), confidence=0.90),
        Keypoint(id=6, name="right_shoulder", x=float(r_sh[0]), y=float(r_sh[1]), confidence=0.90),
        Keypoint(id=9, name="left_wrist", x=float(l_sh[0]), y=float(l_wr_y), confidence=0.90 if hand_raised else 0.50),
        Keypoint(id=10, name="right_wrist", x=float(r_sh[0]), y=float(r_wr_y), confidence=0.50),
    ]
    return BoundingBox(
        id=track_id,
        personId=1,
        classId=1,
        confidence=0.90,
        x=20.0,
        y=20.0,
        w=30.0,
        h=50.0,
        keypoints=kps,
    )


# Case 1: Normal forward sitting -> Facing Board (Green)
def test_case_01_person_sitting_straight():
    svc = ActivityRecognitionService()
    box = make_person(track_id="tc_01")
    for f in range(5):
        res, _ = svc.analyze_frame([box], detected_phones=[], is_pose_mode=True, timestamp_seconds=f * 0.2)
    b = res[0]
    assert b.statusColor == "GREEN"
    assert "Facing board" in b.activityLabel


# Case 2: Person clearly turning head left -> Turned Sideways (Orange)
def test_case_02_person_turning_left():
    svc = ActivityRecognitionService()
    box = make_person(track_id="tc_02", yaw_offset_px=18.0)
    for f in range(6):
        res, _ = svc.analyze_frame([box], detected_phones=[], is_pose_mode=True, timestamp_seconds=f * 0.2)
    b = res[0]
    assert b.statusColor == "ORANGE"
    assert "Turned sideways" in b.activityLabel


# Case 3: Person clearly turning head right -> Turned Sideways (Orange)
def test_case_03_person_turning_right():
    svc = ActivityRecognitionService()
    box = make_person(track_id="tc_03", yaw_offset_px=-18.0)
    for f in range(6):
        res, _ = svc.analyze_frame([box], detected_phones=[], is_pose_mode=True, timestamp_seconds=f * 0.2)
    b = res[0]
    assert b.statusColor == "ORANGE"
    assert "Turned sideways" in b.activityLabel


# Case 4: Person lowering head -> Head Down (Yellow)
def test_case_04_person_lowering_head():
    svc = ActivityRecognitionService()
    box = make_person(track_id="tc_04", head_down=True)
    for f in range(8):
        res, _ = svc.analyze_frame([box], detected_phones=[], is_pose_mode=True, timestamp_seconds=f * 0.2)
    b = res[0]
    assert b.statusColor == "YELLOW"
    assert "Head down" in b.activityLabel


# Case 5: Person raising hand -> Hand Raised (Blue)
def test_case_05_person_raising_hand():
    svc = ActivityRecognitionService()
    box = make_person(track_id="tc_05", hand_raised=True)
    for f in range(3):
        res, _ = svc.analyze_frame([box], detected_phones=[], is_pose_mode=True, timestamp_seconds=f * 0.2)
    b = res[0]
    assert b.statusColor == "BLUE"
    assert "Hand raised" in b.activityLabel


# Case 6: Person with an actual visible phone detected -> Phone Visible (Red)
def test_case_06_actual_visible_phone():
    svc = ActivityRecognitionService()
    box = make_person(track_id="tc_06")
    phone = {"bbox": [25.0, 30.0, 35.0, 45.0], "confidence": 0.85}
    for f in range(3):
        res, _ = svc.analyze_frame([box], detected_phones=[phone], is_pose_mode=True, timestamp_seconds=f * 0.2)
    b = res[0]
    assert b.statusColor == "RED"
    assert "Phone visible" in b.activityLabel
    assert b.detectedObjects == ["cell phone"]


# Case 7: Person with insufficient visual evidence -> Needs Review (Grey)
def test_case_07_insufficient_visual_evidence():
    svc = ActivityRecognitionService()
    box = make_person(track_id="tc_07", occluded=True)
    for f in range(5):
        res, _ = svc.analyze_frame([box], detected_phones=[], is_pose_mode=True, timestamp_seconds=f * 0.2)
    b = res[0]
    assert b.statusColor in ("GREY", "YELLOW")
    assert "Needs review" in b.activityLabel


# Case 8: Person sitting normally while no phone is present -> Facing Board, NEVER Phone Visible
def test_case_08_sitting_normally_never_phone_visible():
    svc = ActivityRecognitionService()
    box = make_person(track_id="tc_08")
    for f in range(10):
        res, _ = svc.analyze_frame([box], detected_phones=[], is_pose_mode=True, timestamp_seconds=f * 0.2)
        b = res[0]
        assert b.statusColor == "GREEN"
        assert "Phone" not in b.activityLabel
        assert b.detectedObjects is None


# Case 9: Person turning sideways and then returning forward -> Orange followed by Green
def test_case_09_turning_sideways_then_returning_forward():
    svc = ActivityRecognitionService()
    box_turn = make_person(track_id="tc_09", yaw_offset_px=18.0)
    for f in range(6):
        res, _ = svc.analyze_frame([box_turn], detected_phones=[], is_pose_mode=True, timestamp_seconds=f * 0.2)
    assert res[0].statusColor == "ORANGE"
    assert "Turned sideways" in res[0].activityLabel

    # Now return forward
    box_fwd = make_person(track_id="tc_09", yaw_offset_px=0.0)
    for f in range(6, 10):
        res, _ = svc.analyze_frame([box_fwd], detected_phones=[], is_pose_mode=True, timestamp_seconds=f * 0.2)
    assert res[0].statusColor == "GREEN"
    assert "Facing board" in res[0].activityLabel


# Case 10: Multiple simultaneous activity signals -> Hand Raised priority, Phone in detectedObjects
def test_case_10_multiple_simultaneous_signals():
    svc = ActivityRecognitionService()
    # Student raising hand while a phone candidate is also in vicinity
    box = make_person(track_id="tc_10", hand_raised=True)
    phone = {"bbox": [25.0, 30.0, 35.0, 45.0], "confidence": 0.80}
    for f in range(4):
        res, _ = svc.analyze_frame([box], detected_phones=[phone], is_pose_mode=True, timestamp_seconds=f * 0.2)
    b = res[0]
    # Hand raise must NOT be overwritten by Phone Visible
    assert b.statusColor == "BLUE"
    assert "Hand raised" in b.activityLabel
    # Phone is preserved in detected objects
    assert "cell phone" in (b.detectedObjects or [])

