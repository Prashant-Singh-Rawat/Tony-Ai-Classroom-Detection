import base64
import cv2
import numpy as np
import onnxruntime as ort
import sqlite3
import sys
from pathlib import Path
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import REPO_ROOT
from backend.app.services.face.face_detection_service import face_detection_service
from backend.app.services.face.face_alignment_service import face_alignment_service

model_path = str(REPO_ROOT / 'models' / 'face_recognition' / 'w600k_mbf.onnx')
sess = ort.InferenceSession(model_path, providers=['CPUExecutionProvider'])

photo_path = str(REPO_ROOT / 'data' / 'student_photos' / 'stu_18' / 'frontal.jpg')
img = cv2.imread(photo_path)
print('Photo loaded:', img is not None, img.shape if img is not None else None)

# 1. Detect face using YuNet
detected_faces = face_detection_service.detect_faces(img, min_score=0.35)
print(f"Detected faces: {len(detected_faces)}")
if not detected_faces:
    print("No face detected!")
    exit(1)

face = detected_faces[0]
print(f"Face bbox: {face.bbox}, confidence: {face.confidence:.4f}, landmarks: {face.landmarks is not None}")

# 2. Align face using 5-point similarity transform
aligned_crop = face_alignment_service.align_face_5pts(img, face.landmarks)
print(f"Aligned crop shape: {aligned_crop.shape if aligned_crop is not None else None}")

# 3. Compute ArcFace embedding
rgb = cv2.cvtColor(aligned_crop, cv2.COLOR_BGR2RGB)
blob = (rgb.astype(np.float32) - 127.5) / 127.5
blob = np.transpose(blob, (2, 0, 1))
blob = np.expand_dims(blob, axis=0)

out = sess.run(None, {sess.get_inputs()[0].name: blob})[0]
feat = out.flatten().astype(np.float32)
feat /= np.linalg.norm(feat)
print('Embedding computed:', feat.shape, 'Norm:', np.linalg.norm(feat))

# Compare with active DB template for stu_18
db_path = str(REPO_ROOT / 'classvision_ai.db')
conn = sqlite3.connect(db_path)
c = conn.cursor()
c.execute("SELECT id, angle, embedding_dim, is_active, embedding_data FROM face_template_records WHERE student_id='stu_18' AND is_active=1")
rows = c.fetchall()
print(f"\nComparing with active templates for stu_18 ({len(rows)} found):")
for tid, angle, dim, is_active, emb_data in rows:
    raw_bytes = base64.b64decode(emb_data)
    db_feat = np.frombuffer(raw_bytes, dtype=np.float32).copy()
    if dim == 512 and len(db_feat) == 512:
        db_feat /= np.linalg.norm(db_feat)
        sim = float(np.dot(feat, db_feat))
        print(f"  [Active] ID: {tid[:20]}.. | Angle: {angle:8s} | Cosine similarity: {sim:.4f}")
    else:
        print(f"  [Active] ID: {tid[:20]}.. | Angle: {angle:8s} | (Dim: {dim})")

conn.close()
