"""
backend/app/services/tracking/bytetrack.py — ByteTrack Multi-Object Tracker
=============================================================================
Implements the ByteTrack algorithm (Zhang et al., 2022) for robust multi-person
tracking in classroom environments. Key innovations:
  1. Kalman filter state prediction per track.
  2. High-confidence detection primary association (IoU + Hungarian matching).
  3. Low-confidence detection secondary association (IoU only, lost tracks).
  4. Track lifecycle: Tentative → Confirmed → Lost → Removed.

Privacy: All track IDs are anonymous (anon_001, anon_002...).
         No identity inference or biometric data stored.

Dependencies: lap (Hungarian matching), numpy
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

try:
    import lap
    _LAP_AVAILABLE = True
except ImportError:
    _LAP_AVAILABLE = False


# ---------------------------------------------------------------------------
# Kalman Filter for 2D bounding-box tracking
# State: [cx, cy, s, r, dcx, dcy, ds]  where s=area, r=aspect ratio
# ---------------------------------------------------------------------------

class KalmanBoxTracker:
    """
    Kalman filter tracker for a single bounding box.
    State: [cx, cy, s, r, v_cx, v_cy, v_s]
    Observation: [cx, cy, s, r]
    """

    count: int = 0  # class-level counter for unique IDs

    def __init__(self, bbox: np.ndarray) -> None:
        """
        Args:
            bbox: [x1, y1, x2, y2] bounding box.
        """
        KalmanBoxTracker.count += 1
        self.id: int = KalmanBoxTracker.count

        # Convert bbox to measurement
        z = self._bbox_to_z(bbox)

        # State transition matrix F (constant velocity model)
        self.F = np.array([
            [1, 0, 0, 0, 1, 0, 0],
            [0, 1, 0, 0, 0, 1, 0],
            [0, 0, 1, 0, 0, 0, 1],
            [0, 0, 0, 1, 0, 0, 0],
            [0, 0, 0, 0, 1, 0, 0],
            [0, 0, 0, 0, 0, 1, 0],
            [0, 0, 0, 0, 0, 0, 1],
        ], dtype=float)

        # Observation matrix H
        self.H = np.array([
            [1, 0, 0, 0, 0, 0, 0],
            [0, 1, 0, 0, 0, 0, 0],
            [0, 0, 1, 0, 0, 0, 0],
            [0, 0, 0, 1, 0, 0, 0],
        ], dtype=float)

        # Process noise Q
        self.Q = np.eye(7, dtype=float) * 1e-2
        self.Q[4:, 4:] *= 10.0  # higher noise for velocity

        # Measurement noise R
        self.R = np.eye(4, dtype=float)
        self.R[2:, 2:] *= 10.0  # higher uncertainty for size

        # Covariance P
        self.P = np.eye(7, dtype=float)
        self.P[4:, 4:] *= 1000.0  # high uncertainty in velocity initially

        # State vector x
        self.x = np.zeros((7, 1), dtype=float)
        self.x[:4] = z.reshape(4, 1)

        self.time_since_update: int = 0
        self.hit_streak: int = 0
        self.age: int = 0
        self.conf: float = 1.0

    @staticmethod
    def _bbox_to_z(bbox: np.ndarray) -> np.ndarray:
        """Convert [x1,y1,x2,y2] → [cx, cy, s, r]."""
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        cx = bbox[0] + w / 2.0
        cy = bbox[1] + h / 2.0
        s = w * h  # area
        r = w / float(h + 1e-6)  # aspect ratio
        return np.array([cx, cy, s, r], dtype=float)

    @staticmethod
    def _z_to_bbox(z: np.ndarray) -> np.ndarray:
        """Convert [cx, cy, s, r] → [x1, y1, x2, y2]."""
        cx, cy, s, r = z.flatten()[:4]
        w = np.sqrt(max(s * r, 0.0))
        h = s / (w + 1e-6)
        return np.array([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2])

    def predict(self) -> np.ndarray:
        """Advance state by one step, return predicted [x1,y1,x2,y2]."""
        if self.x[6] + self.x[2] <= 0:
            self.x[6] = 0.0

        self.x = self.F @ self.x
        self.P = self.F @ self.P @ self.F.T + self.Q
        self.age += 1
        if self.time_since_update > 0:
            self.hit_streak = 0
        self.time_since_update += 1

        return self._z_to_bbox(self.x[:4])

    def update(self, bbox: np.ndarray, conf: float = 1.0) -> None:
        """Correct state with a new detection."""
        self.conf = conf
        self.time_since_update = 0
        self.hit_streak += 1
        z = self._bbox_to_z(bbox).reshape(4, 1)
        y = z - self.H @ self.x
        S = self.H @ self.P @ self.H.T + self.R
        K = self.P @ self.H.T @ np.linalg.inv(S)
        self.x = self.x + K @ y
        self.P = (np.eye(7) - K @ self.H) @ self.P

    def get_state(self) -> np.ndarray:
        """Return current bbox [x1,y1,x2,y2]."""
        return self._z_to_bbox(self.x[:4])


# ---------------------------------------------------------------------------
# IoU utilities
# ---------------------------------------------------------------------------

def iou_batch(boxes_a: np.ndarray, boxes_b: np.ndarray) -> np.ndarray:
    """Compute IoU matrix between two sets of boxes [N,4] and [M,4]."""
    if boxes_a.size == 0 or boxes_b.size == 0:
        return np.zeros((len(boxes_a), len(boxes_b)), dtype=float)

    ax1, ay1, ax2, ay2 = boxes_a[:, 0], boxes_a[:, 1], boxes_a[:, 2], boxes_a[:, 3]
    bx1, by1, bx2, by2 = boxes_b[:, 0], boxes_b[:, 1], boxes_b[:, 2], boxes_b[:, 3]

    ix1 = np.maximum(ax1[:, None], bx1[None, :])
    iy1 = np.maximum(ay1[:, None], by1[None, :])
    ix2 = np.minimum(ax2[:, None], bx2[None, :])
    iy2 = np.minimum(ay2[:, None], by2[None, :])

    inter_w = np.maximum(0.0, ix2 - ix1)
    inter_h = np.maximum(0.0, iy2 - iy1)
    inter_area = inter_w * inter_h

    area_a = (ax2 - ax1) * (ay2 - ay1)
    area_b = (bx2 - bx1) * (by2 - by1)
    union_area = area_a[:, None] + area_b[None, :] - inter_area

    return inter_area / (union_area + 1e-6)


def _linear_assignment(cost_matrix: np.ndarray) -> np.ndarray:
    """Hungarian matching using lap if available, else greedy."""
    if _LAP_AVAILABLE:
        _, row_ind, col_ind = lap.lapjv(cost_matrix, extend_cost=True)
        matches = np.array([[r, col_ind[r]] for r in range(len(row_ind)) if col_ind[r] >= 0])
        return matches
    else:
        matched = []
        cost = cost_matrix.copy()
        while cost.size > 0 and cost.min() < 1.0:
            r, c = np.unravel_index(cost.argmin(), cost.shape)
            matched.append([r, c])
            cost[r, :] = 1.0
            cost[:, c] = 1.0
        return np.array(matched) if matched else np.empty((0, 2), dtype=int)


# ---------------------------------------------------------------------------
# Track states
# ---------------------------------------------------------------------------

class TrackState(Enum):
    TENTATIVE = 1
    CONFIRMED = 2
    LOST = 3


# ---------------------------------------------------------------------------
# ByteTracker
# ---------------------------------------------------------------------------

class ByteTracker:
    """
    ByteTrack multi-object tracker.

    Args:
        track_thresh: High-confidence detection threshold (default 0.5).
        low_thresh: Low-confidence detection threshold for 2nd stage (default 0.1).
        match_thresh: Max IoU cost threshold for successful match (default 0.8).
        min_hits: Frames a track must be confirmed before reporting (default 3).
        max_age: Frames a lost track is kept before removal (default 30).
    """

    def __init__(
        self,
        track_thresh: float = 0.5,
        low_thresh: float = 0.1,
        match_thresh: float = 0.8,
        min_hits: int = 3,
        max_age: int = 30,
    ) -> None:
        self.track_thresh = track_thresh
        self.low_thresh = low_thresh
        self.match_thresh = match_thresh
        self.min_hits = min_hits
        self.max_age = max_age
        self.frame_count: int = 0
        self._tracks: List[KalmanBoxTracker] = []
        self._track_id_to_anon: Dict[int, str] = {}
        self._anon_counter: int = 0
        KalmanBoxTracker.count = 0

    def _get_anon_id(self, track_id: int) -> str:
        if track_id not in self._track_id_to_anon:
            self._anon_counter += 1
            self._track_id_to_anon[track_id] = f"anon_{self._anon_counter:03d}"
        return self._track_id_to_anon[track_id]

    def update(
        self,
        detections: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Update tracker with new frame detections.
        """
        self.frame_count += 1

        # 1. Separate high and low confidence detections
        high_dets = [d for d in detections if d.get("conf", 1.0) >= self.track_thresh]
        low_dets = [d for d in detections if self.low_thresh <= d.get("conf", 1.0) < self.track_thresh]

        high_boxes = np.array([d["bbox"] for d in high_dets]) if high_dets else np.empty((0, 4))
        low_boxes = np.array([d["bbox"] for d in low_dets]) if low_dets else np.empty((0, 4))

        # 2. Predict all existing tracks
        predicted_boxes = []
        for t in self._tracks:
            predicted_boxes.append(t.predict())

        pred_arr = np.array(predicted_boxes) if predicted_boxes else np.empty((0, 4))

        # 3. Stage 1: Match high-confidence detections with all tracks
        unmatched_high = list(range(len(high_dets)))
        unmatched_tracks_1 = list(range(len(self._tracks)))

        if len(self._tracks) > 0 and len(high_dets) > 0:
            iou = iou_batch(pred_arr, high_boxes)
            cost = 1 - iou
            matches_1 = _linear_assignment(cost)

            matched_track_ids = set()
            matched_det_ids = set()
            for m in matches_1:
                t_idx, d_idx = int(m[0]), int(m[1])
                if iou[t_idx, d_idx] < (1 - self.match_thresh):
                    continue
                self._tracks[t_idx].update(high_boxes[d_idx], high_dets[d_idx].get("conf", 1.0))
                matched_track_ids.add(t_idx)
                matched_det_ids.add(d_idx)

            unmatched_high = [i for i in range(len(high_dets)) if i not in matched_det_ids]
            unmatched_tracks_1 = [i for i in range(len(self._tracks)) if i not in matched_track_ids]

        # 4. Stage 2: Match low-confidence detections with LOST tracks
        lost_track_indices = [i for i in unmatched_tracks_1 if self._tracks[i].time_since_update > 1]

        if len(lost_track_indices) > 0 and len(low_dets) > 0:
            lost_pred = pred_arr[lost_track_indices]
            iou2 = iou_batch(lost_pred, low_boxes)
            cost2 = 1 - iou2
            matches_2 = _linear_assignment(cost2)

            matched_lost_ids = set()
            for m in matches_2:
                lt_idx, ld_idx = int(m[0]), int(m[1])
                t_idx = lost_track_indices[lt_idx]
                if iou2[lt_idx, ld_idx] < (1 - self.match_thresh):
                    continue
                self._tracks[t_idx].update(low_boxes[ld_idx], low_dets[ld_idx].get("conf", 1.0))
                matched_lost_ids.add(lt_idx)

        # 5. Create new tracks for unmatched high-confidence detections
        for d_idx in unmatched_high:
            new_tracker = KalmanBoxTracker(high_boxes[d_idx])
            new_tracker.conf = high_dets[d_idx].get("conf", 1.0)
            self._tracks.append(new_tracker)

        # 6. Remove old lost tracks
        self._tracks = [
            t for t in self._tracks
            if t.time_since_update <= self.max_age
        ]

        # 7. Build output
        output = []
        for t in self._tracks:
            state_str = (
                "TENTATIVE" if t.hit_streak < self.min_hits
                else ("LOST" if t.time_since_update > 1 else "CONFIRMED")
            )
            bbox = t.get_state().tolist()
            output.append({
                "track_id": t.id,
                "anon_id": self._get_anon_id(t.id),
                "bbox": [max(0.0, float(v)) for v in bbox],
                "conf": round(float(t.conf), 3),
                "age": t.age,
                "hit_streak": t.hit_streak,
                "state": state_str,
                "time_since_update": t.time_since_update,
            })

        return output

    def reset(self) -> None:
        """Reset tracker state."""
        self._tracks.clear()
        self._track_id_to_anon.clear()
        self._anon_counter = 0
        self.frame_count = 0
        KalmanBoxTracker.count = 0


# Module-level singleton
byte_tracker = ByteTracker()

