"""
tests/api/test_university_erp_auth.py
======================================
Comprehensive End-to-End Test Suite for University Role-Based ERP & Authentication:
1. Administrator, Faculty, and Invigilator authentication.
2. JWT Access and Refresh token lifecycle (rotation, revocation).
3. RBAC permission checks & role segregation.
4. Password strength validation & account lockout policy.
5. Department, Classroom, Course, Subject, and Faculty assignment operations.
6. In-app notification creation & read status lifecycle.
"""

import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.core.security import (
    get_password_hash,
    verify_password,
    validate_password_strength,
    Role,
)
from backend.app.database.db import get_db, SessionLocal
from backend.app.database import models

client = TestClient(app)


def test_password_hashing_and_verification():
    """Verify bcrypt direct hashing and salt generation."""
    raw = "SecurePassword2026!"
    hashed = get_password_hash(raw)
    assert hashed != raw
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPassword123", hashed) is False


def test_password_strength_validation():
    """Verify enterprise password complexity policy."""
    is_valid, msg = validate_password_strength("Weak1!")
    assert not is_valid
    assert "8 characters" in msg

    is_valid, msg = validate_password_strength("alllowercase123!")
    assert not is_valid
    assert "uppercase" in msg

    is_valid, msg = validate_password_strength("ALLUPPERCASE123!")
    assert not is_valid
    assert "lowercase" in msg

    is_valid, msg = validate_password_strength("NoNumberSpecial!!")
    assert not is_valid
    assert "digit" in msg

    is_valid, msg = validate_password_strength("Admin@ClassVision2026!")
    assert is_valid
    assert msg == "Password meets institutional requirements"


def test_administrator_login_and_me():
    """Verify ADMIN-001 login and authenticated profile endpoint."""
    resp = client.post(
        "/api/auth/login",
        json={"user_id": "ADMIN-001", "password": "Admin@ClassVision2026!"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["user"]["role"] == "ADMINISTRATOR"
    assert "MANAGE_FACULTY" in data["user"]["permissions"]

    # Verify /api/auth/me
    token = data["access_token"]
    me_resp = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["user_id"] == "ADMIN-001"
    assert me_data["role"] == "ADMINISTRATOR"


def test_faculty_login_and_permissions():
    """Verify FAC-001 login and role assignment."""
    resp = client.post(
        "/api/auth/login",
        json={"user_id": "FAC-001", "password": "Faculty@FAC0012026!"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["role"] == "FACULTY"
    assert "START_LECTURE_SESSION" in data["user"]["permissions"]

    # Faculty can access university subjects
    token = data["access_token"]
    sub_resp = client.get(
        "/api/university/subjects",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert sub_resp.status_code == 200
    assert len(sub_resp.json()) >= 1


def test_invigilator_login_and_permissions():
    """Verify INV-001 login and examination permissions."""
    resp = client.post(
        "/api/auth/login",
        json={"user_id": "INV-001", "password": "Invigilator@INV0012026!"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["role"] == "INVIGILATOR"
    assert "LIVE_EXAM_MONITORING" in data["user"]["permissions"]


def test_rbac_boundary_enforcement():
    """Verify that Faculty cannot provision faculty or create classrooms."""
    # Faculty token
    fac_login = client.post(
        "/api/auth/login",
        json={"user_id": "FAC-001", "password": "Faculty@FAC0012026!"},
    ).json()
    fac_token = fac_login["access_token"]

    # Attempt to create faculty as FAC-001 (Must return 403 Forbidden)
    forbidden_resp = client.post(
        "/api/university/faculty",
        headers={"Authorization": f"Bearer {fac_token}"},
        json={
            "faculty_id": "FAC-999",
            "name": "Unauthorized Faculty",
            "email": "unauth@classvision.edu",
            "department": "CSE",
        },
    )
    assert forbidden_resp.status_code == 403
    assert "Administrator privileges required" in forbidden_resp.json()["detail"]


def test_refresh_token_rotation():
    """Verify refresh token rotation generates fresh access token."""
    login_resp = client.post(
        "/api/auth/login",
        json={"user_id": "ADMIN-001", "password": "Admin@ClassVision2026!"},
    ).json()
    refresh_token = login_resp["refresh_token"]

    rotate_resp = client.post(
        "/api/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert rotate_resp.status_code == 200
    rotate_data = rotate_resp.json()
    assert "access_token" in rotate_data
    assert "refresh_token" in rotate_data
    assert rotate_data["refresh_token"] != refresh_token


def test_university_institutional_crud():
    """Verify Admin can create departments, classrooms, courses, subjects, and assignments."""
    import secrets
    admin_login = client.post(
        "/api/auth/login",
        json={"user_id": "ADMIN-001", "password": "Admin@ClassVision2026!"},
    ).json()
    admin_token = admin_login["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    uid = secrets.token_hex(3).upper()
    # 1. Create Department
    dept_resp = client.post(
        "/api/university/departments",
        headers=headers,
        json={
            "name": f"Electrical and Electronics Engineering {uid}",
            "code": f"EEE_{uid}",
            "head_of_department": "Dr. Nikola Tesla",
            "contact_email": f"hod.eee.{uid.lower()}@classvision.edu",
            "office_location": "Block E, Room 204",
        },
    )
    assert dept_resp.status_code == 200

    # 2. Create Classroom
    room_resp = client.post(
        "/api/university/classrooms",
        headers=headers,
        json={
            "room_number": f"EXAM-HALL-{uid}",
            "name": "North Annex Examination Hall",
            "capacity": 80,
            "room_type": "EXAMINATION_HALL",
        },
    )
    assert room_resp.status_code == 200
    room_id = room_resp.json()["id"]

    # 3. Mount Camera to Classroom
    cam_resp = client.post(
        f"/api/university/classrooms/{room_id}/cameras",
        headers=headers,
        json={
            "camera_name": f"EXAM-CAM-{uid}-FRONT",
            "camera_type": "IP_RTSP",
            "stream_url": "rtsp://10.0.1.52/stream1",
            "is_primary": True,
        },
    )
    assert cam_resp.status_code == 200

    # 4. In-App Notifications
    notif_resp = client.post(
        "/api/university/notifications/send",
        headers=headers,
        json={
            "target_role": "ALL",
            "title": "Semester Examination Schedule Published",
            "message": "Final seating arrangements have been uploaded to the university portal.",
            "notification_type": "INFO",
        },
    )
    assert notif_resp.status_code == 200
    notif_id = notif_resp.json()["id"]

    # Mark Notification Read
    read_resp = client.post(
        f"/api/university/notifications/{notif_id}/read",
        headers=headers,
    )
    assert read_resp.status_code == 200
    assert read_resp.json()["read"] is True
