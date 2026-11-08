import base64
import sys
from pathlib import Path
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

import cv2
import numpy as np
from backend.app.database.db import SessionLocal
from backend.app.database import models
from backend.app.services.student_registration_service import check_photo_quality
from backend.app.services.face_recognition_service import face_recognition_service

def test_rescan_and_attendance():
    db = SessionLocal()
    try:
        # 1. Test check_photo_quality on stu_18
        photo_path = str(REPO_ROOT / 'data' / 'student_photos' / 'stu_18' / 'frontal.jpg')
        img = cv2.imread(photo_path)
        assert img is not None, "Failed to load test image"
        
        q = check_photo_quality(img)
        print("1. Photo Quality Check Result:")
        print(f"   Passed: {q['passed']}")
        print(f"   Label: {q['feedback_label']}")
        print(f"   Face Detected: {q['face_detected']}")
        print(f"   Face Box: {q['face_box']}")
        assert q['passed'] is True, f"Quality check failed: {q['message']}"
        
        # 2. Test rescan_student_templates
        print("\n2. Testing rescan_student_templates...")
        res = face_recognition_service.rescan_student_templates(
            student_id="stu_18",
            images_dict={"frontal": img},
            db=db,
            authorized_by="TEST_RUNNER",
            reason="Automated verification test",
        )
        print(f"   Rescan success: {res}")
        assert "frontal" in [u["angle"] for u in res["updated_angles"]]
        
        # 3. Test recognize_face_in_crop with 3 consecutive frames
        print("\n3. Testing Real-Time Face Recognition & Temporal Confirmation...")
        final_res = None
        for frame_idx in range(1, 4):
            rec = face_recognition_service.recognize_face_in_crop(
                frame=img,
                bbox_px=None,
                session_id="test_sess_auto",
                track_id="anon_001",
                db=db,
            )
            print(f"   Frame {frame_idx}: matched={rec.matched}, name={rec.student_name}, roll={rec.roll_no}, status={rec.status}, sim={rec.similarity:.4f}, consec={rec.consecutive_frames}")
            final_res = rec
            
        assert final_res.matched is True, "Expected MATCH_CONFIRMED on frame 3"
        assert final_res.student_id == "stu_18", f"Expected stu_18, got {final_res.student_id}"
        assert final_res.student_name == "Prashant", f"Expected Prashant, got {final_res.student_name}"
        assert final_res.roll_no == "18", f"Expected 18, got {final_res.roll_no}"
        assert final_res.similarity > 0.90, f"Expected similarity > 0.90, got {final_res.similarity}"
        print("\nALL VERIFICATIONS PASSED SUCCESSFULLY!")
    finally:
        db.close()

if __name__ == "__main__":
    test_rescan_and_attendance()

