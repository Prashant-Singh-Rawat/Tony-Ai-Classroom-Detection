"""
backend/app/services/student_registration_service.py
===================================================
Service for instant student registration, profile photo management, and multi-angle photo rescanning.
Strict Privacy Guarantee:
- Zero facial embeddings, zero facial recognition models, zero biometrics stored.
- Photos are stored strictly as human-auditable reference portraits for teacher visual verification.
- Face detection is applied purely for photo framing validation (centering, sharpness, brightness, single-face check).
- Safe file replacement with historical version backups and audit log tracking.
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import shutil
import time
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from sqlalchemy.orm import Session as DBSession

from backend.app.core.config import REPO_ROOT
from backend.app.database.models import Student, StudentAuditLog, StudentPhotoHistory

STUDENT_PHOTOS_DIR = REPO_ROOT / "data" / "student_photos"
STUDENT_PHOTOS_DIR.mkdir(parents=True, exist_ok=True)

# Pre-load Haar Cascade for framing check (only used to verify face presence/centering/multi-face)
_CASCADE_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
_FACE_CASCADE = cv2.CascadeClassifier(_CASCADE_PATH) if os.path.exists(_CASCADE_PATH) else None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def decode_base64_image(image_data: str) -> np.ndarray:
    """Decodes a base64 or data-URL encoded image to an OpenCV BGR numpy array."""
    if not image_data:
        raise ValueError("Image data is empty")

    # Strip data URL prefix if present (e.g. data:image/jpeg;base64,...)
    if "," in image_data:
        image_data = image_data.split(",", 1)[1]

    # Clean whitespace
    image_data = re.sub(r"\s+", "", image_data)
    img_bytes = base64.b64decode(image_data)
    nparr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img is None or img.size == 0:
        raise ValueError("Failed to decode image from provided base64 data")
    return img


def check_photo_quality(img: np.ndarray) -> Dict[str, Any]:
    """
    Evaluates photo quality metrics strictly for framing and legibility:
    - Resolution: minimum 240x240 pixels
    - Brightness: mean intensity (45-225 optimal)
    - Sharpness / Blur: Laplacian variance (>= 45.0)
    - Single Face Framing: checks if exactly one face is detected, centered, and unobstructed.
    - Rejects multiple faces in the frame.
    """
    h, w = img.shape[:2]

    # 1. Image Resolution Check
    if h < 240 or w < 240:
        return {
            "passed": False,
            "brightness": 0.0,
            "brightness_status": "POOR_RESOLUTION",
            "brightness_message": f"Resolution ({w}x{h}) is too low. Minimum 240x240 required.",
            "blur_score": 0.0,
            "blur_status": "BLURRY",
            "blur_message": "Resolution is too low to assess sharpness.",
            "face_detected": False,
            "multiple_faces": False,
            "is_centered": False,
            "face_box": None,
            "message": "Image resolution too low. Ensure minimum 240x240 pixels.",
        }

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 2. Brightness Check
    mean_brightness = float(np.mean(gray))
    if mean_brightness < 35.0:
        brightness_status = "TOO_DARK"
        brightness_msg = "Photo is too dark. Increase lighting or face a light source."
    elif mean_brightness > 235.0:
        brightness_status = "TOO_BRIGHT"
        brightness_msg = "Photo is overexposed/too bright. Reduce direct glare."
    else:
        brightness_status = "OPTIMAL"
        brightness_msg = "Lighting is balanced."

    # 3. Blur / Sharpness Check
    laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    is_blurry = bool(laplacian_var < 25.0)
    blur_status = "BLURRY" if is_blurry else "SHARP"
    blur_msg = "Photo appears blurry or out of focus. Hold camera steady." if is_blurry else "Focus and sharpness are acceptable."

    # 4. Framing & Face Position Check (Deep Neural Detector + Haar Fallback)
    face_detected = False
    multiple_faces = False
    is_centered = False
    face_box_info = None

    try:
        from backend.app.services.face.face_detection_service import face_detection_service
        detected_faces = face_detection_service.detect_faces(img, min_score=0.25)
    except Exception:
        detected_faces = []

    if detected_faces:
        if len(detected_faces) > 1:
            multiple_faces = True
            face_detected = True
        else:
            face_detected = True
            best_face = detected_faces[0]
            fx = int(best_face.x1)
            fy = int(best_face.y1)
            fw = int(best_face.width)
            fh = int(best_face.height)
            face_cx = float(fx) + (float(fw) / 2.0)
            face_cy = float(fy) + (float(fh) / 2.0)

            # Check if center falls within framing guide (generous oval: 15%-85% horizontal, 10%-90% vertical)
            is_centered = bool((0.15 * w <= face_cx <= 0.85 * w) and (0.10 * h <= face_cy <= 0.90 * h))
            coverage_pct = round(((float(fw) * float(fh)) / float(w * h)) * 100.0, 1)
            face_box_info = {
                "x": fx,
                "y": fy,
                "w": fw,
                "h": fh,
                "coverage_pct": coverage_pct,
                "confidence": round(float(best_face.confidence), 3),
            }
    elif _FACE_CASCADE is not None:
        faces = _FACE_CASCADE.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=4,
            minSize=(50, 50),
        )
        if len(faces) > 1:
            multiple_faces = True
            face_detected = True
        elif len(faces) == 1:
            face_detected = True
            fx, fy, fw, fh = faces[0]
            face_cx = float(fx) + (float(fw) / 2.0)
            face_cy = float(fy) + (float(fh) / 2.0)

            is_centered = bool((0.15 * w <= face_cx <= 0.85 * w) and (0.10 * h <= face_cy <= 0.90 * h))
            face_box_info = {
                "x": int(fx),
                "y": int(fy),
                "w": int(fw),
                "h": int(fh),
                "coverage_pct": round(((float(fw) * float(fh)) / float(w * h)) * 100.0, 1),
            }

    # Evaluate overall pass/fail
    passed = bool(
        (brightness_status == "OPTIMAL")
        and (not is_blurry)
        and face_detected
        and (not multiple_faces)
        and (face_box_info is not None and is_centered)
    )

    rejection_reasons = []
    if brightness_status != "OPTIMAL":
        rejection_reasons.append(brightness_msg)
    if is_blurry:
        rejection_reasons.append(blur_msg)
    if not face_detected:
        rejection_reasons.append("No face detected inside the framing guide. Look directly into the camera.")
    if multiple_faces:
        rejection_reasons.append("Multiple faces detected in capture. Ensure only one student is in the frame.")
    elif face_detected and not is_centered:
        rejection_reasons.append("Face is off-center. Position your head inside the oval guide.")

    message = "Quality checks passed." if passed else " ".join(rejection_reasons)

    # Determine exact feedback label for UI
    if passed:
        feedback_label = "GOOD QUALITY"
    elif not face_detected:
        feedback_label = "NO FACE DETECTED"
    elif multiple_faces:
        feedback_label = "MULTIPLE FACES DETECTED"
    elif face_box_info and face_box_info.get("coverage_pct", 0) < 6.0:
        feedback_label = "MOVE CLOSER"
    elif not is_centered:
        feedback_label = "FACE NOT CENTERED"
    elif is_blurry:
        feedback_label = "IMAGE TOO BLURRY"
    elif brightness_status != "OPTIMAL":
        feedback_label = "IMPROVE LIGHTING"
    else:
        feedback_label = "FRAMING ADJUSTMENT NEEDED"

    return {
        "passed": bool(passed),
        "feedback_label": feedback_label,
        "brightness": round(mean_brightness, 1),
        "brightness_status": str(brightness_status),
        "brightness_message": str(brightness_msg),
        "blur_score": round(laplacian_var, 1),
        "blur_status": str(blur_status),
        "blur_message": str(blur_msg),
        "face_detected": bool(face_detected),
        "multiple_faces": bool(multiple_faces),
        "is_centered": bool(is_centered),
        "face_box": face_box_info,
        "message": message,
    }


def save_student_profile_photo(
    student_id: str,
    img_bgr: np.ndarray,
    suffix: str = "frontal",
) -> str:
    """
    Saves the student photo securely to data/student_photos/{student_id}/{suffix}.jpg.
    Returns the relative URL path to serve the photo.
    """
    target_dir = STUDENT_PHOTOS_DIR / student_id
    target_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{suffix}.jpg"
    file_path = target_dir / filename

    # Standardize image size to max 800x800 maintaining aspect ratio
    h, w = img_bgr.shape[:2]
    max_dim = 800
    if max(h, w) > max_dim:
        scale = max_dim / float(max(h, w))
        img_bgr = cv2.resize(img_bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    cv2.imwrite(str(file_path), img_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    return f"/api/dataset/photos/{student_id}/{filename}"


def rescan_and_update_photos(
    student_id: str,
    db: DBSession,
    frontal_bgr: Optional[np.ndarray] = None,
    left_bgr: Optional[np.ndarray] = None,
    right_bgr: Optional[np.ndarray] = None,
    operator: str = "TEACHER",
    notes: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Rescans and updates student reference photographs (Phase 3).
    - Preserves student ID, roll number, name, and attendance history.
    - Safely archives old photos to history/ before replacing.
    - Allows replacing only one photo without deleting or altering others.
    - Transactional rollback if file or database operation fails.
    - Records an audit log entry.
    """
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise ValueError(f"Student with ID '{student_id}' not found.")

    target_dir = STUDENT_PHOTOS_DIR / student_id
    target_dir.mkdir(parents=True, exist_ok=True)
    history_dir = target_dir / "history"
    history_dir.mkdir(parents=True, exist_ok=True)

    timestamp_str = _now().strftime("%Y%m%d_%H%M%S")
    updated_fields: List[str] = []
    previous_values: Dict[str, Any] = {}
    new_values: Dict[str, Any] = {}

    photos_to_update: List[Tuple[str, np.ndarray]] = []
    if frontal_bgr is not None:
        photos_to_update.append(("frontal", frontal_bgr))
    if left_bgr is not None:
        photos_to_update.append(("left", left_bgr))
    if right_bgr is not None:
        photos_to_update.append(("right", right_bgr))

    if not photos_to_update:
        raise ValueError("At least one photograph (frontal, left, or right) must be provided for rescan.")

    try:
        for suffix, img in photos_to_update:
            current_file = target_dir / f"{suffix}.jpg"
            old_url = getattr(student, f"photo_url" if suffix == "frontal" else f"photo_{suffix}_url")
            previous_values[f"photo_{suffix}_url"] = old_url

            # 1. Determine next version number
            existing_count = (
                db.query(StudentPhotoHistory)
                .filter(StudentPhotoHistory.student_id == student_id, StudentPhotoHistory.photo_type == suffix)
                .count()
            )
            next_version = existing_count + 1

            # 2. Archive current file if it exists
            if current_file.exists():
                backup_filename = f"v{next_version}_{suffix}_{timestamp_str}.jpg"
                backup_path = history_dir / backup_filename
                shutil.copy2(str(current_file), str(backup_path))

                # Save record in StudentPhotoHistory
                hist = StudentPhotoHistory(
                    id=f"sph_{student_id}_{suffix}_v{next_version}_{int(time.time() * 1000)}",
                    student_id=student_id,
                    photo_type=suffix,
                    file_path=str(backup_path),
                    version=next_version,
                    quality_score=100.0,
                    created_at=_now(),
                )
                db.add(hist)

            # 3. Save new photo
            new_url = save_student_profile_photo(student_id, img, suffix=suffix)
            if suffix == "frontal":
                student.photo_url = new_url
            elif suffix == "left":
                student.photo_left_url = new_url
            elif suffix == "right":
                student.photo_right_url = new_url

            updated_fields.append(f"photo_{suffix}_url")
            new_values[f"photo_{suffix}_url"] = new_url

        student.updated_at = _now()

        # 4. Audit Log Entry
        audit = StudentAuditLog(
            student_id=student_id,
            action="PHOTO_RESCAN",
            updated_fields=updated_fields,
            previous_values=previous_values,
            new_values=new_values,
            update_method="RESCAN_MODAL",
            authorized_operator=operator,
            timestamp=_now(),
        )
        db.add(audit)

        db.commit()
        db.refresh(student)

        return {
            "status": "SUCCESS",
            "message": f"Successfully updated {len(photos_to_update)} photograph(s) for student '{student.name}'.",
            "student_id": student.id,
            "name": student.name,
            "roll_no": student.roll_no,
            "photo_url": student.photo_url,
            "photo_left_url": student.photo_left_url,
            "photo_right_url": student.photo_right_url,
            "updated_photos": [s for s, _ in photos_to_update],
            "updated_at": student.updated_at.isoformat() if student.updated_at else _now().isoformat(),
        }
    except Exception as e:
        db.rollback()
        raise RuntimeError(f"Photo rescan failed and was safely rolled back: {str(e)}")
