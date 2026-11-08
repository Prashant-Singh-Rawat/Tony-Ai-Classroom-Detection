"""
scripts/seed_university_data.py
===============================
Seeds comprehensive University Institutional ERP data for ClassVision AI:
- Administrator (ADMIN-001)
- Faculty Members (FAC-001, FAC-002)
- Examination Invigilators (INV-001, INV-002)
- Academic Departments, Courses & Curriculum Subjects
- Faculty Subject Assignments
- Physical Classrooms, Labs, Exam Halls & Mounted Cameras
- In-App Notifications
"""

from __future__ import annotations

import datetime
from datetime import timezone
import os
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.core.security import Role, get_password_hash
from backend.app.database.db import SessionLocal, init_db
from backend.app.database import models


def seed():
    print("=" * 70)
    print("CLASSVISION AI — SEEDING UNIVERSITY INSTITUTIONAL ERP DATA")
    print("=" * 70)

    init_db()
    db = SessionLocal()
    now = datetime.datetime.now(timezone.utc)

    # 1. Departments
    departments_data = [
        {
            "id": "dept_cse",
            "name": "Computer Science and Engineering",
            "code": "CSE",
            "head_of_department": "Dr. Arthur Pendelton",
            "contact_email": "hod.cse@classvision.edu",
            "office_location": "Block A, Room 301",
        },
        {
            "id": "dept_aids",
            "name": "Artificial Intelligence and Data Science",
            "code": "AI-DS",
            "head_of_department": "Dr. Eleanor Vance",
            "contact_email": "hod.aids@classvision.edu",
            "office_location": "Block B, Room 204",
        },
        {
            "id": "dept_exam",
            "name": "University Examination Control Division",
            "code": "EXAM-CTRL",
            "head_of_department": "Prof. Alan Turing",
            "contact_email": "controller.exams@classvision.edu",
            "office_location": "Administrative Tower, Ground Floor",
        },
    ]

    for d in departments_data:
        existing = db.query(models.Department).filter(models.Department.id == d["id"]).first()
        if not existing:
            dept = models.Department(**d, is_active=True, created_at=now)
            db.add(dept)
            print(f"  + Department: {d['name']} ({d['code']})")
    db.commit()

    # 2. Courses
    courses_data = [
        {
            "id": "course_bt_cse",
            "department_id": "dept_cse",
            "name": "Bachelor of Technology in Computer Science & Engineering",
            "code": "BT-CSE",
            "degree_level": "Undergraduate",
            "total_semesters": 8,
        },
        {
            "id": "course_bt_aids",
            "department_id": "dept_aids",
            "name": "Bachelor of Technology in Artificial Intelligence & Data Science",
            "code": "BT-AIDS",
            "degree_level": "Undergraduate",
            "total_semesters": 8,
        },
        {
            "id": "course_mt_cse",
            "department_id": "dept_cse",
            "name": "Master of Technology in Computer Science",
            "code": "MT-CSE",
            "degree_level": "Postgraduate",
            "total_semesters": 4,
        },
    ]

    for c in courses_data:
        existing = db.query(models.Course).filter(models.Course.id == c["id"]).first()
        if not existing:
            course = models.Course(**c, is_active=True, created_at=now)
            db.add(course)
            print(f"  + Course: {c['name']} ({c['code']})")
    db.commit()

    # 3. Curriculum Subjects
    subjects_data = [
        {
            "id": "subj_cs402",
            "course_id": "course_bt_cse",
            "department_id": "dept_cse",
            "name": "Advanced Computer Vision & Pattern Recognition",
            "code": "CS402",
            "semester": "6th",
            "credits": 4,
            "syllabus_summary": "Deep learning vision, pose estimation, feature embeddings, face recognition, spatial tracking.",
        },
        {
            "id": "subj_cs405",
            "course_id": "course_bt_cse",
            "department_id": "dept_cse",
            "name": "Deep Learning & Neural Architectures",
            "code": "CS405",
            "semester": "6th",
            "credits": 4,
            "syllabus_summary": "Transformers, CNNs, generative models, representation learning, optimization dynamics.",
        },
        {
            "id": "subj_cs410",
            "course_id": "course_bt_cse",
            "department_id": "dept_cse",
            "name": "Distributed Database Systems & Architecture",
            "code": "CS410",
            "semester": "6th",
            "credits": 3,
            "syllabus_summary": "PostgreSQL, ACID consistency, distributed transactions, sharding, query optimization.",
        },
        {
            "id": "subj_ai301",
            "course_id": "course_bt_aids",
            "department_id": "dept_aids",
            "name": "Multimodal Intelligence & Classroom Telemetry",
            "code": "AI301",
            "semester": "6th",
            "credits": 4,
            "syllabus_summary": "Speech recognition, OCR, multimodal fusion, behavioral analytics in educational domains.",
        },
    ]

    for s in subjects_data:
        existing = db.query(models.Subject).filter(models.Subject.id == s["id"]).first()
        if not existing:
            subj = models.Subject(**s, is_active=True, created_at=now)
            db.add(subj)
            print(f"  + Subject: {s['name']} ({s['code']})")
    db.commit()

    # 4. Classrooms & Mounted Cameras
    classrooms_data = [
        {
            "id": "room_cs_101",
            "room_number": "CS-101",
            "name": "Main Computer Science Lecture Auditorium",
            "building": "Academic Block A",
            "floor": "1st Floor",
            "capacity": 60,
            "room_type": "LECTURE_HALL",
            "department": "Computer Science and Engineering",
            "is_camera_connected": True,
        },
        {
            "id": "room_cs_102",
            "room_number": "CS-102",
            "name": "Artificial Intelligence Research Laboratory",
            "building": "Academic Block A",
            "floor": "1st Floor",
            "capacity": 45,
            "room_type": "COMPUTER_LAB",
            "department": "Artificial Intelligence and Data Science",
            "is_camera_connected": True,
        },
        {
            "id": "room_exam_hall_01",
            "room_number": "EXAM-HALL-01",
            "name": "Central University Examination Center",
            "building": "Administrative Tower",
            "floor": "Ground Floor",
            "capacity": 120,
            "room_type": "EXAM_CENTER",
            "department": "University Examination Control Division",
            "is_camera_connected": True,
        },
        {
            "id": "room_lab_01",
            "room_number": "LAB-01",
            "name": "Computer Vision & Robotics Lab",
            "building": "Academic Block B",
            "floor": "2nd Floor",
            "capacity": 35,
            "room_type": "COMPUTER_LAB",
            "department": "Computer Science and Engineering",
            "is_camera_connected": True,
        },
    ]

    for cr in classrooms_data:
        existing = db.query(models.Classroom).filter(models.Classroom.id == cr["id"]).first()
        if not existing:
            room = models.Classroom(**cr, is_active=True, created_at=now)
            db.add(room)
            print(f"  + Classroom: {cr['room_number']} ({cr['name']}) [Capacity: {cr['capacity']}]")
    db.commit()

    # Mounted Cameras
    cameras_data = [
        {"id": "cam_cs101_01", "classroom_id": "room_cs_101", "camera_name": "CAM_CS101_REAR_OVERHEAD", "camera_type": "OVERHEAD_WIDE", "status": "ONLINE"},
        {"id": "cam_cs102_01", "classroom_id": "room_cs_102", "camera_name": "CAM_CS102_PODIUM", "camera_type": "FRONTAL_PODIUM", "status": "ONLINE"},
        {"id": "cam_exam_01", "classroom_id": "room_exam_hall_01", "camera_name": "CAM_EXAM_HALL_CENTRAL", "camera_type": "OVERHEAD_WIDE", "status": "ONLINE"},
        {"id": "cam_lab01_01", "classroom_id": "room_lab_01", "camera_name": "CAM_LAB01_BENCH", "camera_type": "OVERHEAD_WIDE", "status": "ONLINE"},
    ]
    for cm in cameras_data:
        existing = db.query(models.ClassroomCamera).filter(models.ClassroomCamera.id == cm["id"]).first()
        if not existing:
            cam = models.ClassroomCamera(**cm, created_at=now)
            db.add(cam)
    db.commit()

    # 5. Accounts & Role Portals
    accounts = [
        # Administrator
        {
            "user_id": "ADMIN-001",
            "name": "Dr. Arthur Pendelton",
            "email": "admin@classvision.edu",
            "password": "Admin@ClassVision2026!",
            "role": Role.ADMINISTRATOR,
            "department": "University Administration & Head of Department",
            "must_change_password": False,
        },
        # Faculty 1
        {
            "user_id": "FAC-001",
            "name": "Dr. Robert Vance",
            "email": "r.vance@classvision.edu",
            "password": "Faculty@FAC0012026!",
            "role": Role.FACULTY,
            "department": "Computer Science and Engineering",
            "designation": "Associate Professor",
            "phone": "+1-555-019-2831",
            "office_room": "Block A, Room 312",
            "must_change_password": False,
        },
        # Faculty 2
        {
            "user_id": "FAC-002",
            "name": "Dr. Sarah Connor",
            "email": "s.connor@classvision.edu",
            "password": "Faculty@FAC0022026!",
            "role": Role.FACULTY,
            "department": "Artificial Intelligence and Data Science",
            "designation": "Assistant Professor",
            "phone": "+1-555-019-4822",
            "office_room": "Block B, Room 215",
            "must_change_password": False,
        },
        # Examination Invigilator 1
        {
            "user_id": "INV-001",
            "name": "Prof. Alan Turing",
            "email": "a.turing@classvision.edu",
            "password": "Invigilator@INV0012026!",
            "role": Role.INVIGILATOR,
            "department": "University Examination Control Division",
            "designation": "Chief Invigilation Officer",
            "phone": "+1-555-019-7711",
            "must_change_password": False,
        },
        # Examination Invigilator 2
        {
            "user_id": "INV-002",
            "name": "Dr. Ada Lovelace",
            "email": "a.lovelace@classvision.edu",
            "password": "Invigilator@INV0022026!",
            "role": Role.INVIGILATOR,
            "department": "University Examination Control Division",
            "designation": "Senior Invigilator",
            "phone": "+1-555-019-9944",
            "must_change_password": False,
        },
    ]

    print("\nProvisioning University Role Accounts:")
    for acc in accounts:
        existing_u = db.query(models.User).filter(models.User.user_id == acc["user_id"]).first()
        hashed = get_password_hash(acc["password"])

        if not existing_u:
            u_id = f"u_{acc['user_id'].lower().replace('-', '_')}"
            user = models.User(
                id=u_id,
                user_id=acc["user_id"],
                name=acc["name"],
                email=acc["email"],
                hashed_password=hashed,
                role=acc["role"],
                department=acc["department"],
                must_change_password=acc.get("must_change_password", False),
                is_active=True,
                created_at=now,
            )
            db.add(user)
            db.flush()

            # Create specific entity
            if acc["role"] == Role.FACULTY:
                fac = models.Faculty(
                    id=f"fac_{acc['user_id'].lower().replace('-', '_')}",
                    user_id=user.id,
                    faculty_id=acc["user_id"],
                    name=acc["name"],
                    department=acc["department"],
                    designation=acc.get("designation", "Faculty"),
                    email=acc["email"],
                    phone=acc.get("phone"),
                    office_room=acc.get("office_room"),
                    is_active=True,
                    created_at=now,
                )
                db.add(fac)

            elif acc["role"] == Role.INVIGILATOR:
                inv = models.Invigilator(
                    id=f"inv_{acc['user_id'].lower().replace('-', '_')}",
                    user_id=user.id,
                    invigilator_id=acc["user_id"],
                    name=acc["name"],
                    department=acc["department"],
                    designation=acc.get("designation", "Invigilator"),
                    email=acc["email"],
                    phone=acc.get("phone"),
                    is_active=True,
                    created_at=now,
                )
                db.add(inv)

            print(f"  + [{acc['role']}] {acc['user_id']} ({acc['name']}) -> {acc['email']} | Initial Password: {acc['password']}")
        else:
            # Update password
            existing_u.hashed_password = hashed
            existing_u.name = acc["name"]
            existing_u.role = acc["role"]
            existing_u.department = acc["department"]
            print(f"  * [{acc['role']}] {acc['user_id']} ({acc['name']}) updated. Password: {acc['password']}")

    db.commit()

    # 6. Faculty Subject Assignments
    fac1 = db.query(models.Faculty).filter(models.Faculty.faculty_id == "FAC-001").first()
    fac2 = db.query(models.Faculty).filter(models.Faculty.faculty_id == "FAC-002").first()

    if fac1:
        existing_asgn1 = db.query(models.FacultySubjectAssignment).filter(
            models.FacultySubjectAssignment.faculty_id == fac1.id,
            models.FacultySubjectAssignment.subject_id == "subj_cs402",
        ).first()
        if not existing_asgn1:
            db.add(models.FacultySubjectAssignment(
                id=f"fsa_fac1_cs402",
                faculty_id=fac1.id,
                subject_id="subj_cs402",
                classroom="CS-101",
                academic_year="2026-2027",
                semester="Spring 2026",
            ))

    if fac2:
        existing_asgn2 = db.query(models.FacultySubjectAssignment).filter(
            models.FacultySubjectAssignment.faculty_id == fac2.id,
            models.FacultySubjectAssignment.subject_id == "subj_cs405",
        ).first()
        if not existing_asgn2:
            db.add(models.FacultySubjectAssignment(
                id=f"fsa_fac2_cs405",
                faculty_id=fac2.id,
                subject_id="subj_cs405",
                classroom="CS-102",
                academic_year="2026-2027",
                semester="Spring 2026",
            ))
    db.commit()

    # 7. Seed Initial In-App Notifications
    notifs = [
        {
            "id": "notif_001",
            "user_id": "BROADCAST",
            "title": "Welcome to ClassVision AI Platform",
            "message": "ClassVision AI Enterprise Classroom Intelligence & Biometric Smart Attendance is operational.",
            "type": "SUCCESS",
            "link": "/dashboard",
        },
        {
            "id": "notif_002",
            "user_id": "BROADCAST",
            "title": "Midterm Examination Schedule Published",
            "message": "Midterm examinations for CS402 and CS405 scheduled in EXAM-HALL-01 starting next Monday.",
            "type": "INFO",
            "link": "/exam-monitoring",
        },
    ]
    for n in notifs:
        existing = db.query(models.InAppNotification).filter(models.InAppNotification.id == n["id"]).first()
        if not existing:
            db.add(models.InAppNotification(**n, read=False, created_at=now))
    db.commit()

    db.close()
    print("=" * 70)
    print("UNIVERSITY DATA SEEDING COMPLETE!")
    print("=" * 70)


if __name__ == "__main__":
    seed()

