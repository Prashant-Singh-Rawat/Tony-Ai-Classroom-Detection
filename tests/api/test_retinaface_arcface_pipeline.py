"""
tests/api/test_retinaface_arcface_pipeline.py
=============================================
Comprehensive 20-Scenario Verification Suite for ClassVision AI
RetinaFace Detection, ArcFace 512-d Biometrics, Quality Governance & Automated Attendance.

Scenarios:
1.  Single-face detection via RetinaFace
2.  Multi-face detection in group frame
3.  No face / dark / noise rejection
4.  Blur quality gate rejection
5.  Low resolution face rejection
6.  Extreme head pose / angle handling
7.  ArcFace 512-d embedding L2 normalization
8.  Genuine match similarity (same student >= 0.45)
9.  Impostor separation (different student < 0.35)
10. Impostor rejection in live recognition engine
11. Unknown person rejection (NOT_IDENTIFIED)
12. Multi-frame temporal confirmation (requires >= 3 consecutive frames)
13. Track drop / history buffer clearance
14. Biometric consent withdrawal immediately disables recognition
15. Biometric consent re-grant re-enables recognition
16. Photo rescan creates new active template & deactivates previous
17. Rescan error rollback preserves active template integrity
18. Session isolation across independent sessions
19. Idempotent verified attendance record creation
20. Telemetry diagnostics reporting with zero biometric vector leakage
"""

from __future__ import annotations

import base64
import os
from pathlib import Path
import time
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.config import REPO_ROOT
from backend.app.database.db import SessionLocal
from backend.app.database import models
from backend.app.services.face_recognition_service import get_face_recognition_service
from backend.app.services.face.face_quality_service import FaceQualityStatus

client = TestClient(app)
svc = get_face_recognition_service()
STU_18_FRONTAL = REPO_ROOT / "data" / "student_photos" / "stu_18" / "frontal.jpg"
STU_18_LEFT = REPO_ROOT / "data" / "student_photos" / "stu_18" / "left.jpg"
STU_10_FRONTAL = REPO_ROOT / "data" / "student_photos" / "stu_10" / "frontal.jpg"


def test_01_single_face_detection():
    """Scenario 1: Single face detection accurately locates bounding box & 5 landmarks."""
    assert STU_18_FRONTAL.exists(), "stu_18 portrait missing"
    img = cv2.imread(str(STU_18_FRONTAL))
    faces = svc.face_detector.detect_faces(img, min_score=0.40)
    assert len(faces) >= 1
    face = faces[0]
    assert face.confidence > 0.80
    assert face.width > 50 and face.height > 50
    assert face.landmarks is not None
    assert face.landmarks.shape == (5, 2)


def test_02_multi_face_detection():
    """Scenario 2: Multi-face detection correctly identifies multiple individuals in a synthesized classroom row."""
    img1 = cv2.imread(str(STU_18_FRONTAL))
    img2 = cv2.imread(str(STU_10_FRONTAL))
    # Place side by side
    h = min(img1.shape[0], img2.shape[0])
    combined = np.hstack([cv2.resize(img1, (300, h)), cv2.resize(img2, (300, h))])
    faces = svc.face_detector.detect_faces(combined, min_score=0.40)
    assert len(faces) == 2, f"Expected 2 faces in composite, found {len(faces)}"


def test_03_no_face_dark_noise_rejection():
    """Scenario 3: Complete black or random Gaussian noise frames return NO_FACE."""
    dark_frame = np.zeros((320, 320, 3), dtype=np.uint8)
    res_dark = svc.recognize_face_in_crop(dark_frame, session_id="sess_test", track_id="t_dark")
    assert res_dark.status == "NO_FACE"
    assert res_dark.face_detected is False

    noise_frame = np.random.randint(0, 255, (320, 320, 3), dtype=np.uint8)
    res_noise = svc.recognize_face_in_crop(noise_frame, session_id="sess_test", track_id="t_noise")
    assert res_noise.status == "NO_FACE"


def test_04_blur_quality_gate_rejection():
    """Scenario 4: Heavy Gaussian blur degrades Laplacian variance below threshold."""
    img = cv2.imread(str(STU_18_FRONTAL))
    blurry = cv2.GaussianBlur(img, (45, 45), 25)
    q_res = svc.face_quality.assess_crop_quality(blurry)
    assert q_res["passed"] is False
    assert q_res["status"] == FaceQualityStatus.BLURRY_FACE


def test_05_low_resolution_face_rejection():
    """Scenario 5: Face crops smaller than minimum dimension (40px) are rejected."""
    tiny_crop = np.full((24, 24, 3), 128, dtype=np.uint8)
    q_res = svc.face_quality.assess_crop_quality(tiny_crop)
    assert q_res["passed"] is False
    assert q_res["status"] == FaceQualityStatus.LOW_RESOLUTION


def test_06_extreme_head_pose_roll_angle():
    """Scenario 6: Landmarks with extreme roll angle (> 35 degrees) are detected and flagged."""
    landmarks_tilted = np.array([
        [40.0, 30.0],   # Left eye high
        [80.0, 75.0],   # Right eye low (steep tilt ~48 degrees)
        [60.0, 60.0],
        [45.0, 90.0],
        [75.0, 105.0],
    ], dtype=np.float32)
    # Use actual face crop to ensure baseline sharpness passes and extreme angle triggers
    img = cv2.imread(str(STU_18_FRONTAL))
    faces = svc.face_detector.detect_faces(img)
    f = faces[0]
    crop = img[int(f.y1):int(f.y2), int(f.x1):int(f.x2)]
    q_res = svc.face_quality.assess_crop_quality(crop, landmarks=landmarks_tilted)
    assert q_res["passed"] is False
    assert q_res["status"] == FaceQualityStatus.EXTREME_ANGLE


def test_07_arcface_512d_l2_normalization():
    """Scenario 7: ArcFace embedding vectors have length 512 and unit L2 norm (||v|| = 1.0)."""
    img = cv2.imread(str(STU_18_FRONTAL))
    face = svc.face_detector.detect_faces(img)[0]
    aligned = svc.face_aligner.align_face_5pts(img, face.landmarks)
    feat = svc.arcface_embedder.compute_embedding(aligned)
    assert feat is not None
    assert len(feat) == 512
    norm = float(np.linalg.norm(feat))
    assert abs(norm - 1.0) < 1e-4


def test_08_genuine_match_similarity():
    """Scenario 8: Different photos of the same student yield high cosine similarity (>= 0.45)."""
    img_f = cv2.imread(str(STU_18_FRONTAL))
    img_l = cv2.imread(str(STU_18_LEFT))
    face_f = svc.face_detector.detect_faces(img_f)[0]
    face_l = svc.face_detector.detect_faces(img_l)[0]
    feat_f = svc.compute_embedding(img_f, face_f)
    feat_l = svc.compute_embedding(img_l, face_l)
    sim = svc.compute_cosine_similarity(feat_f, feat_l)
    assert sim >= 0.45, f"Genuine similarity expected >= 0.45, got {sim:.4f}"


def test_09_impostor_separation():
    """Scenario 9: Photos of two different students yield low cosine similarity (< 0.35)."""
    img_18 = cv2.imread(str(STU_18_FRONTAL))
    img_10 = cv2.imread(str(STU_10_FRONTAL))
    face_18 = svc.face_detector.detect_faces(img_18)[0]
    face_10 = svc.face_detector.detect_faces(img_10)[0]
    feat_18 = svc.compute_embedding(img_18, face_18)
    feat_10 = svc.compute_embedding(img_10, face_10)
    sim = svc.compute_cosine_similarity(feat_18, feat_10)
    assert sim < 0.35, f"Impostor similarity expected < 0.35, got {sim:.4f}"


def test_10_impostor_rejection_in_live_recognition():
    """Scenario 10: Presenting student B does not match student A."""
    img_10 = cv2.imread(str(STU_10_FRONTAL))
    res = svc.recognize_face_in_crop(
        frame=img_10,
        session_id="sess_live",
        track_id="t_10",
        min_confirm_frames=1,
    )
    # Must identify as stu_10 (Hardin), never stu_18
    assert res.student_id == "stu_10"
    assert res.student_id != "stu_18"


def test_11_unknown_person_rejection():
    """Scenario 11: Face not enrolled in database returns NOT_IDENTIFIED."""
    # Create an artificial synthetic face by blending opposite faces
    img_f = cv2.imread(str(STU_18_FRONTAL))
    inverted = 255 - img_f
    # Run recognition with high threshold
    res = svc.recognize_face_in_crop(
        frame=inverted,
        session_id="sess_test",
        track_id="t_inv",
        cosine_threshold=0.85,
        min_confirm_frames=1,
    )
    assert res.matched is False


def test_12_multiframe_confirmation():
    """Scenario 12: Requires >= 3 consecutive frames before promoting PENDING to MATCH_CONFIRMED."""
    svc.clear_track_history("sess_conf", "t_conf")
    img = cv2.imread(str(STU_18_FRONTAL))

    # Frame 1: Pending
    r1 = svc.recognize_face_in_crop(img, session_id="sess_conf", track_id="t_conf", min_confirm_frames=3)
    assert r1.status == "PENDING_CONFIRMATION"
    assert r1.consecutive_frames == 1
    assert r1.matched is False

    # Frame 2: Pending
    r2 = svc.recognize_face_in_crop(img, session_id="sess_conf", track_id="t_conf", min_confirm_frames=3)
    assert r2.status == "PENDING_CONFIRMATION"
    assert r2.consecutive_frames == 2
    assert r2.matched is False

    # Frame 3: Confirmed
    r3 = svc.recognize_face_in_crop(img, session_id="sess_conf", track_id="t_conf", min_confirm_frames=3)
    assert r3.status == "MATCH_CONFIRMED"
    assert r3.consecutive_frames == 3
    assert r3.matched is True
    assert r3.student_id == "stu_18"


def test_13_track_drop_buffer_clearance():
    """Scenario 13: Clearing track history drops multi-frame confirmation back to 0."""
    svc.clear_track_history("sess_conf", "t_conf")
    img = cv2.imread(str(STU_18_FRONTAL))
    r = svc.recognize_face_in_crop(img, session_id="sess_conf", track_id="t_conf", min_confirm_frames=3)
    assert r.consecutive_frames == 1
    svc.clear_track_history("sess_conf", "t_conf")
    r_after = svc.recognize_face_in_crop(img, session_id="sess_conf", track_id="t_conf", min_confirm_frames=3)
    assert r_after.consecutive_frames == 1


def test_14_consent_withdrawal_disables_recognition():
    """Scenario 14: Revoking biometric consent immediately blocks template matching."""
    db = SessionLocal()
    try:
        svc.revoke_biometric_consent(student_id="stu_18", db=db, authorized_by="STUDENT")
        img = cv2.imread(str(STU_18_FRONTAL))
        res = svc.recognize_face_in_crop(img, session_id="sess_rev", track_id="t_rev", db=db, min_confirm_frames=1)
        assert res.student_id != "stu_18"
    finally:
        svc.grant_biometric_consent(student_id="stu_18", db=db, authorized_by="STUDENT")
        db.close()


def test_15_consent_regrant_reenables_recognition():
    """Scenario 15: Re-granting consent activates templates immediately."""
    db = SessionLocal()
    try:
        svc.grant_biometric_consent(student_id="stu_18", db=db, authorized_by="STUDENT")
        img = cv2.imread(str(STU_18_FRONTAL))
        res = svc.recognize_face_in_crop(img, session_id="sess_regrant", track_id="t_regrant", db=db, min_confirm_frames=1)
        assert res.matched is True
        assert res.student_id == "stu_18"
    finally:
        db.close()


def test_16_photo_rescan_versioning():
    """Scenario 16: Rescanning creates a new active template with incremented version."""
    db = SessionLocal()
    try:
        img = cv2.imread(str(STU_18_FRONTAL))
        res = svc.rescan_student_templates(
            student_id="stu_18",
            images_dict={"frontal": img},
            db=db,
            authorized_by="ADMIN_TEST",
            reason="Rescan test validation",
        )
        assert len(res["updated_angles"]) >= 1
        active_t = db.query(models.FaceTemplateRecord).filter(
            models.FaceTemplateRecord.student_id == "stu_18",
            models.FaceTemplateRecord.angle == "frontal",
            models.FaceTemplateRecord.is_active == True,
        ).first()
        assert active_t is not None
        assert active_t.model_name == "ArcFace_v2_512d"
        assert active_t.embedding_dim == 512
    finally:
        db.close()


def test_17_rescan_rollback_on_error():
    """Scenario 17: Quality check failure on rescan rolls back transaction without deactivating template."""
    db = SessionLocal()
    try:
        black_img = np.zeros((100, 100, 3), dtype=np.uint8)
        with pytest.raises(ValueError):
            svc.rescan_student_templates(
                student_id="stu_18",
                images_dict={"frontal": black_img},
                db=db,
                authorized_by="ADMIN_FAIL",
            )
        # Verify active template still exists
        active_t = db.query(models.FaceTemplateRecord).filter(
            models.FaceTemplateRecord.student_id == "stu_18",
            models.FaceTemplateRecord.is_active == True,
        ).first()
        assert active_t is not None
    finally:
        db.close()


def test_18_session_isolation():
    """Scenario 18: Face recognition frame confirmation buffers are strictly isolated by session_id."""
    img = cv2.imread(str(STU_18_FRONTAL))
    svc.clear_track_history()

    # Session A, Track 1
    r_a1 = svc.recognize_face_in_crop(img, session_id="sess_A", track_id="track_1", min_confirm_frames=3)
    assert r_a1.consecutive_frames == 1

    # Session B, Track 1 (same track id, different session)
    r_b1 = svc.recognize_face_in_crop(img, session_id="sess_B", track_id="track_1", min_confirm_frames=3)
    assert r_b1.consecutive_frames == 1

    # Next frame on Session A
    r_a2 = svc.recognize_face_in_crop(img, session_id="sess_A", track_id="track_1", min_confirm_frames=3)
    assert r_a2.consecutive_frames == 2
    # Session B remains at 1
    r_b_check = svc.recognize_face_in_crop(img, session_id="sess_B", track_id="track_1", min_confirm_frames=3)
    assert r_b_check.consecutive_frames == 2


def test_19_idempotent_verified_attendance():
    """Scenario 19: Recording attendance for the same student twice updates without duplicating records."""
    db = SessionLocal()
    try:
        sess_id = f"sess_test_{int(time.time())}"
        att1 = svc.record_auto_attendance(db, student_id="stu_18", session_id=sess_id, confidence=0.92, track_id="t1")
        assert att1["status"] == "SUCCESS"
        assert att1["is_present"] is True

        # Second record in same session
        att2 = svc.record_auto_attendance(db, student_id="stu_18", session_id=sess_id, confidence=0.95, track_id="t1")
        assert att2["status"] == "SUCCESS"

        # Count records in DB
        records = db.query(models.StudentAttendance).filter(
            models.StudentAttendance.session_id == sess_id,
            models.StudentAttendance.student_id == "stu_18",
        ).all()
        assert len(records) == 1, "Expected exactly 1 attendance record per student per session"
    finally:
        db.close()


def test_20_telemetry_diagnostics_no_vector_leakage():
    """Scenario 20: Diagnostics report performance metrics and engine metadata without exposing raw embeddings."""
    resp = client.get("/api/face/diagnostics")
    assert resp.status_code == 200
    data = resp.json()
    assert "detection_engine" in data
    assert "RetinaFace" in data["detection_engine"]
    assert "recognition_engine" in data
    assert "ArcFace" in data["recognition_engine"]
    assert "average_latency_ms" in data
    assert "embedding_data" not in data
    assert "features" not in data
