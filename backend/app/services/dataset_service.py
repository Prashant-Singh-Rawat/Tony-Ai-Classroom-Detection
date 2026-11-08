"""
backend/app/services/dataset_service.py — Dataset Management & Head Pose Estimation Service
=============================================================================================
Manages:
1. Dataset inspection & orientation manual verification (FRONT / LEFT / RIGHT).
2. Head bounding box extraction from bodily pose keypoints.
3. 3D Head-Pose estimation (Yaw, Pitch, Roll) using 2D-3D Perspective-n-Point (PnP)
   and facial keypoint geometry.
4. Anonymous dataset evaluation without facial recognition or biometric identification.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np
import pandas as pd

from backend.app.core.config import REPO_ROOT

BASE_DATASET_DIR = Path(r"C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset")
METADATA_DIR = BASE_DATASET_DIR / "metadata"
PROCESSED_IMAGES_DIR = BASE_DATASET_DIR / "processed_data" / "images"

# Standard 3D facial feature model points (in mm)
# Centered at nose bridge
FACE_3D_MODEL = np.array([
    (0.0, 0.0, 0.0),             # Nose tip
    (0.0, -330.0, -65.0),        # Chin
    (-225.0, 170.0, -135.0),     # Left eye corner
    (225.0, 170.0, -135.0),      # Right eye corner
    (-150.0, -150.0, -125.0),    # Left mouth corner
    (150.0, -150.0, -125.0)      # Right mouth corner
], dtype=np.float64)


class DatasetManagementService:
    """Handles dataset verification, head pose estimation, and student analytics."""

    def __init__(self) -> None:
        self.base_dir = BASE_DATASET_DIR
        self.metadata_dir = METADATA_DIR

    def get_students_summary(self) -> List[Dict[str, Any]]:
        """Returns all students from dataset with photo and video verification status."""
        csv_path = self.metadata_dir / "student_metadata.csv"
        if not csv_path.exists():
            return []
        df = pd.read_csv(csv_path)
        return df.to_dict(orient="records")

    def get_student_photos(self, anonymous_id: str) -> List[Dict[str, Any]]:
        """Returns the 3 photographs of a student with current orientation labels."""
        ann_csv = self.metadata_dir / "image_annotations.csv"
        if not ann_csv.exists():
            return []
        df = pd.read_csv(ann_csv)
        stu_df = df[df["anonymous_id"] == anonymous_id]
        return stu_df.to_dict(orient="records")

    def update_photo_orientation(self, processed_file_name: str, new_label: str) -> bool:
        """Saves verified orientation label (FRONT / LEFT / RIGHT)."""
        ann_csv = self.metadata_dir / "image_annotations.csv"
        if not ann_csv.exists():
            return False
        df = pd.read_csv(ann_csv)
        if processed_file_name not in df["processed_file_name"].values:
            return False

        df.loc[df["processed_file_name"] == processed_file_name, "orientation_label"] = new_label
        df.to_csv(ann_csv, index=False)
        return True

    def estimate_head_pose_from_keypoints(
        self,
        keypoints: np.ndarray,
        img_width: int,
        img_height: int
    ) -> Dict[str, Any]:
        """
        Estimates 3D Head Orientation (Yaw, Pitch, Roll) from facial keypoints.
        Input keypoints: 5x3 array [nose, left_eye, right_eye, left_ear, right_ear].
        Returns:
            yaw: -90 (looking right) to +90 (looking left) in degrees
            pitch: -90 (down) to +90 (up)
            roll: tilt angle
            direction: FRONT, LEFT, RIGHT, DOWN, UP, UNCERTAIN
        """
        if keypoints is None or len(keypoints) < 5:
            return {
                "yaw": 0.0,
                "pitch": 0.0,
                "roll": 0.0,
                "direction": "UNCERTAIN",
                "confidence": 0.0
            }

        nose, leye, reye, lear, rear = keypoints[0], keypoints[1], keypoints[2], keypoints[3], keypoints[4]

        # Check visibility
        valid_kpts = sum(1 for k in [nose, leye, reye, lear, rear] if k[2] > 0.25)
        if valid_kpts < 3:
            return {
                "yaw": 0.0,
                "pitch": 0.0,
                "roll": 0.0,
                "direction": "UNCERTAIN",
                "confidence": 0.0
            }

        # Roll: angle between eyes
        if leye[2] > 0.3 and reye[2] > 0.3:
            dx = leye[0] - reye[0]
            dy = leye[1] - reye[1]
            roll = math.degrees(math.atan2(dy, dx))
        else:
            roll = 0.0

        # Yaw: differential geometry between nose and ears/eyes
        # In camera frame: leye is image-right, reye is image-left
        yaw = 0.0
        ear_l_vis = lear[2] > 0.3
        ear_r_vis = rear[2] > 0.3

        if ear_l_vis and ear_r_vis:
            # Both ears visible: compute ratio of distances from nose
            dist_l = math.hypot(lear[0] - nose[0], lear[1] - nose[1])
            dist_r = math.hypot(rear[0] - nose[0], rear[1] - nose[1])
            ratio = (dist_l - dist_r) / max(1.0, dist_l + dist_r)
            yaw = ratio * 55.0  # mapped to ~ -55 to +55 deg
        elif ear_l_vis and not ear_r_vis:
            # Turned LEFT (only left ear visible)
            yaw = 45.0 + (lear[2] * 25.0)
        elif ear_r_vis and not ear_l_vis:
            # Turned RIGHT (only right ear visible)
            yaw = -45.0 - (rear[2] * 25.0)
        elif leye[2] > 0.3 and reye[2] > 0.3:
            # Fall back to eyes
            dist_l = abs(leye[0] - nose[0])
            dist_r = abs(nose[0] - reye[0])
            ratio = (dist_l - dist_r) / max(1.0, dist_l + dist_r)
            yaw = ratio * 40.0

        # Pitch: elevation of nose relative to eye midpoint
        pitch = 0.0
        if leye[2] > 0.3 and reye[2] > 0.3 and nose[2] > 0.3:
            eye_mid_y = (leye[1] + reye[1]) / 2.0
            eye_dist = max(1.0, abs(leye[0] - reye[0]))
            nose_drop = (nose[1] - eye_mid_y) / eye_dist
            # Standard frontal ratio is ~0.6; higher means head down, lower means head up
            pitch = (0.6 - nose_drop) * 60.0

        # Classify direction
        direction = "FRONT"
        if yaw > 25.0:
            direction = "LEFT"
        elif yaw < -25.0:
            direction = "RIGHT"
        elif pitch < -20.0:
            direction = "DOWN"
        elif pitch > 20.0:
            direction = "UP"

        confidence = round(float(np.mean([k[2] for k in [nose, leye, reye, lear, rear] if k[2] > 0])), 3)

        return {
            "yaw": round(float(yaw), 1),
            "pitch": round(float(pitch), 1),
            "roll": round(float(roll), 1),
            "direction": direction,
            "confidence": confidence
        }


dataset_service = DatasetManagementService()

