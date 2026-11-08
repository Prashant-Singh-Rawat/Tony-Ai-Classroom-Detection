"""
backend/app/services/face/face_detection_service.py
===================================================
RetinaFace / SCRFD Face Detection Service with OpenCV YuNet Fallback.
Detects single or multiple faces, returns bounding boxes, detection confidences,
and 5-point facial landmarks (eyes, nose, mouth corners).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from backend.app.core.config import REPO_ROOT

logger = logging.getLogger(__name__)


class DetectedFace:
    def __init__(
        self,
        bbox: Tuple[float, float, float, float],  # x1, y1, x2, y2
        confidence: float,
        landmarks: Optional[np.ndarray] = None,   # shape (5, 2)
        detector_type: str = "RetinaFace",
    ) -> None:
        self.bbox = bbox
        self.confidence = float(confidence)
        self.landmarks = landmarks
        self.detector_type = detector_type

    @property
    def x1(self) -> float:
        return self.bbox[0]

    @property
    def y1(self) -> float:
        return self.bbox[1]

    @property
    def x2(self) -> float:
        return self.bbox[2]

    @property
    def y2(self) -> float:
        return self.bbox[3]

    @property
    def width(self) -> float:
        return max(0.0, self.x2 - self.x1)

    @property
    def height(self) -> float:
        return max(0.0, self.y2 - self.y1)


class FaceDetectionService:
    def __init__(self) -> None:
        self.retinaface_model = None
        self.yunet_detector = None
        self.backend_engine = "UNINITIALIZED"
        self._init_detectors()

    def _init_detectors(self) -> None:
        """Initializes RetinaFace SCRFD model with OpenCV YuNet fallback."""
        # 1. Try InsightFace SCRFD / RetinaFace
        try:
            from insightface.app import FaceAnalysis
            app = FaceAnalysis(name="buffalo_sc", providers=["CPUExecutionProvider"])
            app.prepare(ctx_id=0, det_size=(320, 320))
            if "detection" in app.models:
                self.retinaface_model = app.models["detection"]
                self.backend_engine = "RetinaFace (SCRFD 500M ONNX)"
                logger.info("Initialized RetinaFace detection model successfully.")
                return
        except Exception as e:
            logger.warning("Could not initialize InsightFace RetinaFace: %s. Falling back to YuNet.", e)

        # 2. Fallback to OpenCV YuNet
        yunet_path = REPO_ROOT / "models" / "face_recognition" / "face_detection_yunet_2023mar.onnx"
        if yunet_path.exists():
            try:
                self.yunet_detector = cv2.FaceDetectorYN.create(
                    model=str(yunet_path),
                    config="",
                    input_size=(320, 320),
                    score_threshold=0.35,
                    nms_threshold=0.30,
                    top_k=5000,
                )
                self.backend_engine = "YuNet (OpenCV DNN Fallback)"
                logger.info("Initialized YuNet fallback face detector.")
            except Exception as e:
                logger.error("Failed to initialize YuNet detector: %s", e)

    def detect_faces(
        self,
        img_bgr: np.ndarray,
        min_score: float = 0.35,
    ) -> List[DetectedFace]:
        """
        Detects all faces in the given image.
        Returns a list of DetectedFace objects sorted by confidence (descending).
        """
        if img_bgr is None or img_bgr.size == 0:
            return []

        h, w = img_bgr.shape[:2]
        results: List[DetectedFace] = []

        # 1. Primary: RetinaFace SCRFD
        if self.retinaface_model is not None:
            try:
                bboxes, kpss = self.retinaface_model.detect(img_bgr, max_num=0, metric="default")
                if bboxes is not None and len(bboxes) > 0:
                    for i in range(len(bboxes)):
                        box = bboxes[i]
                        score = float(box[4]) if len(box) >= 5 else 1.0
                        if score >= min_score:
                            x1, y1, x2, y2 = float(box[0]), float(box[1]), float(box[2]), float(box[3])
                            # Clamp to bounds
                            x1, y1 = max(0.0, x1), max(0.0, y1)
                            x2, y2 = min(float(w), x2), min(float(h), y2)
                            kps = kpss[i] if (kpss is not None and len(kpss) > i) else None
                            results.append(
                                DetectedFace(
                                    bbox=(x1, y1, x2, y2),
                                    confidence=score,
                                    landmarks=kps,
                                    detector_type="RetinaFace",
                                )
                            )
                    results.sort(key=lambda f: f.confidence, reverse=True)
                    return results
            except Exception as e:
                logger.debug("RetinaFace detection error: %s", e)

        # 2. Fallback: OpenCV YuNet
        if self.yunet_detector is not None:
            try:
                self.yunet_detector.setInputSize((w, h))
                self.yunet_detector.setScoreThreshold(min_score)
                _, raw_faces = self.yunet_detector.detect(img_bgr)
                if raw_faces is not None and len(raw_faces) > 0:
                    for f in raw_faces:
                        score = float(f[-1])
                        if score >= min_score:
                            x, y, bw, bh = float(f[0]), float(f[1]), float(f[2]), float(f[3])
                            x1 = max(0.0, x)
                            y1 = max(0.0, y)
                            x2 = min(float(w), x + bw)
                            y2 = min(float(h), y + bh)
                            # YuNet provides 5 landmarks in columns 4-13
                            kps = np.array(
                                [
                                    [f[4], f[5]],    # Right eye
                                    [f[6], f[7]],    # Left eye
                                    [f[8], f[9]],    # Nose tip
                                    [f[10], f[11]],  # Right mouth corner
                                    [f[12], f[13]],  # Left mouth corner
                                ],
                                dtype=np.float32,
                            )
                            results.append(
                                DetectedFace(
                                    bbox=(x1, y1, x2, y2),
                                    confidence=score,
                                    landmarks=kps,
                                    detector_type="YuNet",
                                )
                            )
                    results.sort(key=lambda f: f.confidence, reverse=True)
                    return self._nms_deduplicate(results)
            except Exception as e:
                logger.debug("YuNet detection error: %s", e)

        return self._nms_deduplicate(results)

    @staticmethod
    def _nms_deduplicate(faces: List[DetectedFace], iou_thresh: float = 0.35) -> List[DetectedFace]:
        if len(faces) <= 1:
            return faces
        faces = sorted(faces, key=lambda f: f.confidence, reverse=True)
        kept = []
        for f in faces:
            overlap = False
            for k in kept:
                ix1 = max(f.x1, k.x1)
                iy1 = max(f.y1, k.y1)
                ix2 = min(f.x2, k.x2)
                iy2 = min(f.y2, k.y2)
                iw = max(0.0, ix2 - ix1)
                ih = max(0.0, iy2 - iy1)
                inter = iw * ih
                area_f = f.width * f.height
                area_k = k.width * k.height
                min_area = min(area_f, area_k)
                if min_area > 0 and (inter / min_area) > iou_thresh:
                    overlap = True
                    break
            if not overlap:
                kept.append(f)
        return kept


face_detection_service = FaceDetectionService()

