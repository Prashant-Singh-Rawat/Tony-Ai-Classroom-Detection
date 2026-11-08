import os
import sys
import time
import json
import base64
import cv2
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, REPO_ROOT)

import torch
print("PyTorch Version:", torch.__version__)
print("CUDA Available:", torch.cuda.is_available())
device = "cuda:0" if torch.cuda.is_available() else "cpu"
print("Inference Device:", device)
if torch.cuda.is_available():
    print("GPU:", torch.cuda.get_device_name(0))

from backend.app.services.computer_vision.service import cv_service
from backend.app.services.face_recognition_service import face_recognition_service
from backend.app.services.head_pose_service import head_pose_service
from backend.app.services.tracking.temporal_tracker import temporal_tracker
from backend.app.services.activity_recognition.service import activity_service
from backend.app.database.db import SessionLocal

# Load sample image
img_path = "data/classroom_heads_dataset/images/ClassVision_Sample_Classroom_Test_Compatible_frame_00000.jpg"
if not os.path.exists(img_path):
    img_path = "data/student_photos/stu_18/frontal.jpg"

img = cv2.imread(img_path)
if img is None:
    img = np.zeros((480, 640, 3), dtype=np.uint8)

_, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
raw_bytes = buf.tobytes()
b64_str = base64.b64encode(raw_bytes).decode("utf-8")

timings = {}
iterations = 10

print(f"\nProfiling pipeline across {iterations} iterations...")

# 4. Image decoding
t0 = time.perf_counter()
for _ in range(iterations):
    dec_bytes = base64.b64decode(b64_str)
    decoded_img = cv2.imdecode(np.frombuffer(dec_bytes, np.uint8), cv2.IMREAD_COLOR)
timings["4_image_decoding_ms"] = (time.perf_counter() - t0) / iterations * 1000

# 5. Image preprocessing (letterbox/resize)
t0 = time.perf_counter()
for _ in range(iterations):
    resized = cv2.resize(decoded_img, (640, 640))
timings["5_image_preprocessing_ms"] = (time.perf_counter() - t0) / iterations * 1000

# 6. YOLO person detection
t0 = time.perf_counter()
for _ in range(iterations):
    det_summary = cv_service.detect_persons_yolov8n(raw_bytes, confidence_threshold=0.30)
timings["6_yolo_person_detection_ms"] = (time.perf_counter() - t0) / iterations * 1000

# 7. YOLO pose estimation
t0 = time.perf_counter()
for _ in range(iterations):
    pose_res = cv_service.estimate_pose(raw_bytes, confidence_threshold=0.30)
timings["7_yolo_pose_estimation_ms"] = (time.perf_counter() - t0) / iterations * 1000

# 8. Temporal Tracking
t0 = time.perf_counter()
db = SessionLocal()
for _ in range(iterations):
    active_tracks, newly_completed = temporal_tracker.update(pose_res.persons, session_id="sess_prof", db_session=db)
timings["8_tracking_ms"] = (time.perf_counter() - t0) / iterations * 1000

# 9. RetinaFace detection
t0 = time.perf_counter()
for _ in range(iterations):
    detected_faces = face_recognition_service.face_detector.detect_faces(decoded_img, min_score=0.35)
timings["9_retinaface_detection_ms"] = (time.perf_counter() - t0) / iterations * 1000

# 10. ArcFace recognition (if face found)
t0 = time.perf_counter()
for _ in range(iterations):
    rec_res = face_recognition_service.recognize_face_in_crop(
        frame=decoded_img,
        session_id="sess_prof",
        track_id="anon_001",
        db=db,
        min_confirm_frames=1
    )
timings["10_arcface_recognition_ms"] = (time.perf_counter() - t0) / iterations * 1000

# 11. Head-pose estimation
t0 = time.perf_counter()
for _ in range(iterations):
    if pose_res.persons and pose_res.persons[0].keypoints:
        hp_res = head_pose_service.estimate_from_pose_keypoints(
            keypoints=pose_res.persons[0].keypoints,
            image_shape=(480, 640),
            track_id="anon_001"
        )
timings["11_head_pose_estimation_ms"] = (time.perf_counter() - t0) / iterations * 1000

# 12. Phone object detection
t0 = time.perf_counter()
for _ in range(iterations):
    phones = cv_service.detect_classroom_objects(
        raw_bytes,
        confidence_threshold=0.20,
        person_boxes=[p.bbox for p in pose_res.persons]
    )
timings["12_phone_detection_ms"] = (time.perf_counter() - t0) / iterations * 1000

# 13. Activity event generation
t0 = time.perf_counter()
phone_dicts = [{"bbox": [p.x, p.y, p.x + p.w, p.y + p.h], "box": [p.x, p.y, p.w, p.h], "confidence": p.confidence} for p in phones]
for _ in range(iterations):
    activity_service.analyze_frame(
        person_boxes=[],
        detected_phones=phone_dicts,
        timestamp_seconds=time.time(),
        session_id="sess_prof",
        is_pose_mode=True,
        db_session=db
    )
timings["13_activity_event_generation_ms"] = (time.perf_counter() - t0) / iterations * 1000
db.close()

# 14. Serialization
from backend.app.schemas.detections import WebSocketDetectionMessage
t0 = time.perf_counter()
for _ in range(iterations):
    msg = WebSocketDetectionMessage(
        type="detections",
        sessionId="sess_prof",
        timestamp="2026-11-08T12:00:00Z",
        detections=[],
        status="REAL_PROCESSING",
        totalPersons=1,
    )
    _ = msg.model_dump_json(by_alias=True)
timings["14_websocket_serialization_ms"] = (time.perf_counter() - t0) / iterations * 1000

total_backend_ms = sum(timings.values())
print("\n================== PIPELINE LATENCY BREAKDOWN ==================")
for k, v in timings.items():
    pct = (v / total_backend_ms) * 100
    print(f"  {k:35s}: {v:6.2f} ms ({pct:4.1f}%)")
print(f"  {'TOTAL BACKEND PER-FRAME LATENCY':35s}: {total_backend_ms:6.2f} ms (approx {1000/total_backend_ms:4.1f} FPS)")
print("================================================================")

with open("profile_results.json", "w") as f:
    json.dump({"device": device, "timings": timings, "total_ms": total_backend_ms, "fps": 1000/total_backend_ms}, f, indent=2)

