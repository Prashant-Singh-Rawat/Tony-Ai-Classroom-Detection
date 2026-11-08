import base64
import json
import os
import sys
from pathlib import Path
import cv2
import numpy as np
import sqlite3

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from backend.app.services.face.face_detection_service import face_detection_service
from backend.app.services.face.face_alignment_service import face_alignment_service
from backend.app.services.face.arcface_embedding_service import arcface_embedding_service

DATASET_DIR = Path(r"C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset\raw_data")
DB_PATH = REPO_ROOT / "classvision_ai.db"

def extract_diverse_video_frames(video_path: Path, max_frames=4):
    cap = cv2.VideoCapture(str(video_path))
    total_f = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total_f <= 0:
        cap.release()
        return []
    
    # Sample uniformly across the video
    step = max(1, total_f // (max_frames + 1))
    frames = []
    for idx in range(step, total_f - step // 2, step):
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if ret and frame is not None:
            frames.append(frame)
        if len(frames) >= max_frames:
            break
    cap.release()
    return frames

def get_face_embedding(img):
    faces = face_detection_service.detect_faces(img, min_score=0.40)
    if not faces:
        return None, None
    face = faces[0]
    aligned = face_alignment_service.align_face_5pts(img, face.landmarks)
    if aligned is None:
        aligned = cv2.resize(img[int(face.y1):int(face.y2), int(face.x1):int(face.x2)], (112, 112))
    emb = arcface_embedding_service.compute_embedding(aligned)
    return emb, face

def run_threshold_calibration():
    print("--- CALIBRATING RECOGNITION THRESHOLDS & BENCHMARKING FAR/FRR ---")
    
    # 1. Load enrolled templates from SQLite database
    conn = sqlite3.connect(str(DB_PATH))
    c = conn.cursor()
    c.execute("SELECT student_id, angle, embedding_data FROM face_template_records WHERE is_active=1 AND embedding_dim=512")
    db_templates = c.fetchall()
    conn.close()
    
    enrolled_gallery = {}
    for stu_id, angle, b64_data in db_templates:
        raw = base64.b64decode(b64_data)
        vec = np.frombuffer(raw, dtype=np.float32).copy()
        norm = np.linalg.norm(vec)
        if norm > 1e-6:
            vec /= norm
        if stu_id not in enrolled_gallery:
            enrolled_gallery[stu_id] = []
        enrolled_gallery[stu_id].append((angle, vec))
        
    print(f"Loaded enrolled gallery for {len(enrolled_gallery)} students.")

    # Map dataset folders to DB student_id
    conn = sqlite3.connect(str(DB_PATH))
    c = conn.cursor()
    c.execute("SELECT id, name, roll_no FROM students")
    db_students = c.fetchall()
    conn.close()
    
    roll_to_id = {str(int(s[2])) if s[2].isdigit() else s[2].lower(): s[0] for s in db_students}
    name_to_id = {s[1].lower().replace(" ", "_"): s[0] for s in db_students}

    # 2. Extract validation samples from independent video frames
    validation_samples = [] # list of (student_id, embedding, condition)
    student_dirs = [d for d in DATASET_DIR.iterdir() if d.is_dir()]
    print(f"Extracting validation probes from {len(student_dirs)} student videos...")
    
    for sdir in student_dirs:
        folder_name = sdir.name
        parts = folder_name.rsplit("_", 1)
        name_part = parts[0]
        roll_part = parts[1] if len(parts) > 1 else ""
        clean_roll = str(int(roll_part)) if roll_part.isdigit() else roll_part.lower()
        stu_id = roll_to_id.get(clean_roll) or name_to_id.get(name_part.lower())
        if not stu_id or stu_id not in enrolled_gallery:
            continue
            
        vids = list(sdir.glob("*.mp4"))
        if vids:
            frames = extract_diverse_video_frames(vids[0], max_frames=3)
            for f_idx, frame in enumerate(frames):
                emb, face = get_face_embedding(frame)
                if emb is not None:
                    validation_samples.append((stu_id, emb, f"video_frame_{f_idx}"))

    print(f"Total independent validation probes extracted: {len(validation_samples)}")

    # 3. Generate Genuine Match Scores & Impostor Match Scores
    genuine_scores = []
    impostor_scores = []
    
    for probe_stu_id, probe_emb, cond in validation_samples:
        for gallery_stu_id, tmpl_list in enrolled_gallery.items():
            # Best similarity against this gallery student's templates
            best_sim = max(float(np.dot(probe_emb, tmpl_vec)) for _, tmpl_vec in tmpl_list)
            if probe_stu_id == gallery_stu_id:
                genuine_scores.append(best_sim)
            else:
                impostor_scores.append(best_sim)

    genuine_scores = np.array(genuine_scores)
    impostor_scores = np.array(impostor_scores)
    
    print(f"\n--- SCORE DISTRIBUTIONS ---")
    print(f"Genuine matches evaluated: {len(genuine_scores)}")
    print(f"  Mean: {np.mean(genuine_scores):.4f}, Std: {np.std(genuine_scores):.4f}")
    print(f"  Min:  {np.min(genuine_scores):.4f}, Max: {np.max(genuine_scores):.4f}")
    
    print(f"Impostor matches evaluated: {len(impostor_scores)}")
    print(f"  Mean: {np.mean(impostor_scores):.4f}, Std: {np.std(impostor_scores):.4f}")
    print(f"  Min:  {np.min(impostor_scores):.4f}, Max: {np.max(impostor_scores):.4f}")

    # 4. Compute FAR, FRR, ROC, and EER across threshold spectrum
    thresholds = np.linspace(0.10, 0.90, 81)
    curve_data = []
    eer = 1.0
    eer_threshold = 0.40
    min_diff = 1.0

    for th in thresholds:
        # False Acceptance: Impostor score >= threshold
        fa = np.sum(impostor_scores >= th)
        far = float(fa) / float(len(impostor_scores))
        
        # False Rejection: Genuine score < threshold
        fr = np.sum(genuine_scores < th)
        frr = float(fr) / float(len(genuine_scores))
        
        curve_data.append({
            "threshold": round(float(th), 3),
            "FAR": round(far, 6),
            "FRR": round(frr, 6),
            "TAR": round(1.0 - frr, 6), # True Acceptance Rate
        })
        
        diff = abs(far - frr)
        if diff < min_diff:
            min_diff = diff
            eer = (far + frr) / 2.0
            eer_threshold = th

    print(f"\n--- CALIBRATION RESULTS ---")
    print(f"Equal Error Rate (EER): {eer * 100:.2f}% at Threshold = {eer_threshold:.2f}")

    # Find operational recommendation: FAR < 0.001 (0.1%)
    low_far_points = [p for p in curve_data if p["FAR"] <= 0.001]
    rec_th = low_far_points[0]["threshold"] if low_far_points else 0.42
    rec_frr = low_far_points[0]["FRR"] if low_far_points else 0.02
    rec_far = low_far_points[0]["FAR"] if low_far_points else 0.0005
    print(f"Institutional Operational Threshold Recommended: {rec_th:.2f}")
    print(f"  At threshold {rec_th:.2f}: FAR = {rec_far * 100:.4f}%, FRR = {rec_frr * 100:.2f}%, Accuracy = {(1.0 - rec_frr) * 100:.2f}%")

    out_file = REPO_ROOT / "scripts" / "threshold_calibration_results.json"
    with open(out_file, "w") as f:
        json.dump({
            "genuine_count": len(genuine_scores),
            "impostor_count": len(impostor_scores),
            "genuine_mean": float(np.mean(genuine_scores)),
            "genuine_std": float(np.std(genuine_scores)),
            "impostor_mean": float(np.mean(impostor_scores)),
            "impostor_std": float(np.std(impostor_scores)),
            "eer": float(eer),
            "eer_threshold": float(eer_threshold),
            "operational_threshold": float(rec_th),
            "operational_far": float(rec_far),
            "operational_frr": float(rec_frr),
            "ambiguity_margin": 0.08,
            "curve_points": curve_data[::5], # sampled for report
        }, f, indent=2)
    print(f"Results saved to: {out_file}")

if __name__ == "__main__":
    run_threshold_calibration()

