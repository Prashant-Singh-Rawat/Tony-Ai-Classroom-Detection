"""
scripts/seed_arcface_embeddings.py
==================================
Batch Biometric Enrollment Script for ClassVision AI.
Iterates over all enrolled student records in the database, extracts frontal,
left, and right facial reference photos from data/student_photos/, detects faces
via RetinaFace, aligns them to canonical 112x112 space via 5-point affine similarity
transformation, computes 512-dimensional ArcFace L2-normalized feature vectors,
and stores them in face_template_records with active status.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import cv2
from backend.app.database.db import SessionLocal
from backend.app.database import models
from backend.app.services.face_recognition_service import get_face_recognition_service

def main():
    print("=" * 70)
    print("CLASSVISION AI — ARCFACE 512-D BIOMETRIC ENROLLMENT PIPELINE")
    print("=" * 70)

    db = SessionLocal()
    svc = get_face_recognition_service()
    photos_dir = PROJECT_ROOT / "data" / "student_photos"

    students = db.query(models.Student).filter(models.Student.is_active == True).all()
    print(f"Found {len(students)} active students in database.")
    print(f"Photo directory: {photos_dir}")

    total_enrolled_templates = 0
    enrolled_students = 0
    failed_students = 0

    t_start = time.time()

    for idx, stu in enumerate(students, 1):
        stu_id = stu.id
        stu_folder = photos_dir / stu_id
        if not stu_folder.exists():
            print(f"[{idx}/{len(students)}] Warning: Folder {stu_folder} does not exist for {stu.name} ({stu_id}).")
            failed_students += 1
            continue

        images_dict = {}
        for angle in ("frontal", "left", "right"):
            img_path = stu_folder / f"{angle}.jpg"
            if img_path.exists():
                img = cv2.imread(str(img_path))
                if img is not None and img.size > 0:
                    images_dict[angle] = img

        if not images_dict:
            print(f"[{idx}/{len(students)}] Warning: No readable photos found for {stu.name} ({stu_id}).")
            failed_students += 1
            continue

        try:
            res = svc.enroll_student_templates(
                student_id=stu_id,
                images_dict=images_dict,
                db=db,
                authorized_by="UNIVERSITY_REGISTRAR",
                consent_text="Institutional Biometric Enrollment for Automated Classroom Attendance",
            )
            count = len(res.get("enrolled_angles", []))
            total_enrolled_templates += count
            enrolled_students += 1
            print(f"[{idx}/{len(students)}] Enrolled {stu.name} ({stu.roll_no}): {res['enrolled_angles']} ({count} templates)")
        except Exception as e:
            print(f"[{idx}/{len(students)}] Error enrolling {stu.name} ({stu_id}): {e}")
            failed_students += 1

    db.close()
    elapsed = time.time() - t_start

    print("=" * 70)
    print(f"ENROLLMENT COMPLETE in {elapsed:.2f} seconds.")
    print(f"Successfully Enrolled Students: {enrolled_students}/{len(students)}")
    print(f"Total ArcFace 512-d Templates Created: {total_enrolled_templates}")
    print(f"Failed / Missing Students: {failed_students}")
    print("=" * 70)

if __name__ == "__main__":
    main()

