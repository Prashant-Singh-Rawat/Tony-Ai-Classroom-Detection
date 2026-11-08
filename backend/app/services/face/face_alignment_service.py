"""
backend/app/services/face/face_alignment_service.py
===================================================
Facial Alignment Service using 5-Point Similarity Transformation.
Transforms arbitrary face poses into canonical 112x112 ArcFace alignment space
using OpenCV similarity transform (rotation, translation, scale).
"""

from __future__ import annotations

from typing import Optional, Tuple
import cv2
import numpy as np


# Standard Canonical 5-point Landmark Coordinates for ArcFace (112x112 crop)
# Order: Left Eye, Right Eye, Nose Tip, Left Mouth Corner, Right Mouth Corner
ARCFACE_CANONICAL_5PTS = np.array(
    [
        [38.2946, 51.6963],   # Left eye center
        [73.5318, 51.5014],   # Right eye center
        [56.0252, 71.7366],   # Nose tip
        [41.5493, 92.3655],   # Left mouth corner
        [70.7299, 92.2041],   # Right mouth corner
    ],
    dtype=np.float32,
)


class FaceAlignmentService:
    def __init__(self, target_size: Tuple[int, int] = (112, 112)) -> None:
        self.target_size = target_size
        self.canonical_pts = ARCFACE_CANONICAL_5PTS.copy()
        if target_size != (112, 112):
            scale_x = target_size[0] / 112.0
            scale_y = target_size[1] / 112.0
            self.canonical_pts[:, 0] *= scale_x
            self.canonical_pts[:, 1] *= scale_y

    def align_face_5pts(
        self,
        img_bgr: np.ndarray,
        landmarks: np.ndarray,
    ) -> Optional[np.ndarray]:
        """
        Aligns and crops a face image using 5 facial landmarks via OpenCV estimateAffinePartial2D.
        Produces standardized (112, 112) BGR crop with eyes leveled and centered.
        """
        if img_bgr is None or landmarks is None or len(landmarks) < 5:
            return None

        src_pts = np.array(landmarks[:5], dtype=np.float32)
        dst_pts = self.canonical_pts

        # Compute partial affine matrix (similarity transform: scale + rotation + translation)
        # Compatible with OpenCV 4.x / 5.x
        try:
            M, inliers = cv2.estimateAffinePartial2D(src_pts, dst_pts, method=cv2.LMEDS)
            if M is None:
                # Fallback to least squares
                M, _ = cv2.estimateAffinePartial2D(src_pts, dst_pts)
            if M is None:
                return None

            aligned_crop = cv2.warpAffine(
                img_bgr,
                M,
                self.target_size,
                borderValue=0.0,
                flags=cv2.INTER_LINEAR,
            )
            return aligned_crop
        except Exception:
            return None


face_alignment_service = FaceAlignmentService()

