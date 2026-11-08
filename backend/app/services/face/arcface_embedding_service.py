"""
backend/app/services/face/arcface_embedding_service.py
======================================================
ArcFace Deep Embedding Extraction Service.
Generates 512-dimensional L2-normalized feature embeddings from aligned face crops
using pretrained ArcFace (w600k_mbf / MobileFaceNet) ONNX model directly via ONNX Runtime,
with OpenCV SFace fallback.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np

from backend.app.core.config import REPO_ROOT

logger = logging.getLogger(__name__)


class ArcFaceEmbeddingService:
    def __init__(self) -> None:
        self.arcface_session = None
        self.input_name = None
        self.sface_recognizer = None
        self.model_name = "ArcFace (w600k_mbf 512-d L2)"
        self.embedding_dim = 512
        self._init_models()

    def _init_models(self) -> None:
        """Initializes ArcFace direct ONNX model with SFace fallback."""
        # 1. Primary: Direct ArcFace ONNX model (w600k_mbf.onnx)
        arcface_path = REPO_ROOT / "models" / "face_recognition" / "w600k_mbf.onnx"
        if arcface_path.exists():
            try:
                import onnxruntime as ort

                # Fast and rock-solid on CPU (~3ms latency, zero VRAM contention with YOLO)
                self.arcface_session = ort.InferenceSession(
                    str(arcface_path),
                    providers=["CPUExecutionProvider"],
                )
                self.input_name = self.arcface_session.get_inputs()[0].name
                self.model_name = "ArcFace_v2_512d"
                self.embedding_dim = 512
                logger.info("Initialized ArcFace ONNX embedding model (w600k_mbf 512-d) via ONNX Runtime.")
                return
            except Exception as e:
                logger.warning("Could not initialize ArcFace ONNX session: %s. Trying SFace fallback.", e)

        # 2. Secondary: InsightFace library if available
        try:
            from insightface.app import FaceAnalysis

            app = FaceAnalysis(name="buffalo_sc", providers=["CPUExecutionProvider"])
            app.prepare(ctx_id=0, det_size=(320, 320))
            if "recognition" in app.models:
                self.arcface_model = app.models["recognition"]
                self.model_name = "ArcFace_v2_512d"
                self.embedding_dim = 512
                logger.info("Initialized InsightFace ArcFace model (512-d) successfully.")
                return
        except Exception:
            pass

        # 3. Fallback: OpenCV SFace (128-d)
        sface_path = REPO_ROOT / "models" / "face_recognition" / "face_recognition_sface_2021dec.onnx"
        if sface_path.exists():
            try:
                self.sface_recognizer = cv2.FaceRecognizerSF.create(
                    model=str(sface_path),
                    config="",
                )
                self.model_name = "SFace_v1_128d"
                self.embedding_dim = 128
                logger.info("Initialized SFace fallback recognizer (128-d).")
            except Exception as e:
                logger.error("Failed to initialize SFace recognizer: %s", e)

    def compute_embedding(
        self,
        aligned_bgr: np.ndarray,
    ) -> Optional[np.ndarray]:
        """
        Computes a normalized 512-d (or 128-d fallback) feature vector from aligned face crop.
        Guarantees L2-normalization: ||v|| = 1.0.
        """
        if aligned_bgr is None or aligned_bgr.size == 0:
            return None

        # Standard canonical ArcFace input size
        if aligned_bgr.shape[:2] != (112, 112):
            aligned_bgr = cv2.resize(aligned_bgr, (112, 112))

        # 1. Primary: Direct ArcFace ONNX Runtime (MobileFaceNet 512-d)
        if self.arcface_session is not None and self.input_name is not None:
            try:
                rgb = cv2.cvtColor(aligned_bgr, cv2.COLOR_BGR2RGB)
                blob = (rgb.astype(np.float32) - 127.5) / 127.5
                blob = np.transpose(blob, (2, 0, 1))
                blob = np.expand_dims(blob, axis=0)

                out = self.arcface_session.run(None, {self.input_name: blob})[0]
                feat = out.flatten().astype(np.float32)
                norm = float(np.linalg.norm(feat))
                if norm > 1e-6:
                    return feat / norm
                return feat
            except Exception as e:
                logger.debug("ArcFace ONNX embedding error: %s", e)

        # 2. Fallback: SFace (128-d)
        if self.sface_recognizer is not None:
            try:
                feat = self.sface_recognizer.feature(aligned_bgr)
                if feat is not None:
                    feat = feat.flatten().astype(np.float32)
                    norm = float(np.linalg.norm(feat))
                    if norm > 1e-6:
                        return feat / norm
                    return feat
            except Exception as e:
                logger.debug("SFace feature error: %s", e)

        return None


arcface_embedding_service = ArcFaceEmbeddingService()
