"""
backend/app/services/ocr/paddle_ocr_service.py — PaddleOCR Integration
=======================================================================
Fast, accurate OCR engine for classroom lecture frames.
Processes PPT slides, whiteboard content, and printed text.

IMPORTANT: EasyOCR is preserved and remains the active default.
This service is a parallel implementation — switch only after testing.

Install:
    python -m pip install paddleocr paddlepaddle

Usage:
    from backend.app.services.ocr.paddle_ocr_service import paddle_ocr_service
    result = paddle_ocr_service.extract_text(image_bytes)
"""

from __future__ import annotations

import io
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image


class PaddleOcrService:
    """
    PaddleOCR-based text extraction for lecture frame content.
    Operates on classroom images containing:
    - Projected PPT slides
    - Whiteboard / blackboard text
    - Printed notices and labels
    """

    def __init__(self) -> None:
        self._reader = None
        self._available: Optional[bool] = None

    def is_available(self) -> bool:
        """Returns True if paddleocr is installed."""
        if self._available is None:
            try:
                import paddleocr  # noqa: F401
                self._available = True
            except ImportError:
                self._available = False
        return self._available

    def _get_reader(self):
        """Lazy load PaddleOCR reader."""
        if self._reader is None:
            if not self.is_available():
                raise RuntimeError(
                    "paddleocr not installed. Run: python -m pip install paddleocr paddlepaddle"
                )
            from paddleocr import PaddleOCR
            self._reader = PaddleOCR(
                use_angle_cls=True,
                lang="en",
                use_gpu=False,
                show_log=False,
            )
        return self._reader

    def extract_text(
        self,
        image_input: bytes | np.ndarray,
        min_confidence: float = 0.5,
    ) -> Dict[str, Any]:
        """
        Extract text from an image using PaddleOCR.
        """
        if not self.is_available():
            return {
                "text_lines": [],
                "full_text": "",
                "avg_confidence": 0.0,
                "engine": "PaddleOCR",
                "error": "paddleocr not installed",
                "inference_ms": 0.0,
                "provenance": "UNAVAILABLE",
            }

        t0 = time.perf_counter()

        if isinstance(image_input, bytes):
            pil_img = Image.open(io.BytesIO(image_input)).convert("RGB")
            img_array = np.array(pil_img)
        elif isinstance(image_input, np.ndarray):
            import cv2
            img_array = cv2.cvtColor(image_input, cv2.COLOR_BGR2RGB)
        else:
            raise TypeError(f"Unsupported image type: {type(image_input)}")

        try:
            reader = self._get_reader()
            results = reader.ocr(img_array, cls=True)
        except Exception as exc:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return {
                "text_lines": [],
                "full_text": "",
                "avg_confidence": 0.0,
                "engine": "PaddleOCR",
                "error": str(exc),
                "inference_ms": round(elapsed, 2),
                "provenance": "PRETRAINED MODEL / REAL_PROCESSING",
            }

        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        text_lines = []
        confidences = []

        if results and results[0]:
            for line in results[0]:
                bbox_points, (text, conf) = line
                if conf < min_confidence:
                    continue
                pts = np.array(bbox_points)
                x1, y1 = int(pts[:, 0].min()), int(pts[:, 1].min())
                x2, y2 = int(pts[:, 0].max()), int(pts[:, 1].max())
                text_lines.append({
                    "text": text,
                    "confidence": round(float(conf), 4),
                    "bbox": [x1, y1, x2, y2],
                })
                confidences.append(float(conf))

        full_text = " ".join(item["text"] for item in text_lines)
        avg_conf = round(sum(confidences) / len(confidences), 4) if confidences else 0.0

        return {
            "text_lines": text_lines,
            "full_text": full_text,
            "avg_confidence": avg_conf,
            "line_count": len(text_lines),
            "engine": "PaddleOCR",
            "inference_ms": round(elapsed_ms, 2),
            "provenance": "PRETRAINED MODEL / REAL_PROCESSING",
        }

    def get_status_info(self) -> Dict[str, Any]:
        return {
            "module": "ocr",
            "engine": "PaddleOCR",
            "available": self.is_available(),
            "status": "READY" if self.is_available() else "NOT_INSTALLED",
            "note": "EasyOCR remains the active default. Switch after testing.",
            "install_cmd": "python -m pip install paddleocr paddlepaddle",
            "provenance": "PRETRAINED MODEL",
        }


# Module-level singleton
paddle_ocr_service = PaddleOcrService()

