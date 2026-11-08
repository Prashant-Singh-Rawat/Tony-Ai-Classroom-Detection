import hashlib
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

DATASET_DIR = Path(r"C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset\raw_data")
DB_PATH = REPO_ROOT / "classvision_ai.db"

def compute_image_hash(img_bytes: bytes) -> str:
    return hashlib.sha256(img_bytes).hexdigest()

def estimate_pose_from_landmarks(landmarks: np.ndarray) -> str:
    # landmarks: [[lex, ley], [rex, rey], [nx, ny], [lmx, lmy], [rmx, rmy]]
    if landmarks is None or len(landmarks) < 5:
        return "UNKNOWN"
    lex, rex = landmarks[0][0], landmarks[1][0]
    nx = landmarks[2][0]
    eye_dist = abs(rex - lex)
    if eye_dist < 1e-4:
        return "UNKNOWN"
    # ratio of nose distance from left eye vs right eye
    ratio = (nx - lex) / eye_dist
    if 0.38 <= ratio <= 0.62:
        return "FRONTAL"
    elif ratio < 0.38:
        return "ROTATED_LEFT"
    else:
        return "ROTATED_RIGHT"

def audit_dataset():
    print(f"Auditing Dataset at: {DATASET_DIR}")
    assert DATASET_DIR.exists(), f"Dataset directory {DATASET_DIR} does not exist!"
    
    # Load DB students for authorization mapping
    conn = sqlite3.connect(str(DB_PATH))
    c = conn.cursor()
    c.execute("SELECT id, name, roll_no, department, semester, section FROM students")
    db_students = c.fetchall()
    conn.close()
    
    roll_to_student = {str(int(s[2])) if s[2].isdigit() else s[2].lower(): s for s in db_students}
    name_to_student = {s[1].lower().replace(" ", "_"): s for s in db_students}
    
    student_dirs = [d for d in DATASET_DIR.iterdir() if d.is_dir()]
    student_dirs.sort(key=lambda d: d.name)
    
    total_folders = len(student_dirs)
    total_images = 0
    total_videos = 0
    corrupted_images = []
    duplicate_images = []
    seen_hashes = {}
    blurry_images = []
    no_face_images = []
    multi_face_images = []
    
    confidences = []
    resolutions = []
    brightness_values = []
    pose_counts = {"FRONTAL": 0, "ROTATED_LEFT": 0, "ROTATED_RIGHT": 0, "UNKNOWN": 0}
    folder_stats = []
    unmapped_folders = []
    
    for sdir in student_dirs:
        folder_name = sdir.name
        # Match folder to DB student
        # Format e.g. "Prashant_018", "Hardin_010"
        parts = folder_name.rsplit("_", 1)
        name_part = parts[0]
        roll_part = parts[1] if len(parts) > 1 else ""
        clean_roll = str(int(roll_part)) if roll_part.isdigit() else roll_part.lower()
        
        matched_student = roll_to_student.get(clean_roll) or name_to_student.get(name_part.lower())
        if not matched_student:
            unmapped_folders.append(folder_name)
            
        img_files = list(sdir.glob("*.jpg")) + list(sdir.glob("*.jpeg")) + list(sdir.glob("*.png"))
        vid_files = list(sdir.glob("*.mp4")) + list(sdir.glob("*.avi")) + list(sdir.glob("*.mov"))
        
        total_images += len(img_files)
        total_videos += len(vid_files)
        
        valid_in_folder = 0
        for ipath in img_files:
            try:
                raw_bytes = ipath.read_bytes()
                ihash = compute_image_hash(raw_bytes)
                if ihash in seen_hashes:
                    duplicate_images.append((str(ipath), seen_hashes[ihash]))
                else:
                    seen_hashes[ihash] = str(ipath)
                    
                img = cv2.imdecode(np.frombuffer(raw_bytes, np.uint8), cv2.IMREAD_COLOR)
                if img is None or img.size == 0:
                    corrupted_images.append(str(ipath))
                    continue
                    
                h, w = img.shape[:2]
                resolutions.append((w, h))
                
                # Brightness
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                mean_b = float(np.mean(gray))
                brightness_values.append(mean_b)
                
                # Sharpness
                lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
                if lap_var < 25.0:
                    blurry_images.append((str(ipath), lap_var))
                    
                # Face detection
                faces = face_detection_service.detect_faces(img, min_score=0.25)
                if len(faces) == 0:
                    no_face_images.append(str(ipath))
                elif len(faces) > 1:
                    multi_face_images.append((str(ipath), len(faces)))
                else:
                    valid_in_folder += 1
                    conf = faces[0].confidence
                    confidences.append(conf)
                    pose = estimate_pose_from_landmarks(faces[0].landmarks)
                    pose_counts[pose] = pose_counts.get(pose, 0) + 1
            except Exception as e:
                corrupted_images.append((str(ipath), str(e)))
                
        folder_stats.append({
            "folder": folder_name,
            "matched_student_id": matched_student[0] if matched_student else None,
            "matched_name": matched_student[1] if matched_student else None,
            "matched_roll": matched_student[2] if matched_student else None,
            "images": len(img_files),
            "videos": len(vid_files),
            "valid_single_face_images": valid_in_folder,
        })

    report = {
        "dataset_path": str(DATASET_DIR),
        "total_student_folders": total_folders,
        "total_images": total_images,
        "total_videos": total_videos,
        "unmapped_folders_count": len(unmapped_folders),
        "unmapped_folders": unmapped_folders,
        "corrupted_images_count": len(corrupted_images),
        "corrupted_images": corrupted_images,
        "duplicate_images_count": len(duplicate_images),
        "duplicate_images": duplicate_images,
        "blurry_images_count": len(blurry_images),
        "no_face_images_count": len(no_face_images),
        "no_face_images": no_face_images,
        "multi_face_images_count": len(multi_face_images),
        "multi_face_images": multi_face_images,
        "mean_face_confidence": float(np.mean(confidences)) if confidences else 0.0,
        "min_face_confidence": float(np.min(confidences)) if confidences else 0.0,
        "max_face_confidence": float(np.max(confidences)) if confidences else 0.0,
        "pose_distribution": pose_counts,
        "lighting_variation": {
            "mean_brightness": float(np.mean(brightness_values)) if brightness_values else 0.0,
            "min_brightness": float(np.min(brightness_values)) if brightness_values else 0.0,
            "max_brightness": float(np.max(brightness_values)) if brightness_values else 0.0,
            "std_brightness": float(np.std(brightness_values)) if brightness_values else 0.0,
        },
        "resolution_distribution": {
            "common_resolutions": list(set(resolutions))[:5],
            "min_w": min(r[0] for r in resolutions) if resolutions else 0,
            "max_w": max(r[0] for r in resolutions) if resolutions else 0,
            "min_h": min(r[1] for r in resolutions) if resolutions else 0,
            "max_h": max(r[1] for r in resolutions) if resolutions else 0,
        },
        "folder_stats": folder_stats,
    }
    
    out_file = REPO_ROOT / "scripts" / "dataset_audit_result.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        
    print(f"\n--- AUDIT SUMMARY ---")
    print(f"Total Student Folders: {total_folders}")
    print(f"Total Images: {total_images}")
    print(f"Total Videos: {total_videos}")
    print(f"Corrupted Images: {len(corrupted_images)}")
    print(f"Duplicate Images: {len(duplicate_images)}")
    print(f"Blurry Images (<25 Laplacian): {len(blurry_images)}")
    print(f"No Face Images: {len(no_face_images)}")
    print(f"Multiple Face Images: {len(multi_face_images)}")
    print(f"Average Face Confidence: {report['mean_face_confidence']:.4f}")
    print(f"Pose Distribution: {pose_counts}")
    print(f"Lighting: Mean={report['lighting_variation']['mean_brightness']:.1f}, Std={report['lighting_variation']['std_brightness']:.1f}")
    print(f"Unmapped Folders: {len(unmapped_folders)}")
    print(f"Audit results written to: {out_file}")

if __name__ == "__main__":
    audit_dataset()

