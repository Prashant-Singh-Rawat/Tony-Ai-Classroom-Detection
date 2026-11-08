"""
backend/app/services/face/face_quality_service.py
=================================================
Quantitative Face Quality Assessment Service for Enterprise Biometric Governance.
Evaluates resolution, sharpness, illumination, contrast, landmark confidence,
and head angle prior to embedding extraction.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np


class FaceQualityStatus:
    GOOD_QUALITY = "GOOD_QUALITY"
    LOW_RESOLUTION = "LOW_RESOLUTION"
    BLURRY_FACE = "BLURRY_FACE"
    POOR_LIGHTING = "POOR_LIGHTING"
    FACE_OCCLUDED = "FACE_OCCLUDED"
    MULTIPLE_FACES = "MULTIPLE_FACES"
    NO_FACE_DETECTED = "NO_FACE_DETECTED"
    EXTREME_ANGLE = "EXTREME_ANGLE"


class FaceQualityService:
    def __init__(
        self,
        min_face_size_px: int = 40,
        min_laplacian_var: float = 30.0,
        min_brightness: float = 35.0,
        max_brightness: float = 245.0,
        min_contrast_std: float = 18.0,
        max_roll_degrees: float = 35.0,
    ) -> None:
        self.min_face_size = min_face_size_px
        self.min_laplacian_var = min_laplacian_var
        self.min_brightness = min_brightness
        self.max_brightness = max_brightness
        self.min_contrast_std = min_contrast_std
        self.max_roll_degrees = max_roll_degrees

    def assess_crop_quality(
        self,
        crop_bgr: np.ndarray,
        landmarks: Optional[np.ndarray] = None,
        detection_score: float = 1.0,
    ) -> Dict[str, Any]:
        """
        Assesses quality of a detected face crop.
        Returns detailed quantitative metrics and a pass/fail status code.
        """
        if crop_bgr is None or crop_bgr.size == 0:
            return {
                "passed": False,
                "status": FaceQualityStatus.NO_FACE_DETECTED,
                "message": "Empty or corrupt face crop.",
                "quality_score": 0.0,
            }

        h, w = crop_bgr.shape[:2]

        # 1. Resolution Check
        if w < self.min_face_size or h < self.min_face_size:
            return {
                "passed": False,
                "status": FaceQualityStatus.LOW_RESOLUTION,
                "message": f"Face resolution too low ({w}x{h} px, min {self.min_face_size}x{self.min_face_size} px required).",
                "quality_score": round(float(min(w, h) / self.min_face_size * 50.0), 1),
                "resolution": (w, h),
            }

        # Convert to Grayscale for metrics
        gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)

        # 2. Sharpness (Laplacian Variance)
        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        if lap_var < self.min_laplacian_var:
            return {
                "passed": False,
                "status": FaceQualityStatus.BLURRY_FACE,
                "message": f"Face is too blurry (sharpness score {lap_var:.1f}, min {self.min_laplacian_var:.1f}).",
                "quality_score": round(min(100.0, lap_var), 1),
                "sharpness": lap_var,
            }

        # 3. Brightness & Contrast
        mean_lum = float(np.mean(gray))
        std_lum = float(np.std(gray))

        if mean_lum < self.min_brightness:
            return {
                "passed": False,
                "status": FaceQualityStatus.POOR_LIGHTING,
                "message": f"Face is too dark (mean luminance {mean_lum:.1f}, min {self.min_brightness:.1f}).",
                "quality_score": round(float(mean_lum), 1),
                "brightness": mean_lum,
                "contrast": std_lum,
            }

        if mean_lum > self.max_brightness:
            return {
                "passed": False,
                "status": FaceQualityStatus.POOR_LIGHTING,
                "message": f"Face is overexposed (mean luminance {mean_lum:.1f}, max {self.max_brightness:.1f}).",
                "quality_score": round(max(0.0, 100.0 - (mean_lum - self.max_brightness)), 1),
                "brightness": mean_lum,
                "contrast": std_lum,
            }

        if std_lum < self.min_contrast_std:
            return {
                "passed": False,
                "status": FaceQualityStatus.POOR_LIGHTING,
                "message": f"Face contrast is insufficient ({std_lum:.1f}, min {self.min_contrast_std:.1f}).",
                "quality_score": round(float(std_lum * 2.0), 1),
                "contrast": std_lum,
            }

        # 4. Pose Angle Evaluation (Roll calculation from eye landmarks)
        roll_angle_deg = 0.0
        if landmarks is not None and len(landmarks) >= 2:
            left_eye = landmarks[0]
            right_eye = landmarks[1]
            dx = right_eye[0] - left_eye[0]
            dy = right_eye[1] - left_eye[1]
            roll_angle_deg = abs(math.degrees(math.atan2(dy, dx)))
            if roll_angle_deg > self.max_roll_degrees:
                return {
                    "passed": False,
                    "status": FaceQualityStatus.EXTREME_ANGLE,
                    "message": f"Head roll angle too extreme ({roll_angle_deg:.1f}°, max {self.max_roll_degrees}°). Please face upright.",
                    "quality_score": round(max(0.0, 100.0 - roll_angle_deg), 1),
                    "roll_degrees": roll_angle_deg,
                }

        # Composite Quality Score (0 to 100)
        norm_sharpness = min(1.0, lap_var / 120.0)
        norm_brightness = 1.0 - abs(mean_lum - 128.0) / 128.0
        norm_contrast = min(1.0, std_lum / 60.0)
        composite_score = round(
            float((0.40 * norm_sharpness + 0.35 * norm_brightness + 0.25 * norm_contrast) * 100.0),
            1,
        )

        return {
            "passed": True,
            "status": FaceQualityStatus.GOOD_QUALITY,
            "message": "Face image meets quality standards for biometric recognition.",
            "quality_score": composite_score,
            "sharpness": round(lap_var, 1),
            "brightness": round(mean_lum, 1),
            "contrast": round(std_lum, 1),
            "roll_degrees": round(roll_angle_deg, 1),
            "resolution": (w, h),
        }


face_quality_service = FaceQualityService()

