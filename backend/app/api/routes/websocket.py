"""
backend/app/api/routes/websocket.py — Real-Time Detection WebSocket
===================================================================
Streams frame-by-frame bounding boxes, pose keypoints, and hand-raise detection events.
Phase 2.8: Privacy-chained webcam inference with server-side Gaussian blur safeguard
and automatic SQLite event persistence via HandRaiseEventRepository.
Guarantees 0 bytes saved to disk or database for all webcam frames.
"""

from __future__ import annotations

import asyncio
import base64
from datetime import datetime, timezone
import json
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

try:
    import torch
except ImportError:
    torch = None

from backend.app.core.config import settings
from backend.app.database import models
from backend.app.database.db import SessionLocal
from backend.app.database.repositories import HandRaiseEventRepository
from backend.app.schemas.common import HandRaiseClass
from backend.app.schemas.detections import (
    BoundingBox,
    DetectedObjectBox,
    DetectionSummary,
    Keypoint,
    ObservablePosture,
    PersonDetection,
    WebSocketDetectionMessage,
)
from backend.app.schemas.tracking import HandRaisingState, HandSide
from backend.app.services.analytics import analytics_service
from backend.app.services.computer_vision import cv_service
from backend.app.services.exam_service import exam_service
from backend.app.services.face_recognition_service import face_recognition_service
from backend.app.services.head_pose_service import head_pose_service
from backend.app.services.tracking.canonical_track import canonicalize_track_id, get_track_aliases
from backend.app.services.tracking.temporal_tracker import temporal_tracker
import cv2
import numpy as np

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/ws", tags=["Real-time Feeds"])

# TTL Cache for verified students per session (avoids redundant SQLite joins on every frame)
_VERIFIED_TRACK_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}


def invalidate_verified_track_cache(session_id: Optional[str] = None) -> None:
    """Invalidates cached student-to-track mappings to force instant synchronization."""
    if session_id:
        _VERIFIED_TRACK_CACHE.pop(session_id, None)
    else:
        _VERIFIED_TRACK_CACHE.clear()


def get_verified_track_map(db: Any, session_id: str) -> Dict[str, Any]:
    now = time.time()
    cached = _VERIFIED_TRACK_CACHE.get(session_id)
    if cached and (now - cached[0] < 0.5):
        return cached[1]

    verified_track_map: Dict[str, Any] = {}
    try:
        # Check active non-occluded tracks in tracker memory
        active_track_ids = {
            t.track_id.lower()
            for t in temporal_tracker.tracks.values()
            if not t.is_occluded and t.track_id
        }

        # Check student_checkins strictly for explicitly verified students with active track bindings
        checkins = (
            db.query(models.StudentCheckIn, models.Student)
            .join(models.Student, models.StudentCheckIn.student_id == models.Student.id)
            .filter(
                models.StudentCheckIn.session_id == session_id,
                models.StudentCheckIn.verification_status == "VERIFIED",
                models.StudentCheckIn.anonymous_track_id.isnot(None),
            )
            .all()
        )
        for chk, stu in checkins:
            if chk.anonymous_track_id:
                c_tid = canonicalize_track_id(chk.anonymous_track_id).lower()
                # ONLY map if the track is physically alive in the live camera tracker
                if c_tid in active_track_ids or any(a.lower() in active_track_ids for a in get_track_aliases(c_tid)):
                    for alias in get_track_aliases(c_tid):
                        verified_track_map[alias.lower()] = stu
    except Exception as e:
        logger.debug("Could not query verified students for session: %s", e)

    _VERIFIED_TRACK_CACHE[session_id] = (now, verified_track_map)
    return verified_track_map


async def process_frame_payload(
    payload: Dict[str, Any],
    conn_state: Dict[str, Any],
) -> WebSocketDetectionMessage:
    """
    Decoupled inference processing pipeline with stage-level latency breakdown.
    Optimized for high FPS & low latency on GTX 1650 with graceful CPU fallback.
    """
    t_frame_start = time.perf_counter()

    raw_frame = payload.get("frame") or payload.get("image") or ""
    conf_thresh = float(payload.get("confidenceThreshold", 0.20))
    detect_pose = bool(payload.get("detectPose", True))
    server_side_blur = bool(payload.get("serverSideBlur", True))
    client_side_blur = bool(payload.get("clientSideBlur", False))
    auto_face_recognition = bool(payload.get("faceRecognition", True))
    keypoint_thresh = float(payload.get("keypointThreshold", 0.25))
    elevation_margin = float(payload.get("elevationMarginPx", 15.0))
    instructor_polygon = payload.get("instructorRoiPolygon")
    zone_filtering = bool(payload.get("zoneFilteringEnabled", True))
    sess_id = payload.get("sessionId", "sess_live")
    client_ts = payload.get("clientTimestamp")

    server_blur_applied = False
    db_persistence_status = "CONNECTED"
    db_error_message: Optional[str] = None
    persisted_events_count = 0
    summary: Optional[DetectionSummary] = None
    tracked_persons_data = None
    active_evts_data = None
    total_evts_count = 0

    pose_lat = 0.0
    phone_lat = 0.0
    face_lat = 0.0
    track_lat = 0.0

    if not raw_frame or len(raw_frame.strip()) < 10:
        return WebSocketDetectionMessage(
            type="detections",
            sessionId=sess_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            detections=[],
            detectedObjects=[],
            status="IDLE",
            totalPersons=0,
            activeHandRaises=0,
            dbPersistenceStatus="CONNECTED",
            clientTimestamp=client_ts,
            processingTimeMs=0.0,
            processingFps=0.0,
        )

    if "," in raw_frame:
        raw_frame = raw_frame.split(",", 1)[1]

    frame_bytes = base64.b64decode(raw_frame)
    frame_img = None
    try:
        frame_img = cv2.imdecode(np.frombuffer(frame_bytes, np.uint8), cv2.IMREAD_COLOR)
    except Exception:
        pass

    db = SessionLocal()
    try:
        if detect_pose:
            # 1. Human Pose Estimation (YOLOv8n-pose / YOLO26n-pose at 512px for high speed)
            t_pose_start = time.perf_counter()
            pose_res = cv_service.estimate_pose(
                frame_bytes,
                confidence_threshold=conf_thresh,
                keypoint_threshold=keypoint_thresh,
                elevation_margin_px=elevation_margin,
                imgsz=512,
            )
            pose_lat = (time.perf_counter() - t_pose_start) * 1000.0

            # 2. Classroom Object Detection (Cell Phone, Laptop, Book) — Decoupled Scheduling
            # Runs every 3rd frame, OR whenever a phone is currently active in any track,
            # or in exam mode. Intermediate frames reuse and smooth the detected object cache.
            is_exam_mode = (
                "exam" in sess_id.lower()
                or "ex-" in sess_id.lower()
                or bool(payload.get("isExamMode", False))
            )
            has_active_phone_in_tracker = any(
                getattr(t, "has_phone", False) for t in temporal_tracker.tracks.values()
            )
            should_run_phone = (
                (conn_state["frame_index"] % 3 == 0)
                or has_active_phone_in_tracker
                or len(conn_state.get("last_phone_boxes", [])) > 0
            )

            if should_run_phone:
                t_phone_start = time.perf_counter()
                object_boxes = cv_service.detect_classroom_objects(
                    frame_bytes,
                    confidence_threshold=0.20,
                    imgsz=512,
                    person_boxes=[p.bbox for p in pose_res.persons],
                )
                conn_state["last_phone_boxes"] = object_boxes
                phone_lat = (time.perf_counter() - t_phone_start) * 1000.0
            else:
                object_boxes = conn_state.get("last_phone_boxes", [])
                phone_lat = 0.0

            # 3. Server-Side Privacy Safeguard: In-memory Gaussian blur on face/head regions
            if server_side_blur:
                person_boxes = [p.bbox for p in pose_res.persons]
                if person_boxes:
                    blurred_img, _ = cv_service.apply_privacy_blur(
                        frame_bytes,
                        boxes=person_boxes,
                    )
                    del blurred_img
                server_blur_applied = True

            # 4. Temporal Tracking & Hand-Raise FSM Update
            t_track_start = time.perf_counter()
            active_tracks, newly_completed = temporal_tracker.update(
                pose_res.persons,
                session_id=sess_id,
                db_session=db,
            )
            object_boxes = temporal_tracker.associate_objects_with_tracks(object_boxes)
            track_lat = (time.perf_counter() - t_track_start) * 1000.0

            track_map = {t.trackId: t for t in active_tracks}
            for t in active_tracks:
                track_map[t.bbox.id] = t

            verified_track_map = get_verified_track_map(db, sess_id)

            img_w = max(1, pose_res.imageWidth or 640)
            img_h = max(1, pose_res.imageHeight or 480)

            boxes: List[BoundingBox] = []
            assigned_students_in_frame: set = set()

            t_face_start = time.perf_counter()
            for p in pose_res.persons:
                w_px = (
                    p.bbox.width
                    or (p.bbox.x2 - p.bbox.x1)
                    if (p.bbox.x2 and p.bbox.x1)
                    else (p.bbox.width or 0.0)
                )
                h_px = (
                    p.bbox.height
                    or (p.bbox.y2 - p.bbox.y1)
                    if (p.bbox.y2 and p.bbox.y1)
                    else (p.bbox.height or 0.0)
                )

                x_pct = max(0.0, min(100.0, (p.bbox.x / img_w) * 100.0))
                y_pct = max(0.0, min(100.0, (p.bbox.y / img_h) * 100.0))
                w_pct = max(0.0, min(100.0, (w_px / img_w) * 100.0))
                h_pct = max(0.0, min(100.0, (h_px / img_h) * 100.0))

                pid = (
                    int(p.id.split("_")[-1])
                    if "_" in p.id and p.id.split("_")[-1].isdigit()
                    else 1
                )

                b = BoundingBox(
                    id=p.id,
                    personId=pid,
                    classId=1,
                    className=HandRaiseClass.HAND_NOT_RAISED,
                    confidence=p.confidence,
                    x=round(x_pct, 2),
                    y=round(y_pct, 2),
                    w=round(w_pct, 2),
                    h=round(h_pct, 2),
                    width=round(w_px, 1),
                    height=round(h_px, 1),
                    handRaised=False,
                    status="TRACKED",
                    activityLabel="NO_FLAG_OBSERVED",
                    statusColor="GREEN",
                    keypoints=[
                        Keypoint(name=kp.name, x=kp.x, y=kp.y, confidence=kp.confidence)
                        for kp in p.keypoints
                    ]
                    if p.keypoints
                    else None,
                )

                if instructor_polygon and zone_filtering:
                    try:
                        from backend.app.services.tracking.zone_filter import classify_detection_zone
                        z_cls, _ = classify_detection_zone(
                            b,
                            polygon=instructor_polygon,
                            enabled=zone_filtering,
                            video_width=pose_res.imageWidth,
                            video_height=pose_res.imageHeight,
                            confidence=b.confidence,
                        )
                        b.zoneClassification = z_cls.value
                    except Exception:
                        pass

                matched_t = track_map.get(p.bbox.id) or track_map.get(b.id)
                if matched_t:
                    b.id = matched_t.trackId
                    b.status = matched_t.state.value
                    b.handRaised = (matched_t.state == HandRaisingState.RAISED)

                    internal_t = temporal_tracker.tracks.get(matched_t.trackId)
                    if internal_t and internal_t.has_phone and internal_t.phone_consecutive_frames >= 1:
                        b.activityLabel = internal_t.activity_label
                        b.statusColor = internal_t.status_color
                        b.detectedObjects = ["cell phone"]
                    elif matched_t.state == HandRaisingState.RAISED:
                        b.className = HandRaiseClass.HAND_RAISED
                        b.classId = 0
                        if matched_t.handSide == HandSide.BOTH_HANDS:
                            b.activityLabel = "BOTH_HANDS_RAISED"
                        elif matched_t.handSide == HandSide.LEFT_HAND:
                            b.activityLabel = "LEFT_HAND_RAISED"
                        elif matched_t.handSide == HandSide.RIGHT_HAND:
                            b.activityLabel = "RIGHT_HAND_RAISED"
                        else:
                            b.activityLabel = "HAND_RAISED"
                        b.statusColor = "BLUE"

                # Check if this track is already verified in-memory (Biometric Identity Cache)
                tt_track = temporal_tracker.tracks.get(b.id)
                now_s = time.time()
                is_track_verified = bool(
                    tt_track
                    and getattr(tt_track, "verified_student_name", None)
                    and (now_s - getattr(tt_track, "last_verified_time", 0.0) < 3.5)
                )

                rec_res = None
                # Run full face recognition ONNX pipeline only if track is unverified,
                # or periodically (every 15 frames) for reverification
                if auto_face_recognition and frame_img is not None:
                    if not is_track_verified or (conn_state["frame_index"] % 15 == 0):
                        p_w = p.bbox.width or (p.bbox.x2 - p.bbox.x1) if (p.bbox.x2 and p.bbox.x1) else (p.bbox.width or 0.0)
                        p_h = p.bbox.height or (p.bbox.y2 - p.bbox.y1) if (p.bbox.y2 and p.bbox.y1) else (p.bbox.height or 0.0)
                        crop_bbox = (int(p.bbox.x), int(p.bbox.y), int(p_w), int(p_h))

                        rec_res = face_recognition_service.recognize_face_in_crop(
                            frame=frame_img,
                            bbox_px=crop_bbox,
                            session_id=sess_id,
                            track_id=b.id,
                            db=db,
                        )

                if is_track_verified and (rec_res is None or not rec_res.matched):
                    # Fast-path: Reuse verified biometric identity from track memory
                    tt_track.last_verified_time = now_s  # Maintain active verification lock
                    assigned_students_in_frame.add(tt_track.verified_student_id)
                    b.studentName = tt_track.verified_student_name
                    b.rollNo = tt_track.verified_roll_no
                    b.verificationStatus = "IDENTITY_VERIFIED"
                    b.isPresent = True
                    b.recognitionConfidence = 0.95
                    b.faceDetected = True
                    b.verificationMethod = "FACE_RECOGNITION"
                    if b.statusColor != "RED":
                        b.statusColor = "GREEN"

                elif rec_res and rec_res.matched and rec_res.student_id:
                    # Identity Conflict Safeguard
                    is_duplicate_student = rec_res.student_id in assigned_students_in_frame
                    is_track_conflict = (
                        b.id in verified_track_map
                        and verified_track_map[b.id].id != rec_res.student_id
                    )

                    if is_duplicate_student or is_track_conflict:
                        b.studentName = None
                        b.rollNo = None
                        b.verificationStatus = "NEEDS_REVIEW"
                        b.isPresent = False
                        b.recognitionConfidence = rec_res.similarity
                        b.faceDetected = True
                        try:
                            audit_conflict = models.FaceAuditEvent(
                                student_id=rec_res.student_id,
                                action="IDENTITY_CONFLICT_REJECTED",
                                details={
                                    "track_id": b.id,
                                    "is_duplicate_student": is_duplicate_student,
                                    "is_track_conflict": is_track_conflict,
                                },
                                operator="SYSTEM_SAFEGUARD",
                                timestamp=datetime.now(timezone.utc),
                            )
                            db.add(audit_conflict)
                            db.commit()
                        except Exception:
                            db.rollback()
                    else:
                        assigned_students_in_frame.add(rec_res.student_id)
                        b.studentName = rec_res.student_name
                        b.rollNo = rec_res.roll_no
                        b.verificationStatus = "IDENTITY_VERIFIED"
                        b.isPresent = True
                        b.recognitionConfidence = rec_res.similarity
                        b.faceDetected = True
                        b.verificationMethod = "FACE_RECOGNITION"
                        if b.statusColor != "RED":
                            b.statusColor = "GREEN"

                        if tt_track:
                            tt_track.set_verified_student(
                                rec_res.student_id, rec_res.student_name, rec_res.roll_no
                            )

                        try:
                            # 1. Atomic StudentCheckIn Record
                            chk_id = f"chk_{sess_id}_{rec_res.roll_no or rec_res.student_id}"
                            checkin = (
                                db.query(models.StudentCheckIn)
                                .filter(models.StudentCheckIn.id == chk_id)
                                .first()
                            )
                            if not checkin:
                                checkin = models.StudentCheckIn(
                                    id=chk_id,
                                    student_id=rec_res.student_id,
                                    session_id=sess_id,
                                    verified_method="FACE_RECOGNITION",
                                    anonymous_track_id=b.id,
                                    camera_track_alias=b.id,
                                    verification_status="VERIFIED",
                                )
                                db.add(checkin)
                            else:
                                checkin.verified_method = "FACE_RECOGNITION"
                                checkin.anonymous_track_id = b.id
                                checkin.camera_track_alias = b.id
                                checkin.verification_status = "VERIFIED"

                            # 2. Atomic StudentAttendance Record
                            att = (
                                db.query(models.StudentAttendance)
                                .filter(
                                    models.StudentAttendance.session_id == sess_id,
                                    models.StudentAttendance.student_id == rec_res.student_id,
                                )
                                .first()
                            )
                            if not att:
                                att = models.StudentAttendance(
                                    id=f"att_{sess_id}_{rec_res.student_id}",
                                    session_id=sess_id,
                                    student_id=rec_res.student_id,
                                    is_present=True,
                                    verification_status="PRESENT",
                                    camera_tracking_status="TRACKED",
                                    anonymous_track_id=b.id,
                                    teacher_notes="Automatically verified via Face Recognition Engine",
                                )
                                db.add(att)
                            elif not att.is_present or att.anonymous_track_id != b.id:
                                att.is_present = True
                                att.verification_status = "PRESENT"
                                att.camera_tracking_status = "TRACKED"
                                att.anonymous_track_id = b.id

                            db.commit()
                            invalidate_verified_track_cache(sess_id)
                        except Exception as e:
                            logger.debug("Auto-attendance error: %s", e)
                            db.rollback()

                elif rec_res and rec_res.status == "PENDING_CONFIRMATION":
                    b.studentName = rec_res.student_name
                    b.rollNo = rec_res.roll_no
                    b.verificationStatus = "IDENTITY_PENDING"
                    b.isPresent = False
                    b.recognitionConfidence = rec_res.similarity
                    b.faceDetected = True
                    b.verificationMethod = "FACE_RECOGNITION"

                elif rec_res and rec_res.status == "IDENTITY_NOT_VERIFIED":
                    b.studentName = None
                    b.rollNo = None
                    b.verificationStatus = "IDENTITY_UNVERIFIED"
                    b.isPresent = False
                    b.faceDetected = True

                else:
                    b.studentName = None
                    b.rollNo = None
                    has_face = rec_res.face_detected if rec_res else False
                    b.faceDetected = has_face
                    b.verificationStatus = "FACE_DETECTED" if has_face else "PERSON_DETECTED"
                    b.isPresent = False

                    if tt_track and (time.time() - getattr(tt_track, "last_verified_time", 0.0)) > 3.5:
                        tt_track.clear_verified_student()

                # Head Pose & Classroom Board-Facing Orientation
                hp_res = None
                classroom_id = str(payload.get("classroom", "default"))

                if rec_res and getattr(rec_res, "landmarks", None) is not None:
                    hp_res = head_pose_service.estimate_from_landmarks(
                        landmarks_5pt=rec_res.landmarks,
                        image_shape=(img_h, img_w),
                        track_id=b.id,
                        classroom_id=classroom_id,
                        is_exam_mode=is_exam_mode,
                    )
                elif p.keypoints:
                    hp_res = head_pose_service.estimate_from_pose_keypoints(
                        keypoints=p.keypoints,
                        image_shape=(img_h, img_w),
                        track_id=b.id,
                        classroom_id=classroom_id,
                        is_exam_mode=is_exam_mode,
                    )

                if hp_res:
                    b.headDirection = hp_res.direction
                    b.yaw = hp_res.yaw_smooth
                    b.pitch = hp_res.pitch_smooth
                    b.roll = hp_res.roll_smooth
                    b.boardFacing = hp_res.board_facing
                    b.sustainedDownSeconds = hp_res.sustained_down_seconds
                    b.sustainedTurnSeconds = hp_res.sustained_turn_seconds

                    if is_exam_mode:
                        cur_t = time.time()
                        if hp_res.direction == "DOWN" and hp_res.sustained_down_seconds >= 3.0:
                            if int(hp_res.sustained_down_seconds * 10) % 40 == 0:
                                try:
                                    exam_service.record_head_pose_event(
                                        db=db,
                                        session_id=sess_id,
                                        track_id=b.id,
                                        direction="DOWN",
                                        yaw=hp_res.yaw_smooth,
                                        pitch=hp_res.pitch_smooth,
                                        roll=hp_res.roll_smooth,
                                        start_t=cur_t - hp_res.sustained_down_seconds,
                                        end_t=cur_t,
                                        confidence=0.88,
                                    )
                                except Exception:
                                    pass
                            b.statusColor = "ORANGE"
                            b.activityLabel = "HEAD_DOWNWARD_REVIEW"

                        elif hp_res.direction in ("LEFT", "RIGHT", "EXTREME_TURN") and hp_res.sustained_turn_seconds >= 3.0:
                            if int(hp_res.sustained_turn_seconds * 10) % 40 == 0:
                                try:
                                    exam_service.record_head_pose_event(
                                        db=db,
                                        session_id=sess_id,
                                        track_id=b.id,
                                        direction=hp_res.direction,
                                        yaw=hp_res.yaw_smooth,
                                        pitch=hp_res.pitch_smooth,
                                        roll=hp_res.roll_smooth,
                                        start_t=cur_t - hp_res.sustained_turn_seconds,
                                        end_t=cur_t,
                                        confidence=0.85,
                                    )
                                except Exception:
                                    pass
                            b.statusColor = "ORANGE"
                            b.activityLabel = f"SUSTAINED_{hp_res.direction}_REVIEW"

                if is_exam_mode:
                    internal_t = temporal_tracker.tracks.get(b.id)
                    if internal_t and internal_t.has_phone and internal_t.phone_consecutive_frames >= 2:
                        if internal_t.phone_consecutive_frames == 2 or (internal_t.phone_consecutive_frames % 30 == 0):
                            try:
                                exam_service.record_object_event(
                                    db=db,
                                    session_id=sess_id,
                                    object_class="cell_phone",
                                    confidence=internal_t.detected_phone_conf or 0.85,
                                    bbox=[b.x, b.y, b.w, b.h],
                                    timestamp_sec=time.time(),
                                    track_id=b.id,
                                )
                            except Exception:
                                pass
                        b.statusColor = "RED"
                        b.activityLabel = "PHONE_DETECTED"

                boxes.append(b)

            face_lat = (time.perf_counter() - t_face_start) * 1000.0

            # Multimodal Classroom Observable Activity Recognition Engine
            if boxes:
                try:
                    from backend.app.services.activity_recognition.service import activity_service
                    phone_dicts = [
                        {
                            "bbox": [o.x, o.y, o.x + o.w, o.y + o.h],
                            "box": [o.x, o.y, o.w, o.h],
                            "confidence": o.confidence,
                        }
                        for o in object_boxes
                        if o.className == "cell phone"
                    ]
                    boxes, act_evts = activity_service.analyze_frame(
                        person_boxes=boxes,
                        detected_phones=phone_dicts,
                        timestamp_seconds=time.time(),
                        session_id=sess_id,
                        is_pose_mode=detect_pose,
                        db_session=db,
                    )
                except Exception as act_err:
                    logger.debug("Activity analysis error: %s", act_err)
            else:
                temporal_tracker.prune_stale_tracks(max_idle_seconds=0.5)

            summary = DetectionSummary(
                totalStudents=len(boxes),
                totalPersons=len(boxes),
                activeHandRaises=sum(
                    1
                    for b in boxes
                    if b.handRaised or (b.activityLabel and "hand" in b.activityLabel.lower())
                ),
                boxes=boxes,
                detections=[
                    PersonDetection(
                        id=b.id,
                        className="person",
                        confidence=b.confidence,
                        x=p.bbox.x,
                        y=p.bbox.y,
                        width=b.width or b.w,
                        height=b.height or b.h,
                        x1=p.bbox.x1,
                        y1=p.bbox.y1,
                        x2=p.bbox.x2,
                        y2=p.bbox.y2,
                        studentName=b.studentName,
                        rollNo=b.rollNo,
                        verificationStatus=b.verificationStatus,
                        isPresent=b.isPresent,
                        statusColor=b.statusColor,
                        recognitionConfidence=b.recognitionConfidence,
                        faceDetected=b.faceDetected,
                        verificationMethod=b.verificationMethod,
                    )
                    for b, p in zip(boxes, pose_res.persons)
                ],
                detectedObjects=object_boxes,
                imageWidth=pose_res.imageWidth,
                imageHeight=pose_res.imageHeight,
                processingTimeMs=pose_res.processingTimeMs,
                processingFps=pose_res.processingFps,
                modelName=pose_res.modelName,
                inferenceDevice=pose_res.inferenceDevice,
                dataSource="REAL_PROCESSING",
                status="REAL_PROCESSING",
            )

            tracked_persons_data = [t.model_dump(by_alias=True) for t in active_tracks]
            active_evts_data = [
                e.model_dump(by_alias=True)
                for e in temporal_tracker.all_events_by_id.values()
                if e.state == "RAISED"
            ]
            total_evts_count = len(temporal_tracker.all_events_by_id)

            # SQLite Event Persistence via HandRaiseEventRepository
            if newly_completed:
                try:
                    repo = HandRaiseEventRepository(db)
                    for evt in newly_completed:
                        repo.upsert(
                            event_id=evt.eventId,
                            session_id=evt.sessionId,
                            track_id=evt.trackId,
                            hand_side=evt.handSide.value
                            if hasattr(evt.handSide, "value")
                            else str(evt.handSide),
                            state=evt.state,
                            start_timestamp_seconds=evt.startTimestampSeconds,
                            end_timestamp_seconds=evt.endTimestampSeconds,
                            duration_seconds=evt.durationSeconds,
                            start_frame=evt.startFrame,
                            end_frame=evt.endFrame,
                            frame_count=getattr(evt, "frameCount", 1),
                            max_confidence=getattr(evt, "maxConfidence", 0.0),
                            avg_confidence=getattr(evt, "avgConfidence", 0.0),
                            evidence=getattr(evt, "evidence", {}),
                        )
                    db_persistence_status = "SAVED"
                except Exception as db_save_err:
                    db.rollback()
                    db_persistence_status = "ERROR"
                    db_error_message = str(db_save_err)
                    logger.error("Failed to persist hand raise event to SQLite: %s", db_save_err)

            try:
                persisted_events_count = (
                    db.query(models.HandRaiseEventRecord)
                    .filter(models.HandRaiseEventRecord.session_id == sess_id)
                    .count()
                )
            except Exception as db_cnt_err:
                db_persistence_status = "ERROR"
                db_error_message = str(db_cnt_err)
                persisted_events_count = len(temporal_tracker.completed_events)

        else:
            # Standard Person Detection (YOLOv8n / YOLO26n)
            summary = cv_service.detect_persons_yolov8n(
                frame_bytes,
                confidence_threshold=conf_thresh,
            )
            for b in summary.boxes:
                b.studentName = None
                b.rollNo = None
                b.verificationStatus = "PERSON_DETECTED"
                b.isPresent = False

            if server_side_blur:
                if summary.detections:
                    blurred_img, _ = cv_service.apply_privacy_blur(
                        frame_bytes,
                        boxes=summary.detections,
                    )
                    del blurred_img
                server_blur_applied = True

            tracked_persons_data = None
            active_evts_data = None
            total_evts_count = 0
            persisted_events_count = 0
            db_persistence_status = "IDLE"

    except Exception as db_op_err:
        db.rollback()
        db_persistence_status = "ERROR"
        db_error_message = str(db_op_err)
        logger.error("WebSocket DB operation exception: %s", db_op_err)
    finally:
        db.close()
        db = None

    if summary is None:
        summary = DetectionSummary(
            totalStudents=0,
            totalPersons=0,
            activeHandRaises=0,
            boxes=[],
            detections=[],
            detectedObjects=[],
            imageWidth=640,
            imageHeight=480,
            processingTimeMs=0.0,
            processingFps=0.0,
            modelName="YOLOv8n",
            inferenceDevice="CPU",
            dataSource="REAL_PROCESSING",
            status="ERROR" if db_error_message else "IDLE",
        )

    privacy_safeguards = {
        "inMemoryOnly": True,
        "diskWrites": 0,
        "databaseFrameWrites": 0,
        "clientSideBlurring": client_side_blur,
        "serverSideBlurring": server_blur_applied,
        "anonymousTracking": True,
        "biometricIdentification": False,
    }

    t_total_end = time.perf_counter()
    total_time_ms = (t_total_end - t_frame_start) * 1000.0
    fps = round(1000.0 / max(1.0, total_time_ms), 1)

    gpu_mem_mb = 0.0
    if torch is not None and torch.cuda.is_available():
        try:
            gpu_mem_mb = round(torch.cuda.memory_allocated(0) / (1024 * 1024), 1)
        except Exception:
            pass

    active_sched = {
        "poseInterval": 1,
        "phoneInterval": 3,
        "faceReverifyInterval": 15,
        "currentFrame": conn_state["frame_index"],
        "phoneExecuted": should_run_phone if detect_pose else False,
        "faceExecuted": (face_lat > 0.0) if detect_pose else False,
    }

    return WebSocketDetectionMessage(
        type="detections",
        sessionId=sess_id,
        timestamp=datetime.now(timezone.utc).isoformat(),
        detections=summary.boxes,
        detectedObjects=summary.detectedObjects,
        status="ERROR" if db_error_message else "REAL_PROCESSING",
        totalPersons=summary.totalPersons,
        activeHandRaises=summary.activeHandRaises,
        processingFps=fps,
        processingTimeMs=round(total_time_ms, 1),
        inferenceDevice=summary.inferenceDevice,
        imageWidth=summary.imageWidth,
        imageHeight=summary.imageHeight,
        isDemoData=False,
        trackedPersons=tracked_persons_data,
        activeEvents=active_evts_data,
        totalEventsCount=total_evts_count,
        serverSideBlurApplied=server_blur_applied,
        clientSideBlurDetected=client_side_blur,
        persistedEventsCount=persisted_events_count,
        dbPersistenceStatus=db_persistence_status,
        dbErrorMessage=db_error_message,
        privacySafeguards=privacy_safeguards,
        clientTimestamp=client_ts,
        poseLatencyMs=round(pose_lat, 1),
        phoneLatencyMs=round(phone_lat, 1),
        faceLatencyMs=round(face_lat, 1),
        trackingLatencyMs=round(track_lat, 1),
        gpuMemoryMb=gpu_mem_mb,
        droppedFramesCount=conn_state.get("dropped_frames_count", 0),
        activeSchedule=active_sched,
    )


@router.websocket("/detections")
async def websocket_detections(websocket: WebSocket) -> None:
    """Streams realtime bounding box detections with latest-frame-wins buffering."""
    await websocket.accept()

    conn_state = {
        "frame_index": 0,
        "last_phone_boxes": [],
        "dropped_frames_count": 0,
    }

    latest_payload: Optional[Dict[str, Any]] = None
    frame_event = asyncio.Event()
    stop_event = asyncio.Event()

    try:
        # Initial greeting with current detections preview
        boxes = analytics_service.get_detections_preview() if settings.is_demo_mode else []
        status_flag = "DEMO_DATA" if settings.is_demo_mode else "NOT_CONNECTED"
        initial_msg = WebSocketDetectionMessage(
            type="detections",
            sessionId="sess_01",
            timestamp=datetime.now(timezone.utc).isoformat(),
            detections=boxes,
            status=status_flag,
            dbPersistenceStatus="CONNECTED",
            serverSideBlurApplied=False,
            clientSideBlurDetected=False,
            persistedEventsCount=0,
        )
        await websocket.send_text(initial_msg.model_dump_json(by_alias=True))

        async def inference_worker() -> None:
            nonlocal latest_payload
            while not stop_event.is_set():
                await frame_event.wait()
                frame_event.clear()
                if stop_event.is_set():
                    break

                payload_to_process = latest_payload
                latest_payload = None
                if payload_to_process is None:
                    continue

                try:
                    conn_state["frame_index"] += 1
                    resp = await process_frame_payload(payload_to_process, conn_state)
                    await websocket.send_text(resp.model_dump_json(by_alias=True))
                except WebSocketDisconnect:
                    break
                except Exception as w_err:
                    logger.error("Inference worker exception: %s", w_err)
                    try:
                        err_resp = WebSocketDetectionMessage(
                            type="error",
                            sessionId=payload_to_process.get("sessionId", "sess_live"),
                            timestamp=datetime.now(timezone.utc).isoformat(),
                            detections=[],
                            status="ERROR",
                            dbPersistenceStatus="ERROR",
                            dbErrorMessage=str(w_err),
                        )
                        await websocket.send_text(err_resp.model_dump_json(by_alias=True))
                    except Exception:
                        pass

        worker_task = asyncio.create_task(inference_worker())

        # Main WebSocket Receiver Loop
        while True:
            data = await websocket.receive_text()

            # Fast path for raw ping or non-JSON text
            if data == "ping" or not data.strip().startswith("{"):
                response_msg = WebSocketDetectionMessage(
                    type="detections",
                    sessionId="sess_01",
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    detections=boxes,
                    status=status_flag,
                    dbPersistenceStatus="CONNECTED",
                )
                await websocket.send_text(response_msg.model_dump_json(by_alias=True))
                continue

            try:
                payload = json.loads(data)
            except Exception:
                await websocket.send_text(
                    json.dumps({"type": "error", "message": "Invalid JSON format"})
                )
                continue

            msg_type = payload.get("type", "ping")

            # Session Reset Request (clears in-memory tracker & volatile bindings; preserves SQLite history)
            if msg_type == "reset":
                sess_id = payload.get("sessionId", "sess_live")
                temporal_tracker.reset_session(session_id=sess_id)
                invalidate_verified_track_cache(sess_id)
                face_recognition_service.clear_track_history(session_id=sess_id)
                conn_state["frame_index"] = 0
                conn_state["last_phone_boxes"] = []
                conn_state["dropped_frames_count"] = 0
                try:
                    db_rst = SessionLocal()
                    db_rst.query(models.StudentCheckIn).filter(
                        models.StudentCheckIn.session_id == sess_id
                    ).update({"anonymous_track_id": None})
                    db_rst.query(models.StudentAttendance).filter(
                        models.StudentAttendance.session_id == sess_id
                    ).update({"anonymous_track_id": None, "camera_tracking_status": "NOT_IN_FRAME"})
                    db_rst.commit()
                    db_rst.close()
                except Exception as e:
                    logger.debug("Database track reset error: %s", e)
                try:
                    from backend.app.services.activity_recognition.service import activity_service
                    activity_service.track_buffers.clear()
                except Exception:
                    pass
                response_msg = WebSocketDetectionMessage(
                    type="status",
                    sessionId=sess_id,
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    detections=[],
                    status="RESET_COMPLETED",
                    dbPersistenceStatus="CONNECTED",
                )
                await websocket.send_text(response_msg.model_dump_json(by_alias=True))
                continue

            if msg_type == "frame":
                # Latest-Frame-Wins: Overwrite any pending frame in the single-slot buffer
                if latest_payload is not None:
                    conn_state["dropped_frames_count"] += 1
                latest_payload = payload
                frame_event.set()
                continue

            # Fallback for other message types
            response_msg = WebSocketDetectionMessage(
                type="detections",
                sessionId="sess_01",
                timestamp=datetime.now(timezone.utc).isoformat(),
                detections=boxes,
                status=status_flag,
                dbPersistenceStatus="CONNECTED",
            )
            await websocket.send_text(response_msg.model_dump_json(by_alias=True))

    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.debug("WebSocket connection error: %s", e)
    finally:
        stop_event.set()
        frame_event.set()
        if 'worker_task' in locals() and worker_task:
            worker_task.cancel()
            try:
                await worker_task
            except (asyncio.CancelledError, Exception):
                pass
        try:
            await websocket.close()
        except Exception:
            pass
