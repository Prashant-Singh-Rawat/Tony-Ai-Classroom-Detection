"""
backend/app/services/head_pose_service.py — 6DoF Head Pose & Board-Facing Estimation Service
=============================================================================================
Provides real-time head pose estimation (Yaw, Pitch, Roll) and classroom board-facing
orientation classification using:
1. Pretrained SixDRepNet Deep 6DoF Head Pose Neural Network (6DRepNet_300W_LP_AFLW2000).
2. Fast OpenCV SQPNP 5-Point Facial Landmark 3D Solver.
3. YOLO-Pose 17-Point Skeletal Keypoint Geometry (Ear asymmetry, Eye-Nose vertical compression).
4. Classroom Board Orientation Calibration (configurable board angle relative to camera).
5. Temporal EMA smoothing (window=5 frames) with sustained downward observation tracking.

Privacy: Operates on anonymous coordinates and image crops only.
         Zero biometric identification or persistent tracking.
"""

from __future__ import annotations

import logging
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Standard 3D anthropometric face model coordinates (in millimeters)
MODEL_POINTS_5 = np.array([
    [-38.0, -12.0, -37.0],  # left eye
    [38.0, -12.0, -37.0],   # right eye
    [0.0, 12.0, 0.0],       # nose tip
    [-25.0, 52.0, -25.0],   # left mouth corner
    [25.0, 52.0, -25.0],    # right mouth corner
], dtype=np.float64)


@dataclass
class HeadPoseResult:
    """Single-frame head pose estimation result."""
    yaw: float          # degrees: positive = right turn, negative = left turn
    pitch: float        # degrees: positive = down, negative = up
    roll: float         # degrees: lateral tilt
    direction: str      # FORWARD | LEFT | RIGHT | DOWN | UP | EXTREME_TURN | FACING_BOARD | UNCERTAIN
    confidence: float
    board_facing: bool
    face_crop_px: Tuple[int, int]
    inference_ms: float
    provenance: str = "SIXDREPNET_PRETRAINED"


@dataclass
class SmoothedHeadPoseResult:
    """EMA-smoothed head pose for a single tracked person."""
    track_id: str
    yaw_smooth: float
    pitch_smooth: float
    roll_smooth: float
    direction: str
    board_facing: bool
    sustained_down_seconds: float
    sustained_turn_seconds: float
    raw: HeadPoseResult
    frame_count: int


def classify_head_direction(
    yaw: float,
    pitch: float,
    board_angle_deg: float = 0.0,
    is_exam_mode: bool = False,
) -> Tuple[str, bool]:
    """
    Classifies neutral head and gaze direction from smoothed angles.
    Also tests if student is facing the configured classroom board.
    """
    abs_yaw = abs(yaw)
    abs_pitch = abs(pitch)

    # Board-facing calibration check
    board_delta = abs((yaw - board_angle_deg + 180) % 360 - 180)
    is_board_facing = (board_delta <= 32.0 and abs_pitch <= 25.0)

    if not is_exam_mode and is_board_facing:
        return "FACING_BOARD", True

    if pitch > 20.0:
        return "DOWN", is_board_facing
    elif pitch < -20.0:
        return "UP", is_board_facing
    elif abs_yaw > 48.0:
        return "EXTREME_TURN", is_board_facing
    elif yaw > 20.0:
        return "RIGHT", is_board_facing
    elif yaw < -20.0:
        return "LEFT", is_board_facing
    else:
        return "FORWARD", is_board_facing


class HeadPoseTracker:
    """Per-track temporal EMA smoother and sustained orientation duration tracker."""

    def __init__(self, track_id: str, alpha: float = 0.35, window: int = 5):
        self.track_id = track_id
        self.alpha = alpha
        self.window = window
        self._yaw_ema: Optional[float] = None
        self._pitch_ema: Optional[float] = None
        self._roll_ema: Optional[float] = None
        self._frame_count: int = 0
        self._last_timestamp: float = time.time()
        self.sustained_down_seconds: float = 0.0
        self.sustained_turn_seconds: float = 0.0

    def update(
        self,
        raw: HeadPoseResult,
        board_angle_deg: float = 0.0,
        is_exam_mode: bool = False,
    ) -> SmoothedHeadPoseResult:
        """Update EMA and duration accumulators with a new measurement."""
        now = time.time()
        dt = max(0.01, min(0.5, now - self._last_timestamp))
        self._last_timestamp = now
        self._frame_count += 1

        if self._yaw_ema is None:
            self._yaw_ema = raw.yaw
            self._pitch_ema = raw.pitch
            self._roll_ema = raw.roll
        else:
            self._yaw_ema = self.alpha * raw.yaw + (1.0 - self.alpha) * self._yaw_ema
            self._pitch_ema = self.alpha * raw.pitch + (1.0 - self.alpha) * self._pitch_ema
            self._roll_ema = self.alpha * raw.roll + (1.0 - self.alpha) * self._roll_ema

        direction, is_board_facing = classify_head_direction(
            self._yaw_ema,
            self._pitch_ema,
            board_angle_deg=board_angle_deg,
            is_exam_mode=is_exam_mode,
        )

        # Track sustained durations
        if direction == "DOWN":
            self.sustained_down_seconds += dt
        else:
            self.sustained_down_seconds = max(0.0, self.sustained_down_seconds - dt * 1.5)

        if direction in ("LEFT", "RIGHT", "EXTREME_TURN"):
            self.sustained_turn_seconds += dt
        else:
            self.sustained_turn_seconds = max(0.0, self.sustained_turn_seconds - dt * 1.5)

        return SmoothedHeadPoseResult(
            track_id=self.track_id,
            yaw_smooth=round(self._yaw_ema, 1),
            pitch_smooth=round(self._pitch_ema, 1),
            roll_smooth=round(self._roll_ema, 1),
            direction=direction,
            board_facing=is_board_facing,
            sustained_down_seconds=round(self.sustained_down_seconds, 2),
            sustained_turn_seconds=round(self.sustained_turn_seconds, 2),
            raw=raw,
            frame_count=self._frame_count,
        )


class HeadPoseService:
    """
    Unified Head Pose & Orientation Estimation Service.
    Integrates SixDRepNet deep model, OpenCV SQPNP landmarks, and YOLO-pose keypoint fallback.
    """

    MIN_CROP_SIZE = 36

    def __init__(self) -> None:
        self._sixd_model = None
        self._trackers: Dict[str, HeadPoseTracker] = {}
        self._board_calibrations: Dict[str, float] = {
            "default": 0.0,
            "EXAM-HALL-05": 0.0,
            "CS-101": 0.0,
            "Room 401": 0.0,
        }
        self._init_sixdrepnet()

    def _init_sixdrepnet(self) -> None:
        try:
            from sixdrepnet import SixDRepNet
            self._sixd_model = SixDRepNet(gpu_id=-1)
            logger.info("Initialized SixDRepNet pretrained head pose estimator successfully.")
        except Exception as e:
            logger.warning("SixDRepNet could not be initialized: %s. Using SQPNP fallback.", e)
            self._sixd_model = None

    def set_board_calibration(self, classroom_id: str, angle_deg: float) -> None:
        """Configures board angle relative to camera (e.g. 0 = behind camera, 180 = opposite, 90 = right)."""
        self._board_calibrations[classroom_id] = float(angle_deg % 360)
        logger.info("Updated board calibration for '%s': %.1f deg", classroom_id, angle_deg)

    def get_board_calibration(self, classroom_id: str) -> float:
        return self._board_calibrations.get(classroom_id, self._board_calibrations.get("default", 0.0))

    def _get_tracker(self, track_id: str) -> HeadPoseTracker:
        if track_id not in self._trackers:
            self._trackers[track_id] = HeadPoseTracker(track_id=track_id)
        return self._trackers[track_id]

    def clear_track(self, track_id: str) -> None:
        self._trackers.pop(track_id, None)

    def clear_all_tracks(self) -> None:
        self._trackers.clear()

    def estimate_from_crop(
        self,
        crop_bgr: np.ndarray,
        track_id: str = "anon_001",
        classroom_id: str = "default",
        is_exam_mode: bool = False,
    ) -> SmoothedHeadPoseResult:
        """
        Estimates 6DoF head pose directly from an image crop using SixDRepNet.
        """
        h, w = crop_bgr.shape[:2]
        if min(h, w) < self.MIN_CROP_SIZE or self._sixd_model is None:
            # Fall back to neutral
            raw = HeadPoseResult(
                yaw=0.0, pitch=0.0, roll=0.0,
                direction="FORWARD", confidence=0.5,
                board_facing=True, face_crop_px=(w, h),
                inference_ms=0.0, provenance="NEUTRAL_FALLBACK"
            )
            tracker = self._get_tracker(track_id)
            return tracker.update(raw, board_angle_deg=self.get_board_calibration(classroom_id), is_exam_mode=is_exam_mode)

        t0 = time.perf_counter()
        try:
            pitch, yaw, roll = self._sixd_model.predict(crop_bgr)
            pitch_deg = float(pitch[0]) if hasattr(pitch, "__len__") else float(pitch)
            yaw_deg = float(yaw[0]) if hasattr(yaw, "__len__") else float(yaw)
            roll_deg = float(roll[0]) if hasattr(roll, "__len__") else float(roll)
            conf = 0.92
            prov = "SIXDREPNET_PRETRAINED"
        except Exception as e:
            logger.debug("SixDRepNet inference error: %s", e)
            pitch_deg, yaw_deg, roll_deg, conf = 0.0, 0.0, 0.0, 0.4
            prov = "PREDICTION_ERROR"

        dt_ms = (time.perf_counter() - t0) * 1000.0
        board_angle = self.get_board_calibration(classroom_id)

        raw = HeadPoseResult(
            yaw=round(yaw_deg, 1),
            pitch=round(pitch_deg, 1),
            roll=round(roll_deg, 1),
            direction="FORWARD",
            confidence=conf,
            board_facing=False,
            face_crop_px=(w, h),
            inference_ms=round(dt_ms, 2),
            provenance=prov,
        )
        tracker = self._get_tracker(track_id)
        return tracker.update(raw, board_angle_deg=board_angle, is_exam_mode=is_exam_mode)

    def estimate_from_landmarks(
        self,
        landmarks_5pt: np.ndarray,
        image_shape: Tuple[int, int],
        track_id: str = "anon_001",
        classroom_id: str = "default",
        is_exam_mode: bool = False,
    ) -> SmoothedHeadPoseResult:
        """Fast OpenCV SQPNP solver on 5 facial landmarks (< 0.2 ms on CPU)."""
        t0 = time.perf_counter()
        h, w = image_shape[:2]

        focal_length = float(w)
        center = (float(w) / 2.0, float(h) / 2.0)
        cam_matrix = np.array([
            [focal_length, 0.0, center[0]],
            [0.0, focal_length, center[1]],
            [0.0, 0.0, 1.0]
        ], dtype=np.float64)
        dist_coeffs = np.zeros((4, 1), dtype=np.float64)

        pts_2d = np.ascontiguousarray(landmarks_5pt, dtype=np.float64)

        try:
            success, rvec, tvec = cv2.solvePnP(
                MODEL_POINTS_5,
                pts_2d,
                cam_matrix,
                dist_coeffs,
                flags=cv2.SOLVEPNP_SQPNP,
            )
            if success:
                rmat, _ = cv2.Rodrigues(rvec)
                sy = np.sqrt(rmat[0, 0] ** 2 + rmat[1, 0] ** 2)
                pitch = float(np.degrees(np.arctan2(-rmat[2, 0], sy)))
                yaw = float(np.degrees(np.arctan2(rmat[2, 1], rmat[2, 2])))
                roll = float(np.degrees(np.arctan2(rmat[1, 0], rmat[0, 0])))
                conf = 0.90
            else:
                pitch, yaw, roll, conf = 0.0, 0.0, 0.0, 0.3
        except Exception:
            pitch, yaw, roll, conf = 0.0, 0.0, 0.0, 0.2

        dt_ms = (time.perf_counter() - t0) * 1000.0
        board_angle = self.get_board_calibration(classroom_id)

        raw = HeadPoseResult(
            yaw=round(yaw, 1),
            pitch=round(pitch, 1),
            roll=round(roll, 1),
            direction="FORWARD",
            confidence=conf,
            board_facing=False,
            face_crop_px=(w, h),
            inference_ms=round(dt_ms, 2),
            provenance="OPENCV_SQPNP_5PT",
        )
        tracker = self._get_tracker(track_id)
        return tracker.update(raw, board_angle_deg=board_angle, is_exam_mode=is_exam_mode)

    def estimate_from_pose_keypoints(
        self,
        keypoints: List[Any],
        image_shape: Tuple[int, int],
        track_id: str = "anon_001",
        classroom_id: str = "default",
        is_exam_mode: bool = False,
    ) -> SmoothedHeadPoseResult:
        """YOLO-pose 17-point skeletal keypoint orientation fallback."""
        t0 = time.perf_counter()
        h, w = image_shape[:2]

        kp_dict = {}
        for kp in keypoints:
            name = getattr(kp, "name", None) or kp.get("name")
            x = getattr(kp, "x", None) if hasattr(kp, "x") else kp.get("x", 0.0)
            y = getattr(kp, "y", None) if hasattr(kp, "y") else kp.get("y", 0.0)
            c = getattr(kp, "confidence", None) if hasattr(kp, "confidence") else kp.get("confidence", 0.0)
            if name:
                kp_dict[name] = (float(x), float(y), float(c))

        nose = kp_dict.get("nose", (0.0, 0.0, 0.0))
        le = kp_dict.get("left_eye", (0.0, 0.0, 0.0))
        re = kp_dict.get("right_eye", (0.0, 0.0, 0.0))
        lear = kp_dict.get("left_ear", (0.0, 0.0, 0.0))
        rear = kp_dict.get("right_ear", (0.0, 0.0, 0.0))

        # 1. Roll
        dx = le[0] - re[0]
        dy = le[1] - re[1]
        roll = float(np.degrees(np.arctan2(dy, dx))) if (dx != 0 and le[2] > 0.2 and re[2] > 0.2) else 0.0

        # 2. Yaw
        d_left = abs(le[0] - nose[0])
        d_right = abs(nose[0] - re[0])
        denom = d_left + d_right + 1e-5
        asym = (d_right - d_left) / denom
        yaw = float(np.clip(asym * 80.0, -85.0, 85.0))

        if rear[2] > 0.35 and lear[2] < 0.2:
            yaw = max(yaw, 45.0)
        elif lear[2] > 0.35 and rear[2] < 0.2:
            yaw = min(yaw, -45.0)

        # 3. Pitch
        eye_y = (le[1] + re[1]) / 2.0 if (le[2] > 0.2 and re[2] > 0.2) else nose[1]
        eye_dist = max(12.0, abs(le[0] - re[0]))
        vert_ratio = (nose[1] - eye_y) / eye_dist
        pitch = float(np.clip((vert_ratio - 0.65) * 55.0, -45.0, 45.0))

        dt_ms = (time.perf_counter() - t0) * 1000.0
        board_angle = self.get_board_calibration(classroom_id)

        raw = HeadPoseResult(
            yaw=round(yaw, 1),
            pitch=round(pitch, 1),
            roll=round(roll, 1),
            direction="FORWARD",
            confidence=round((nose[2] + le[2] + re[2]) / 3.0, 2),
            board_facing=False,
            face_crop_px=(w, h),
            inference_ms=round(dt_ms, 2),
            provenance="YOLO_POSE_17KP",
        )

        tracker = self._get_tracker(track_id)
        return tracker.update(raw, board_angle_deg=board_angle, is_exam_mode=is_exam_mode)


# Global Singleton
head_pose_service = HeadPoseService()
