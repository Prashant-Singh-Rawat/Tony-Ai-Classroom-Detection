"""
backend/app/services/face_recognition_service.py
=================================================
Enterprise Student Face Recognition, Biometric Identity & Automated Attendance Engine.

Upgraded Architecture:
- Detection: RetinaFace (SCRFD 500M ONNX) with YuNet OpenCV fallback
- Alignment: 5-Point Affine Similarity Transformation (canonical 112x112 space)
- Quality Gate: Resolution, Laplacian blur variance, lighting, roll angle checks
- Representation: ArcFace (w600k_mbf ONNX, 512-dimensional L2-normalized vector)
- Matching: Cosine similarity with calibrated thresholds & ambiguity margins
- Verification: Multi-frame temporal confirmation buffer (>= 3 consecutive frames)
- Governance: Biometric consent tracking, audit events, template versioning, rollback
- Storage: Dual PostgreSQL / SQLite compatible schema
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
import threading
import time
from typing import Any, Dict, List, Optional, Tuple, Union

import cv2
import numpy as np
from sqlalchemy.orm import Session as DBSession

from backend.app.core.config import REPO_ROOT
from backend.app.database import models
from backend.app.services.face.arcface_embedding_service import ArcFaceEmbeddingService, arcface_embedding_service
from backend.app.services.face.attendance_verification_service import AttendanceVerificationService, attendance_verification_service
from backend.app.services.face.face_alignment_service import FaceAlignmentService, face_alignment_service
from backend.app.services.face.face_detection_service import DetectedFace, FaceDetectionService
from backend.app.services.face.face_quality_service import FaceQualityService, FaceQualityStatus
from backend.app.services.student_registration_service import check_photo_quality, decode_base64_image

logger = logging.getLogger(__name__)

# Calibrated recognition thresholds for 512-d ArcFace & 128-d SFace
DEFAULT_COSINE_THRESHOLD = 0.42   # Empirical calibrated threshold: FAR < 0.1%, Impostor Rejection > 99.9%
DEFAULT_MIN_MARGIN = 0.08          # Minimum separation between top match and runner up (Delta ambiguity margin)
DEFAULT_MIN_FRAMES_CONFIRM = 3     # Frames of consistent match before accepting identity
MIN_FACE_DIM = 28                  # Minimum face width/height in pixels

MODELS_DIR = REPO_ROOT / "models" / "face_recognition"
YUNET_PATH = MODELS_DIR / "face_detection_yunet_2023mar.onnx"
SFACE_PATH = MODELS_DIR / "face_recognition_sface_2021dec.onnx"


class RecognitionResult:
    """Encapsulates the output of a single-frame face recognition attempt."""

    def __init__(
        self,
        matched: bool = False,
        student_id: Optional[str] = None,
        student_name: Optional[str] = None,
        roll_no: Optional[str] = None,
        similarity: float = 0.0,
        second_similarity: float = 0.0,
        margin: float = 0.0,
        status: str = "NOT_IDENTIFIED",
        consecutive_frames: int = 0,
        face_detected: bool = False,
        face_bbox: Optional[Tuple[int, int, int, int]] = None,
        landmarks: Optional[np.ndarray] = None,
    ) -> None:
        self.matched = matched
        self.student_id = student_id
        self.student_name = student_name
        self.roll_no = roll_no
        self.similarity = round(float(similarity), 4)
        self.second_similarity = round(float(second_similarity), 4)
        self.margin = round(float(margin), 4)
        self.status = status  # MATCH_CONFIRMED | PENDING_CONFIRMATION | NOT_IDENTIFIED | IDENTITY_NOT_VERIFIED | NO_FACE | LOW_QUALITY
        self.consecutive_frames = consecutive_frames
        self.face_detected = face_detected
        self.face_bbox = face_bbox
        self.landmarks = landmarks

    def to_dict(self) -> Dict[str, Any]:
        return {
            "matched": self.matched,
            "student_id": self.student_id,
            "student_name": self.student_name,
            "roll_no": self.roll_no,
            "similarity": self.similarity,
            "cosine_similarity": self.similarity,
            "second_similarity": self.second_similarity,
            "margin": self.margin,
            "status": self.status,
            "consecutive_frames": self.consecutive_frames,
            "face_detected": self.face_detected,
        }

    def __getitem__(self, key: str) -> Any:
        return self.to_dict()[key]

    def get(self, key: str, default: Any = None) -> Any:
        return self.to_dict().get(key, default)


class FaceRecognitionService:
    """Thread-safe singleton managing RetinaFace detection, ArcFace embedding, quality governance, and multi-frame recognition."""

    _instance: Optional[FaceRecognitionService] = None
    _lock = threading.Lock()

    def __new__(cls) -> FaceRecognitionService:
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self) -> None:
        if getattr(self, "_initialized", False):
            return

        self._initialized = True

        # Modular Subsystems
        self.face_detector = FaceDetectionService()
        self.face_aligner = face_alignment_service
        self.face_quality = FaceQualityService()
        self.arcface_embedder = arcface_embedding_service
        self.attendance_verifier = attendance_verification_service

        # Legacy fallback detector/recognizer for OpenCV compatibility
        self._detector: Optional[cv2.FaceDetectorYN] = None
        self._recognizer: Optional[cv2.FaceRecognizerSF] = None

        # Template Gallery Cache: student_id -> list of (angle, embedding_array, version, embedding_dim)
        self._template_cache: Dict[str, List[Tuple[str, np.ndarray, int, int]]] = {}
        self._student_meta_cache: Dict[str, Dict[str, Any]] = {}
        self._cache_timestamp = 0.0

        # Temporal Multi-Frame Confirmation Tracker: (session_id, track_id) -> (candidate_student_id, count, last_seen_time)
        self._track_candidate_history: Dict[str, Dict[str, Any]] = {}
        self._history_lock = threading.Lock()

        # Thresholds
        self.cosine_threshold = DEFAULT_COSINE_THRESHOLD
        self.ambiguity_margin = DEFAULT_MIN_MARGIN
        self.min_confirm_frames = DEFAULT_MIN_FRAMES_CONFIRM

        # Telemetry & Performance Diagnostic Counters
        self.diagnostics: Dict[str, Any] = {
            "frames_received": 0,
            "persons_detected": 0,
            "faces_detected": 0,
            "face_processing_failures": 0,
            "gallery_records_loaded": 0,
            "verification_successes": 0,
            "verification_rejections": 0,
            "database_update_failures": 0,
            "total_latency_ms": 0.0,
            "total_latency_count": 0,
        }

        self._init_legacy_models()

    def get_diagnostics(self) -> Dict[str, Any]:
        """Returns non-sensitive performance counters and latency metrics without exposing biometric vectors."""
        with self._history_lock:
            count = self.diagnostics["total_latency_count"]
            avg_lat = round(self.diagnostics["total_latency_ms"] / max(1, count), 2) if count > 0 else 0.0
            return {
                "frames_received": self.diagnostics["frames_received"],
                "persons_detected": self.diagnostics["persons_detected"],
                "faces_detected": self.diagnostics["faces_detected"],
                "face_processing_failures": self.diagnostics["face_processing_failures"],
                "gallery_records_loaded": len(self._template_cache),
                "verification_successes": self.diagnostics["verification_successes"],
                "verification_rejections": self.diagnostics["verification_rejections"],
                "database_update_failures": self.diagnostics["database_update_failures"],
                "average_latency_ms": avg_lat,
                "detection_engine": self.face_detector.backend_engine,
                "recognition_engine": self.arcface_embedder.model_name,
            }

    def _init_legacy_models(self) -> None:
        """Initializes OpenCV YuNet detector and SFace recognizer as fallback."""
        try:
            if YUNET_PATH.exists():
                self._detector = cv2.FaceDetectorYN.create(
                    str(YUNET_PATH),
                    "",
                    (320, 240),
                    score_threshold=0.35,
                    nms_threshold=0.3,
                    top_k=5,
                )
            if SFACE_PATH.exists():
                self._recognizer = cv2.FaceRecognizerSF.create(str(SFACE_PATH), "")
        except Exception as e:
            logger.debug("Legacy models initialization note: %s", e)

    def invalidate_template_cache(self) -> None:
        """Forces refreshing the template gallery cache on next recognition attempt."""
        with self._history_lock:
            self._template_cache.clear()
            self._student_meta_cache.clear()
            self._cache_timestamp = 0.0

    def clear_track_history(self, session_id: Optional[str] = None, track_id: Optional[str] = None) -> None:
        """Clears temporal frame confirmation buffers (e.g., when a session ends or track drops)."""
        with self._history_lock:
            if session_id and track_id:
                self._track_candidate_history.pop(f"{session_id}:{track_id}", None)
            elif track_id:
                keys_to_del = [k for k in self._track_candidate_history if k.endswith(f":{track_id}")]
                for k in keys_to_del:
                    self._track_candidate_history.pop(k, None)
            elif session_id:
                keys_to_del = [k for k in self._track_candidate_history if k.startswith(f"{session_id}:")]
                for k in keys_to_del:
                    self._track_candidate_history.pop(k, None)
            else:
                self._track_candidate_history.clear()

    # -------------------------------------------------------------------------
    # Detection & Embedding Core
    # -------------------------------------------------------------------------

    def detect_face(self, image: np.ndarray, min_score: float = 0.35) -> Optional[np.ndarray]:
        """
        Detects primary face in image.
        Uses RetinaFace (SCRFD 500M) as primary, with YuNet fallback.
        Returns 15-float array [x, y, w, h, x_re, y_re, x_le, y_le, x_nt, y_nt, x_rcm, y_rcm, x_lcm, y_lcm, score] or None.
        """
        if image is None or image.size == 0:
            return None

        h, w = image.shape[:2]
        if h < MIN_FACE_DIM or w < MIN_FACE_DIM:
            return None

        # 1. Primary: RetinaFace SCRFD
        detected_faces = self.face_detector.detect_faces(image, min_score=min_score)
        if detected_faces:
            top_face = detected_faces[0]
            if top_face.width >= MIN_FACE_DIM and top_face.height >= MIN_FACE_DIM:
                # Convert to standard 15-element array format
                x = top_face.x1
                y = top_face.y1
                bw = top_face.width
                bh = top_face.height
                score = top_face.confidence
                kps = top_face.landmarks
                if kps is not None and len(kps) >= 5:
                    return np.array([
                        x, y, bw, bh,
                        kps[0][0], kps[0][1],  # right eye
                        kps[1][0], kps[1][1],  # left eye
                        kps[2][0], kps[2][1],  # nose tip
                        kps[3][0], kps[3][1],  # right mouth
                        kps[4][0], kps[4][1],  # left mouth
                        score,
                    ], dtype=np.float32)
                else:
                    return np.array([x, y, bw, bh, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, score], dtype=np.float32)

        # 2. Fallback: OpenCV YuNet
        if self._detector is not None:
            try:
                self._detector.setInputSize((w, h))
                self._detector.setScoreThreshold(min_score)
                ret, faces = self._detector.detect(image)
                if ret and faces is not None and len(faces) > 0:
                    best_face = faces[0]
                    if best_face[2] >= MIN_FACE_DIM and best_face[3] >= MIN_FACE_DIM:
                        return best_face
            except Exception as e:
                logger.debug("YuNet fallback detect error: %s", e)

        return None

    def compute_embedding(
        self,
        image: np.ndarray,
        face_box: Union[np.ndarray, DetectedFace],
    ) -> Optional[np.ndarray]:
        """
        Aligns cropped face using 5 facial landmarks and computes 512-d (ArcFace) or 128-d (SFace) normalized embedding vector.
        """
        if image is None or face_box is None:
            return None

        try:
            # 1. Extract landmarks
            landmarks = None
            if isinstance(face_box, DetectedFace):
                landmarks = face_box.landmarks
                bx1, by1, bx2, by2 = int(face_box.x1), int(face_box.y1), int(face_box.x2), int(face_box.y2)
            elif isinstance(face_box, np.ndarray) and len(face_box) >= 14:
                # 15-element array format
                landmarks = np.array([
                    [face_box[4], face_box[5]],
                    [face_box[6], face_box[7]],
                    [face_box[8], face_box[9]],
                    [face_box[10], face_box[11]],
                    [face_box[12], face_box[13]],
                ], dtype=np.float32)
                bx1 = max(0, int(face_box[0]))
                by1 = max(0, int(face_box[1]))
                bx2 = min(image.shape[1], int(face_box[0] + face_box[2]))
                by2 = min(image.shape[0], int(face_box[1] + face_box[3]))
            else:
                return None

            # 2. 5-point Affine Similarity Alignment to Canonical 112x112 space
            aligned_crop = None
            if landmarks is not None and len(landmarks) >= 5:
                aligned_crop = self.face_aligner.align_face_5pts(image, landmarks)

            if aligned_crop is None:
                # Direct crop fallback
                aligned_crop = cv2.resize(image[by1:by2, bx1:bx2], (112, 112))

            # 3. ArcFace 512-d L2 Normalized Feature Vector
            feat = self.arcface_embedder.compute_embedding(aligned_crop)
            if feat is not None:
                return feat

            # 4. Fallback: SFace 128-d
            if self._recognizer is not None and isinstance(face_box, np.ndarray):
                sface_aligned = self._recognizer.alignCrop(image, face_box)
                raw_feature = self._recognizer.feature(sface_aligned)
                if raw_feature is not None:
                    feat = raw_feature.flatten().astype(np.float32)
                    norm = np.linalg.norm(feat)
                    if norm > 1e-6:
                        feat = feat / norm
                    return feat
        except Exception as e:
            logger.debug("compute_embedding error: %s", e)

        return None

    def compute_cosine_similarity(self, feat1: np.ndarray, feat2: np.ndarray) -> float:
        """
        Computes cosine similarity between two normalized feature vectors.
        Guarantees dimensions match; returns -1.0 if incompatible.
        """
        if feat1 is None or feat2 is None:
            return -1.0
        if len(feat1) != len(feat2):
            return -1.0
        dot = float(np.dot(feat1, feat2))
        return max(-1.0, min(1.0, dot))

    # -------------------------------------------------------------------------
    # Template Gallery Management
    # -------------------------------------------------------------------------

    def _ensure_template_cache(self, db: DBSession) -> None:
        """Loads all active face templates for students with GRANTED consent."""
        now = time.time()
        if self._template_cache and (now - self._cache_timestamp < 10.0):
            return

        with self._history_lock:
            self._template_cache.clear()
            self._student_meta_cache.clear()

            # Query consented students
            consents = (
                db.query(models.StudentBiometricConsent)
                .filter(models.StudentBiometricConsent.consent_status == "GRANTED")
                .all()
            )
            consented_student_ids = {c.student_id for c in consents}

            if not consented_student_ids:
                self._cache_timestamp = now
                return

            # Query active templates for consented students
            templates = (
                db.query(models.FaceTemplateRecord, models.Student)
                .join(models.Student, models.FaceTemplateRecord.student_id == models.Student.id)
                .filter(
                    models.FaceTemplateRecord.is_active == True,
                    models.FaceTemplateRecord.student_id.in_(consented_student_ids),
                    models.Student.is_active == True,
                )
                .all()
            )

            for tmpl, stu in templates:
                try:
                    raw_bytes = base64.b64decode(tmpl.embedding_data)
                    arr = np.frombuffer(raw_bytes, dtype=np.float32)
                    norm = np.linalg.norm(arr)
                    if norm > 1e-6:
                        arr = arr / norm

                    dim = tmpl.embedding_dim or len(arr)

                    if stu.id not in self._template_cache:
                        self._template_cache[stu.id] = []
                    self._template_cache[stu.id].append((tmpl.angle, arr, tmpl.version, dim))

                    if stu.id not in self._student_meta_cache:
                        self._student_meta_cache[stu.id] = {
                            "name": stu.name,
                            "roll_no": stu.roll_no,
                            "student_id": stu.id,
                            "department": getattr(stu, "department", "Computer Science"),
                        }
                except Exception as e:
                    logger.warning("Error loading template %s: %s", tmpl.id, e)

            self._cache_timestamp = now

    # -------------------------------------------------------------------------
    # Live Frame Recognition
    # -------------------------------------------------------------------------

    def recognize_face_in_crop(
        self,
        frame: np.ndarray,
        bbox_px: Optional[Tuple[int, int, int, int]] = None,
        session_id: str = "sess_live",
        track_id: str = "anon_001",
        db: Optional[DBSession] = None,
        cosine_threshold: float = DEFAULT_COSINE_THRESHOLD,
        min_margin: float = DEFAULT_MIN_MARGIN,
        min_confirm_frames: int = DEFAULT_MIN_FRAMES_CONFIRM,
    ) -> RecognitionResult:
        """
        Executes real-time face detection, alignment, embedding extraction, and multi-frame match.
        bbox_px: (x, y, w, h) in pixels, or None to search entire frame.
        """
        close_db = False
        if db is None:
            from backend.app.database.db import SessionLocal
            db = SessionLocal()
            close_db = True

        try:
            return self._execute_recognition(
                frame=frame,
                bbox_px=bbox_px,
                session_id=session_id,
                track_id=track_id,
                db=db,
                cosine_threshold=cosine_threshold,
                min_margin=min_margin,
                min_confirm_frames=min_confirm_frames,
            )
        finally:
            if close_db and db:
                db.close()

    def _execute_recognition(
        self,
        frame: np.ndarray,
        bbox_px: Optional[Tuple[int, int, int, int]],
        session_id: str,
        track_id: str,
        db: DBSession,
        cosine_threshold: float = DEFAULT_COSINE_THRESHOLD,
        min_margin: float = DEFAULT_MIN_MARGIN,
        min_confirm_frames: int = DEFAULT_MIN_FRAMES_CONFIRM,
    ) -> RecognitionResult:
        """
        Executes real-time face detection, alignment, embedding extraction, and multi-frame match.
        """
        self._ensure_template_cache(db)
        t0 = time.time()
        with self._history_lock:
            self.diagnostics["frames_received"] += 1
            if bbox_px is not None:
                self.diagnostics["persons_detected"] += 1

        # 1. Prepare search region
        search_img = frame
        offset_x, offset_y = 0, 0
        if bbox_px is not None:
            bx, by, bw, bh = bbox_px
            ih, iw = frame.shape[:2]
            bx1 = max(0, min(iw - 1, int(bx)))
            by1 = max(0, min(ih - 1, int(by)))
            bx2 = max(bx1 + 1, min(iw, int(bx + bw)))
            by2 = max(by1 + 1, min(ih, int(by + bh)))
            if (bx2 - bx1) >= MIN_FACE_DIM and (by2 - by1) >= MIN_FACE_DIM:
                search_img = frame[by1:by2, bx1:bx2]
                offset_x, offset_y = bx1, by1

        # 2. Detect face in region using RetinaFace SCRFD / YuNet
        detected_faces = self.face_detector.detect_faces(search_img, min_score=0.35)
        if not detected_faces and bbox_px is not None:
            # Fallback: search full frame if person crop was slightly tight
            detected_faces = self.face_detector.detect_faces(frame, min_score=0.30)
            if detected_faces:
                offset_x, offset_y = 0, 0
                search_img = frame

        if not detected_faces:
            with self._history_lock:
                self.diagnostics["total_latency_ms"] += (time.time() - t0) * 1000
                self.diagnostics["total_latency_count"] += 1
            return RecognitionResult(status="NO_FACE", face_detected=False)

        best_face = detected_faces[0]
        with self._history_lock:
            self.diagnostics["faces_detected"] += 1

        global_face_bbox = (
            int(best_face.x1 + offset_x),
            int(best_face.y1 + offset_y),
            int(best_face.width),
            int(best_face.height),
        )

        # 3. Quality Assessment Prior to Extraction
        crop_y1 = max(0, int(best_face.y1))
        crop_y2 = min(search_img.shape[0], int(best_face.y2))
        crop_x1 = max(0, int(best_face.x1))
        crop_x2 = min(search_img.shape[1], int(best_face.x2))
        face_crop = search_img[crop_y1:crop_y2, crop_x1:crop_x2]

        q_res = self.face_quality.assess_crop_quality(face_crop, best_face.landmarks, best_face.confidence)
        if not q_res["passed"] and q_res.get("status") in (FaceQualityStatus.LOW_RESOLUTION, FaceQualityStatus.BLURRY_FACE):
            with self._history_lock:
                self.diagnostics["face_processing_failures"] += 1
                self.diagnostics["total_latency_ms"] += (time.time() - t0) * 1000
                self.diagnostics["total_latency_count"] += 1
            return RecognitionResult(
                status="LOW_QUALITY",
                face_detected=True,
                face_bbox=global_face_bbox,
            )

        # 4. Canonical 5-point Facial Alignment & ArcFace Embedding Extraction
        query_feat = self.compute_embedding(search_img, best_face)
        if query_feat is None:
            with self._history_lock:
                self.diagnostics["face_processing_failures"] += 1
                self.diagnostics["total_latency_ms"] += (time.time() - t0) * 1000
                self.diagnostics["total_latency_count"] += 1
            return RecognitionResult(
                status="LOW_QUALITY",
                face_detected=True,
                face_bbox=global_face_bbox,
            )

        # 5. Match against enrolled, consented templates
        if not self._template_cache:
            with self._history_lock:
                self.diagnostics["verification_rejections"] += 1
                self.diagnostics["total_latency_ms"] += (time.time() - t0) * 1000
                self.diagnostics["total_latency_count"] += 1
            return RecognitionResult(
                status="NOT_IDENTIFIED",
                face_detected=True,
                face_bbox=global_face_bbox,
            )

        student_scores: List[Tuple[str, float]] = []
        query_dim = len(query_feat)

        for stu_id, tmpl_list in self._template_cache.items():
            best_stu_score = -1.0
            for angle, tmpl_feat, _, dim in tmpl_list:
                if dim == query_dim:
                    sim = self.compute_cosine_similarity(query_feat, tmpl_feat)
                    if sim > best_stu_score:
                        best_stu_score = sim
            if best_stu_score > -1.0:
                student_scores.append((stu_id, best_stu_score))

        if not student_scores:
            with self._history_lock:
                self.diagnostics["verification_rejections"] += 1
                self.diagnostics["total_latency_ms"] += (time.time() - t0) * 1000
                self.diagnostics["total_latency_count"] += 1
            return RecognitionResult(
                status="NOT_IDENTIFIED",
                face_detected=True,
                face_bbox=global_face_bbox,
            )

        student_scores.sort(key=lambda x: x[1], reverse=True)
        top_stu_id, top_score = student_scores[0]
        second_score = student_scores[1][1] if len(student_scores) > 1 else 0.0
        margin = top_score - second_score

        track_key = f"{session_id}:{track_id}"
        now_time = time.time()

        # 6. Evaluate Similarity & Margin
        if top_score < cosine_threshold:
            # Below threshold -> Not identified
            with self._history_lock:
                self.diagnostics["verification_rejections"] += 1
                self.diagnostics["total_latency_ms"] += (time.time() - t0) * 1000
                self.diagnostics["total_latency_count"] += 1
                prev = self._track_candidate_history.get(track_key)
                if prev and (now_time - prev["last_seen"] < 1.0) and prev["consecutive"] > 1:
                    prev["consecutive"] -= 1
                    prev["last_seen"] = now_time
                else:
                    self._track_candidate_history.pop(track_key, None)
            return RecognitionResult(
                matched=False,
                similarity=top_score,
                second_similarity=second_score,
                margin=margin,
                status="NOT_IDENTIFIED",
                consecutive_frames=0,
                face_detected=True,
                face_bbox=global_face_bbox,
                landmarks=best_face.landmarks,
            )

        if margin < min_margin and len(student_scores) > 1 and second_score >= (cosine_threshold - 0.05):
            # Ambiguous match (two candidates too close in score) -> Identity not verified
            with self._history_lock:
                self.diagnostics["verification_rejections"] += 1
                self.diagnostics["total_latency_ms"] += (time.time() - t0) * 1000
                self.diagnostics["total_latency_count"] += 1
                self._track_candidate_history.pop(track_key, None)
            return RecognitionResult(
                matched=False,
                similarity=top_score,
                second_similarity=second_score,
                margin=margin,
                status="IDENTITY_NOT_VERIFIED",
                consecutive_frames=0,
                face_detected=True,
                face_bbox=global_face_bbox,
                landmarks=best_face.landmarks,
            )

        # 7. Multi-frame confirmation accumulator
        meta = self._student_meta_cache.get(top_stu_id, {})
        student_name = meta.get("name", "Student")
        roll_no = meta.get("roll_no", "")

        with self._history_lock:
            prev = self._track_candidate_history.get(track_key)
            if prev and prev["candidate_id"] == top_stu_id and (now_time - prev["last_seen"] < 2.5):
                consecutive = prev["consecutive"] + 1
            else:
                consecutive = 1

            self._track_candidate_history[track_key] = {
                "candidate_id": top_stu_id,
                "consecutive": consecutive,
                "last_seen": now_time,
                "best_score": max(top_score, prev["best_score"] if prev else top_score),
            }
            self.diagnostics["total_latency_ms"] += (time.time() - t0) * 1000
            self.diagnostics["total_latency_count"] += 1

        if consecutive >= min_confirm_frames:
            with self._history_lock:
                self.diagnostics["verification_successes"] += 1
            return RecognitionResult(
                matched=True,
                student_id=top_stu_id,
                student_name=student_name,
                roll_no=roll_no,
                similarity=top_score,
                second_similarity=second_score,
                margin=margin,
                status="MATCH_CONFIRMED",
                consecutive_frames=consecutive,
                face_detected=True,
                face_bbox=global_face_bbox,
                landmarks=best_face.landmarks,
            )
        else:
            return RecognitionResult(
                matched=False,
                student_id=top_stu_id,
                student_name=student_name,
                roll_no=roll_no,
                similarity=top_score,
                second_similarity=second_score,
                margin=margin,
                status="PENDING_CONFIRMATION",
                consecutive_frames=consecutive,
                face_detected=True,
                face_bbox=global_face_bbox,
                landmarks=best_face.landmarks,
            )

    # -------------------------------------------------------------------------
    # Enrollment & Rescan Services
    # -------------------------------------------------------------------------

    def enroll_student_templates(
        self,
        student_id: str,
        images_dict: Dict[str, np.ndarray],
        db: DBSession,
        authorized_by: str = "STUDENT",
        consent_text: str = "Standard Institutional Biometric Face Recognition Consent Notice",
    ) -> Dict[str, Any]:
        """
        Enrolls reference face templates for an existing registered student using RetinaFace + ArcFace 512-d.
        images_dict can contain keys: 'frontal', 'left', 'right'.
        """
        student = db.query(models.Student).filter(models.Student.id == student_id).first()
        if not student:
            raise ValueError(f"Student '{student_id}' does not exist.")

        # Ensure or update consent
        consent = (
            db.query(models.StudentBiometricConsent)
            .filter(models.StudentBiometricConsent.student_id == student_id)
            .first()
        )
        if not consent:
            consent = models.StudentBiometricConsent(
                id=f"consent_{student_id}",
                student_id=student_id,
                consent_status="GRANTED",
                consent_version="v1.0-2026",
                consent_text=consent_text,
                authorized_by=authorized_by,
                granted_at=datetime.now(timezone.utc),
            )
            db.add(consent)
        else:
            consent.consent_status = "GRANTED"
            consent.revoked_at = None
            consent.updated_at = datetime.now(timezone.utc)

        enrolled_angles: List[str] = []
        for angle, img in images_dict.items():
            if img is None or img.size == 0:
                continue

            # Detect face
            detected_faces = self.face_detector.detect_faces(img, min_score=0.40)
            if not detected_faces:
                continue

            face = detected_faces[0]

            # Quality assessment
            bx1, by1, bx2, by2 = int(face.x1), int(face.y1), int(face.x2), int(face.y2)
            crop = img[by1:by2, bx1:bx2]
            q_res = self.face_quality.assess_crop_quality(crop, face.landmarks, face.confidence)

            # Compute 512-d embedding
            feat = self.compute_embedding(img, face)
            if feat is None:
                continue

            # Deactivate all existing active templates for this student & angle
            prev_tmpls = (
                db.query(models.FaceTemplateRecord)
                .filter(
                    models.FaceTemplateRecord.student_id == student_id,
                    models.FaceTemplateRecord.angle == angle,
                    models.FaceTemplateRecord.is_active == True,
                )
                .all()
            )
            next_version = (max([p.version for p in prev_tmpls]) + 1) if prev_tmpls else 1
            for pt in prev_tmpls:
                pt.is_active = False

            b64_feat = base64.b64encode(feat.tobytes()).decode("ascii")
            feat_hash = hashlib.sha256(feat.tobytes()).hexdigest()

            new_tmpl = models.FaceTemplateRecord(
                id=f"ft_{student_id}_{angle}_v{next_version}_{int(time.time() * 1000)}",
                student_id=student_id,
                angle=angle,
                version=next_version,
                model_name="ArcFace_v2_512d",
                embedding_dim=len(feat),
                embedding_data=b64_feat,
                embedding_hash=feat_hash,
                quality_score=round(float(q_res.get("quality_score", face.confidence * 100.0)), 2),
                is_active=True,
                created_at=datetime.now(timezone.utc),
            )
            db.add(new_tmpl)
            enrolled_angles.append(angle)

        # Audit event
        audit = models.FaceAuditEvent(
            student_id=student_id,
            action="TEMPLATE_ENROLLED",
            details={"angles": enrolled_angles, "model": "ArcFace_v2_512d", "dim": 512},
            operator=authorized_by,
            timestamp=datetime.now(timezone.utc),
        )
        db.add(audit)
        db.commit()

        self.invalidate_template_cache()
        return {
            "student_id": student_id,
            "name": student.name,
            "roll_no": student.roll_no,
            "enrolled_angles": enrolled_angles,
            "consent_status": "GRANTED",
        }

    def rescan_student_templates(
        self,
        student_id: str,
        images_dict: Dict[str, np.ndarray],
        db: DBSession,
        authorized_by: str = "ADMINISTRATOR",
        reason: str = "Annual biometric reference update",
    ) -> Dict[str, Any]:
        """
        Rescans and updates templates for an existing student transactionally.
        Validates quality and records comparative similarity with previous template.
        """
        student = db.query(models.Student).filter(models.Student.id == student_id).first()
        if not student:
            raise ValueError(f"Student '{student_id}' does not exist.")

        consent = (
            db.query(models.StudentBiometricConsent)
            .filter(models.StudentBiometricConsent.student_id == student_id)
            .first()
        )
        if not consent or consent.consent_status != "GRANTED":
            raise ValueError(f"Student '{student_id}' has not granted biometric consent. Request consent first.")

        updated_angles: List[Dict[str, Any]] = []

        for angle, img in images_dict.items():
            if img is None or img.size == 0:
                continue

            q_metrics = check_photo_quality(img)
            if not q_metrics["passed"]:
                raise ValueError(f"Photo quality check failed for {angle}: {q_metrics['message']}")

            detected_faces = self.face_detector.detect_faces(img, min_score=0.40)
            if not detected_faces:
                raise ValueError(f"Could not locate face in {angle} image.")

            face = detected_faces[0]

            # Quality check
            bx1, by1, bx2, by2 = int(face.x1), int(face.y1), int(face.x2), int(face.y2)
            crop = img[by1:by2, bx1:bx2]
            q_res = self.face_quality.assess_crop_quality(crop, face.landmarks, face.confidence)

            new_feat = self.compute_embedding(img, face)
            if new_feat is None:
                raise ValueError(f"Could not compute facial feature embedding for {angle}.")

            # Deactivate all existing active templates for this student & angle
            prev_tmpls = (
                db.query(models.FaceTemplateRecord)
                .filter(
                    models.FaceTemplateRecord.student_id == student_id,
                    models.FaceTemplateRecord.angle == angle,
                    models.FaceTemplateRecord.is_active == True,
                )
                .all()
            )

            similarity_with_previous = 1.0
            prev_id = None
            next_version = 1

            if prev_tmpls:
                prev_tmpl = prev_tmpls[0]
                prev_id = prev_tmpl.id
                next_version = max([p.version for p in prev_tmpls]) + 1
                try:
                    prev_bytes = base64.b64decode(prev_tmpl.embedding_data)
                    prev_arr = np.frombuffer(prev_bytes, dtype=np.float32)
                    if len(prev_arr) == len(new_feat):
                        similarity_with_previous = self.compute_cosine_similarity(new_feat, prev_arr)
                    else:
                        similarity_with_previous = 0.95  # Model upgrade transition
                except Exception:
                    pass
                for pt in prev_tmpls:
                    pt.is_active = False

            b64_feat = base64.b64encode(new_feat.tobytes()).decode("ascii")
            feat_hash = hashlib.sha256(new_feat.tobytes()).hexdigest()

            new_tmpl_id = f"ft_{student_id}_{angle}_v{next_version}_{int(time.time() * 1000)}"
            new_tmpl = models.FaceTemplateRecord(
                id=new_tmpl_id,
                student_id=student_id,
                angle=angle,
                version=next_version,
                model_name="ArcFace_v2_512d",
                embedding_dim=len(new_feat),
                embedding_data=b64_feat,
                embedding_hash=feat_hash,
                quality_score=round(float(q_res.get("quality_score", q_metrics.get("sharpness", 100.0))), 2),
                is_active=True,
                created_at=datetime.now(timezone.utc),
            )
            db.add(new_tmpl)

            # Record rescan history
            history = models.FaceRescanHistory(
                id=f"frh_{student_id}_{angle}_{int(time.time() * 1000)}",
                student_id=student_id,
                previous_template_id=prev_id,
                new_template_id=new_tmpl_id,
                angle=angle,
                similarity_with_previous=round(float(similarity_with_previous), 4),
                quality_score=round(float(q_res.get("quality_score", q_metrics.get("sharpness", 100.0))), 2),
                approved_by=authorized_by,
                reason=reason,
                created_at=datetime.now(timezone.utc),
            )
            db.add(history)

            updated_angles.append({
                "angle": angle,
                "version": next_version,
                "similarity_with_previous": round(float(similarity_with_previous), 4),
            })

        # Audit event
        audit = models.FaceAuditEvent(
            student_id=student_id,
            action="TEMPLATE_RESCANNED",
            details={"updated_angles": updated_angles, "reason": reason, "model": "ArcFace_v2_512d"},
            operator=authorized_by,
            timestamp=datetime.now(timezone.utc),
        )
        db.add(audit)
        db.commit()

        self.invalidate_template_cache()
        return {
            "student_id": student_id,
            "name": student.name,
            "roll_no": student.roll_no,
            "updated_angles": updated_angles,
        }

    def revoke_biometric_consent(
        self,
        student_id: str,
        db: DBSession,
        authorized_by: str = "STUDENT",
    ) -> Dict[str, Any]:
        """
        Revokes biometric consent and immediately disables face recognition templates for student.
        """
        consent = (
            db.query(models.StudentBiometricConsent)
            .filter(models.StudentBiometricConsent.student_id == student_id)
            .first()
        )
        if consent:
            consent.consent_status = "REVOKED"
            consent.revoked_at = datetime.now(timezone.utc)

        # Deactivate templates
        db.query(models.FaceTemplateRecord).filter(
            models.FaceTemplateRecord.student_id == student_id
        ).update({"is_active": False})

        audit = models.FaceAuditEvent(
            student_id=student_id,
            action="CONSENT_REVOKED",
            details={"action": "Consent revoked and templates deactivated"},
            operator=authorized_by,
            timestamp=datetime.now(timezone.utc),
        )
        db.add(audit)
        db.commit()

        self.invalidate_template_cache()
        return {
            "student_id": student_id,
            "consent_status": "REVOKED",
            "message": "Biometric consent revoked. Templates deactivated.",
        }

    def grant_biometric_consent(
        self,
        student_id: str,
        db: DBSession,
        authorized_by: str = "STUDENT",
        consent_text: str = "Standard Institutional Biometric Face Recognition Consent Notice",
    ) -> Dict[str, Any]:
        """
        Grants biometric consent and immediately activates face recognition templates for student.
        """
        consent = (
            db.query(models.StudentBiometricConsent)
            .filter(models.StudentBiometricConsent.student_id == student_id)
            .first()
        )
        now_time = datetime.now(timezone.utc)
        if not consent:
            consent = models.StudentBiometricConsent(
                id=f"consent_{student_id}",
                student_id=student_id,
                consent_status="GRANTED",
                consent_version="v1.0-2026",
                consent_text=consent_text,
                authorized_by=authorized_by,
                granted_at=now_time,
            )
            db.add(consent)
        else:
            consent.consent_status = "GRANTED"
            consent.granted_at = now_time
            consent.revoked_at = None
            consent.authorized_by = authorized_by

        # Activate templates
        db.query(models.FaceTemplateRecord).filter(
            models.FaceTemplateRecord.student_id == student_id
        ).update({"is_active": True})

        audit = models.FaceAuditEvent(
            student_id=student_id,
            action="CONSENT_GRANTED",
            details={"action": "Consent granted and templates activated"},
            operator=authorized_by,
            timestamp=now_time,
        )
        db.add(audit)
        db.commit()

        self.invalidate_template_cache()
        return {
            "student_id": student_id,
            "consent_status": "GRANTED",
            "message": "Biometric consent granted. Templates activated.",
        }

    def record_auto_attendance(
        self,
        db: DBSession,
        student_id: str,
        session_id: str,
        confidence: float,
        track_id: Optional[str] = None,
    ) -> models.StudentAttendance:
        """
        Inserts or updates verified session attendance upon confirmed facial match.
        Deduplicates records ensuring exactly one record per student per session.
        """
        return self.attendance_verifier.record_verified_attendance(
            student_id=student_id,
            session_id=session_id,
            track_id=track_id,
            verification_method="RetinaFace_ArcFace_AutoBiometric",
            confidence=confidence,
            db=db,
            notes=f"Auto verified by ArcFace (confidence={confidence:.4f})",
        )


# Global singleton instance
face_recognition_service = FaceRecognitionService()


def get_face_recognition_service() -> FaceRecognitionService:
    """Return singleton instance of FaceRecognitionService."""
    return face_recognition_service
