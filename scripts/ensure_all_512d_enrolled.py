import sys
import os
import cv2
import sqlite3

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from backend.app.database.db import SessionLocal
from backend.app.database import models
from backend.app.services.face_recognition_service import get_face_recognition_service

db = SessionLocal()
face_service = get_face_recognition_service()

students_dir = "data/student_photos"
folders = [f for f in os.listdir(students_dir) if os.path.isdir(os.path.join(students_dir, f))]

enrolled_count = 0
for stu_id in folders:
    # Check if student already has active 512-d templates
    active_512 = db.query(models.FaceTemplateRecord).filter(
        models.FaceTemplateRecord.student_id == stu_id,
        models.FaceTemplateRecord.is_active == True,
        models.FaceTemplateRecord.embedding_dim == 512
    ).count()

    stu = db.query(models.Student).filter(models.Student.id == stu_id).first()
    if not stu:
        continue

    # If missing or has fewer than 3 angles, enroll from disk
    if active_512 < 3:
        stu_folder = os.path.join(students_dir, stu_id)
        imgs = {}
        for angle in ["frontal", "left", "right"]:
            p = os.path.join(stu_folder, f"{angle}.jpg")
            if os.path.exists(p):
                im = cv2.imread(p)
                if im is not None:
                    imgs[angle] = im
        if imgs:
            try:
                res = face_service.enroll_student_templates(
                    student_id=stu_id,
                    images_dict=imgs,
                    db=db,
                    authorized_by="DATASET_ENROLLMENT_JOB"
                )
                enrolled_count += 1
                print(f"Enrolled/Updated {stu_id} ({stu.name}): {res['enrolled_angles']}")
            except Exception as e:
                print(f"Error enrolling {stu_id}: {e}")

face_service.invalidate_template_cache()

c_active = db.query(models.FaceTemplateRecord).filter(
    models.FaceTemplateRecord.is_active == True,
    models.FaceTemplateRecord.embedding_dim == 512
).count()
print(f"Total active 512-d ArcFace templates in SQLite: {c_active}")
db.close()
