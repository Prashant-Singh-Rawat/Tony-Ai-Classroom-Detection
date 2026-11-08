import sys
from pathlib import Path
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

import cv2
from backend.app.database.db import SessionLocal
from backend.app.services.face_recognition_service import face_recognition_service

db = SessionLocal()
photo_path = str(REPO_ROOT / 'data' / 'student_photos' / 'stu_18' / 'frontal.jpg')
img = cv2.imread(photo_path)
print(f"Loaded image: {img.shape}")

# Simulate 3 consecutive frames to test multi-frame temporal confirmation
for frame_idx in range(1, 4):
    res = face_recognition_service.recognize_face_in_crop(
        frame=img,
        bbox_px=None, # full frame search
        session_id="test_sess",
        track_id="anon_001",
        db=db,
    )
    print(f"Frame {frame_idx}: matched={res.matched}, student_id={res.student_id}, name={res.student_name}, roll={res.roll_no}, status={res.status}, sim={res.similarity:.4f}, consec={res.consecutive_frames}")

photo_path_10 = str(REPO_ROOT / 'data' / 'student_photos' / 'stu_10' / 'frontal.jpg')
img_10 = cv2.imread(photo_path_10)
if img_10 is not None:
    print(f"\nTesting stu_10 image: {img_10.shape}")
    for frame_idx in range(1, 4):
        res10 = face_recognition_service.recognize_face_in_crop(
            frame=img_10,
            bbox_px=None,
            session_id="test_sess",
            track_id="anon_002",
            db=db,
        )
        print(f"Frame {frame_idx}: matched={res10.matched}, student_id={res10.student_id}, name={res10.student_name}, roll={res10.roll_no}, status={res10.status}, sim={res10.similarity:.4f}")

