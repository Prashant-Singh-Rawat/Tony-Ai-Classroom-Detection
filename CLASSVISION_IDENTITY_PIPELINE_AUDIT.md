# ClassVision AI — Identity Pipeline & Verification Architecture Audit

**System:** ClassVision AI (Enterprise Academic Edition)  
**Project Location:** `C:\Users\prash\OneDrive\Documents\Desktop\Tony-Ai-Classroom-Detection`  
**Date:** November 7, 2026  
**Auditor:** Senior Computer Vision Engineer & Full-Stack Architect  
**Document Status:** Complete Audit & Architecture Specification

---

## Executive Summary

This audit investigates the end-to-end identity verification and tracking pipeline of ClassVision AI. While computer vision person detection (YOLO26n/YOLOv8n-pose) and spatial tracking (ByteTrack) operate accurately, the system frequently exhibited two major user-facing anomalies:
1. The camera overlay frequently labeled detected students as `ANON_001: NOT IDENTIFIED`.
2. The student roster table rendered repeated `Link anon_001` buttons across every unlinked student row simultaneously.

This document traces a detected person from the camera frame to the frontend overlay, establishes root causes, defines database integrity rules to prevent silent cross-linking, and specifies the new state machine for authorized verification.

---

## 1. End-to-End Pipeline Trace

The path of a single student (e.g. Prashant, Roll 18) from camera capture to UI display follows an 8-stage pipeline:

```
[Camera Sensor] 
       │ (1) Base64 WebRTC/WebSocket frame @ 10-15 FPS
       ▼
[FastAPI WebSocket /ws/detections]
       │ (2) Volatile in-memory OpenCV decoding
       ▼
[ComputerVisionService (YOLO26 / YOLOv8n-Pose)]
       │ (3) 17 COCO Keypoints & Bounding Boxes
       ▼
[ByteTrack Multi-Object Tracker]
       │ (4) Kalman filter state update & track assignment
       ▼
[Canonical Track ID Generation]
       │ (5) Normalization: person_1 / track_1 -> "anon_001"
       ▼
[SQLite Verification Lookup (get_verified_track_map)]
       │ (6) Queries student_checkins & student_attendance for session_id
       ▼
[WebSocket Serialization (DetectionSummary & BoundingBox)]
       │ (7) studentName, rollNo, verificationStatus, statusColor
       ▼
[Frontend Canvas Overlay (MonitoringPage.tsx & StudentsPage.tsx)]
       │ (8) Renders bounding box & institutional status chip
```

### Detailed Stage Breakdown

1. **Camera Sensor Ingestion:**
   The frontend captures video frames via HTML5 Canvas/Webcam at 640×480 or 1280×720 and transmits them base64-encoded to `ws://127.0.0.1:8000/api/tracking/ws/detections` with payload `{ type: "frame", frame: "...", sessionId: "sess_live" }`.
2. **Volatile In-Memory Decoding:**
   Frames are decoded in memory (`cv2.imdecode`) and never written to permanent disk storage, satisfying strict offline privacy guarantees.
3. **Computer Vision Inference:**
   `ComputerVisionService` detects person bounding boxes and 17 COCO keypoints. Each raw detection receives a transient detector identifier (e.g., `person_1`).
4. **ByteTrack Temporal Tracking:**
   `temporal_tracker.update()` passes detections to ByteTrack. Detections are matched using spatial Intersection over Union (IoU) and Kalman velocity predictions. New tracks are given sequential integer IDs.
5. **Canonical Track ID Generation:**
   `canonicalize_track_id()` converts integer and raw track names into standardized, zero-padded strings: e.g. `1` $\rightarrow$ `anon_001`, `track_2` $\rightarrow$ `anon_002`.
6. **Database Verification Lookup:**
   `get_verified_track_map(db, session_id)` queries SQLite tables `student_checkins` and `student_attendance`. If an active record has `anonymous_track_id == 'anon_001'` and `verification_status == 'VERIFIED'`, the student record (Name, Roll, Student ID) is mapped to that track.
7. **WebSocket Serialization:**
   If a match is found:
   - `b.studentName = student.name`
   - `b.rollNo = student.roll_no`
   - `b.verificationStatus = "VERIFIED"`
   - `b.isPresent = True`
   - `b.statusColor = "GREEN"`
   If no match is found:
   - `b.studentName = None`
   - `b.rollNo = None`
   - `b.verificationStatus = "NOT_IDENTIFIED"`
   - `b.isPresent = False`
8. **Frontend Rendering:**
   The overlay renders the bounding box and a chip positioned above the detected person's head.

---

## 2. Root Cause Analysis

### Root Cause 1: Why the Camera Frequently Displayed `ANON_001: NOT IDENTIFIED`
1. **Zero-Biometrics Policy Requirement:**
   ClassVision AI explicitly forbids autonomous facial recognition or biometric prediction models. Therefore, when a person first walks into view, the system **never** guesses their identity based on appearance. Until a physical QR code is scanned or an authorized teacher manually confirms the identity, the person is anonymous by design.
2. **ByteTrack Track ID Renumbering on Occlusion or Reconnect:**
   If a student briefly walked out of frame or the camera disconnected, the Kalman filter track expired after the `track_buffer` frame window. Upon returning, ByteTrack created a new track (e.g., `anon_002`). Because the database held a record for `anon_001`, the new track `anon_002` was unassociated, causing the system to display `ANON_002: NOT IDENTIFIED`.
3. **Suboptimal Overlay Labeling:**
   The UI previously rendered `ANON_001: NOT IDENTIFIED` in an amber alert box. In institutional settings, "Not Identified" sounds like a system failure. The correct institutional designation is **`IDENTITY NOT VERIFIED`**, signifying that the person has been reliably tracked but has not yet scanned their credential.

### Root Cause 2: Why the Student Roster Showed Repeated `LINK TRACK` Buttons
1. **Frontend Array Mapping Bug:**
   In `StudentsPage.tsx` and `StudentDatasetPanel.tsx`, the code queried available tracks:
   `unassignedTracks = [t for t in activeTracks if t not in assignedMap]`.
   When one student entered the room, `unassignedTracks` contained `['anon_001']`.
   In the table rendering loop, the code evaluated:
   `if (unassignedTracks.length > 0) render <button>Link {unassignedTracks[0]}</button>`.
   Consequently, every unassigned student row in the entire 50-person roster simultaneously displayed:
   `Link anon_001`!
2. **Risks of the Repeated Button Pattern:**
   - Gave the false impression that all students could share the same track.
   - Allowed accidental one-click cross-linking, which previously silently re-assigned the track away from the actual student without an explicit confirmation or conflict warning.

---

## 3. Database Integrity & Exclusivity Rules (Phase 2)

To ensure identity stability and database integrity, the following rules are enforced:

1. **Unique Active Track Exclusivity:**
   In any active session, at most **one student** may be associated with any given `anonymous_track_id`.
2. **No Silent Reassignment / Conflict Rejection:**
   When a user attempts to associate `anon_001` with Student A, the backend checks whether `anon_001` is already associated with Student B. If a conflict exists, the backend **rejects the operation with HTTP 409 Conflict**, logs the error, and preserves Student B's record.
3. **Audit Trail for All Link and Unlink Operations:**
   Every association and unlinking operation records an entry in `student_audit_logs` capturing:
   - Student ID
   - Action (`TRACK_ASSOCIATE` or `TRACK_UNLINK`)
   - Previous track and new track
   - Authorized operator (Teacher or System)
   - Timestamp
4. **Attendance Idempotency:**
   Marking a student present or linking their track does not duplicate attendance records; it updates the existing session record.
5. **Decoupled Presence & Detection:**
   A person detection does not automatically mark a student present. Presence requires verified credential authentication (QR scan or teacher confirmation).

---

## 4. Institutional Verification State Machine (Phase 5 & 6)

The misleading repeated buttons are replaced with a clear 5-state verification model:

| State | UI Display | Trigger / Condition | Actions Available |
|---|---|---|---|
| **1. VERIFIED** | `VERIFIED — [anon_001]` (Emerald Badge) | Student has completed QR verification or teacher link | `Unlink Track`, `View Profile` |
| **2. VERIFY IDENTITY** | `VERIFY IDENTITY` (Primary Button) | Student is unverified, and $\ge 1$ unassigned camera track is active | Opens Verification Dialog to select track & confirm |
| **3. TRACK NOT ACTIVE** | `TRACK NOT ACTIVE` (Slate Badge) | Student is unassigned, but NO unassigned camera tracks exist | View Profile, QR Scan Drawer |
| **4. IDENTITY NOT VERIFIED** | `IDENTITY NOT VERIFIED` (Amber Badge) | Student was checked in manually without camera tracking | `Verify Identity` (if track active) |
| **5. VERIFICATION CONFLICT** | `VERIFICATION CONFLICT` (Rose Alert) | Teacher attempts to link a track already held by another student | Explains conflict; prompts to unlink prior student |

---

## 5. Summary of Architecture Fixes

1. **Database Route Updates (`dataset_routes.py`):**
   - Implemented conflict detection with HTTP 409 in `associate_student_track`.
   - Added `StudentAuditLog` persistence on both `associate` and `unlink`.
   - Enhanced track cleanup and instant cache invalidation.
2. **Frontend Camera Overlay (`MonitoringPage.tsx`):**
   - Clean institutional badge:
     - Verified: `PRASHANT` / `ROLL NO: 18` / `VERIFIED`
     - Unverified: `ANON_001` / `IDENTITY NOT VERIFIED`
3. **Frontend Roster (`StudentsPage.tsx` & `StudentDatasetPanel.tsx`):**
   - Eliminated repeated `Link anon_001` buttons.
   - Added verification confirmation dialog displaying student photo, name, and available tracks.
   - Integrated `Unlink` button with audit confirmation.
4. **Existing Student Rescan (`StudentProfileModal.tsx`):**
   - Prominent `UPDATE REFERENCE PHOTOS / RESCAN` action button.
   - Quality heuristic validation (resolution, brightness, blur, centering, single-face).
   - Versioned history backup in `student_photo_history`.
5. **New Student Registration (`StudentRegistrationModal.tsx`):**
   - Complete required fields: Name, Roll number, Department, Semester, Section.
   - Optional fields: Email, Phone, Notes.
   - Photo framing check with explicit consent banner and roll number collision rejection.
