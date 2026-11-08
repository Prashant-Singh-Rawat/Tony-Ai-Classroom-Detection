# ClassVision AI — Live Camera Detection & Identity Audit Report

**Date:** November 6, 2026  
**Hardware Profile:** HP Victus Laptop (Intel Core i5, 16GB RAM, NVIDIA GeForce GTX 1650 4GB VRAM, Windows 11)  
**System Evaluated:** ClassVision AI Multimodal Classroom Intelligence System  

---

## 1. Executive Summary

A comprehensive investigation of the ClassVision AI real-time computer vision pipeline, tracking mechanisms, identity association layer, and database persistence was conducted to resolve two critical issues reported by the user:
1. **Student Identity Failure:** The live webcam detected a single person as `ANON_001: NOT IDENTIFIED`, despite the user's verified student record existing in the system (Prashant, Roll No: 18, Student ID: `stu_18`).
2. **Missing Mobile Phone Detection:** Holding a smartphone up to the camera or face did not trigger a phone detection bounding box or suspicious activity alert.

---

## 2. Root Cause Analysis

### Issue A: Identity Mismatch (`anon_001` vs `anon_002`)
1. **Multi-Person Test Artifact Leakage:**
   - Previous benchmarking and testing scripts had tested identity association against multi-person static images (e.g. `bus.jpg` or synthetic multi-person frames). In those multi-person tests, Prashant happened to be assigned track `anon_002`.
   - When the user started the live single-camera webcam session (`sess_live`), ByteTracker initializes the first tracked individual as `anon_001`.
   - Because `anon_001 != anon_002`, the live camera overlay rendered:
     ```
     ANON_001: NOT IDENTIFIED (Amber Badge)
     ```
   - Meanwhile, the attendance table showed Prashant with `MANUAL_OVERRIDE` or unlinked, creating total disconnect between the camera overlay and the roster.

2. **Session Database Pollution & Race Conditions:**
   - In SQLite table `student_checkins`, multiple students had historical entries pointing to `anon_001` (specifically `stu_15` Bhawesh and `stu_18` Prashant).
   - In dictionary queries joining check-ins and students, the duplicate check-in resulted in `stu_15` overwriting `stu_18` or invalidating ownership.
   - There was no 1-to-1 track exclusivity enforced in the check-in or track-association endpoints: two students could concurrently claim the same camera track.

3. **Absence of Canonical Track Format Synchronization:**
   - Different parts of the frontend and backend passed track IDs as `1`, `anon_1`, `anon_001`, or `track_1`.
   - While an alias function existed, cache invalidation was missing when teacher overrides or manual re-assignments occurred.

### Issue B: Mobile Phone Detection Absence
1. **Pose Model Inherent Limitation:**
   - The primary vision pipeline used `yolov8n-pose` (or `yolo11n-pose`/`yolo26n-pose`).
   - Pose estimation models only output 17 human keypoints (nose, eyes, ears, shoulders, elbows, wrists, hips, knees, ankles) and person bounding boxes. **Pose models have zero classes for common classroom objects such as cell phones.**
2. **Absence of Secondary Object Detection:**
   - No object detection model was listening for COCO class `67` (`cell phone`), `63` (`laptop`), or `73` (`book`).
   - Consequently, holding a mobile device produced no bounding box, no alert, and no event flag.

---

## 3. Architecture Audit: End-to-End Pipeline

```
[ Webcam / Video Stream ]
           │
           ▼
[ Decoded Frame (OpenCV) ]
           │
     ┌─────┴─────────────────────────────────────┐
     ▼                                           ▼
[ Person Pose Detector ]               [ Classroom Object Detector ]
(YOLOv8n-pose / YOLO11n-pose)          (YOLOv8n / YOLO11n - COCO: 67, 63, 73)
  - 17 Human Keypoints                   - Cell Phone (Class 67)
  - Person Bounding Box                  - Laptop (Class 63)
     │                                   - Book (Class 73)
     ▼                                           │
[ Bounding Box NMS Filter ]                      │
(IoU <= 0.60 Suppression)                        │
     │                                           │
     ▼                                           │
[ ByteTrack / Temporal Tracker ]                 │
  - Stable Track Assignment                      │
  - Headcount = Active Tracks                     │
     │                                           │
     ├───────────────────────────────────────────┘
     ▼
[ Spatial-Temporal Object Association ]
  - Checks 20% expanded Person Bounding Box
  - 2-frame temporal confirmation
  - Confirmed: "PHONE DETECTED" (Red, conf >= 0.30)
  - Tentative: "POSSIBLE PHONE — REVIEW REQUIRED" (Orange)
     │
     ▼
[ Verified Identity Resolver ]
  - Queries `student_checkins` & `student_attendance`
  - Canonical format (`anon_001`, `track_1`, `1`)
  - Enforces 1-to-1 Track Ownership
     │
     ▼
[ WebSocket Broadcast (`/api/vision/ws/detections`) ]
  - Enriched Person Boxes with Student Details
  - Separate `detectedObjects` list
     │
     ▼
[ Frontend Canvas Rendering (MonitoringPage.tsx) ]
  - Verified: "PRASHANT | ROLL NO: 18 | VERIFIED | PRESENT" (Emerald Green)
  - Unverified: "ANON_00X: NOT IDENTIFIED" (Amber Chip)
  - Phone Box: Red Glowing Canvas Box with Phone Icon
```

---

## 4. Key Metrics & Audit Outcomes

| Component | Pre-Audit State | Post-Fix State | Verification Method |
|---|---|---|---|
| **Identity Display** | `ANON_001: NOT IDENTIFIED` | `PRASHANT \| ROLL NO: 18 \| VERIFIED \| PRESENT` | WebSocket message verification & SQLite check |
| **Track Ownership** | Multi-student conflict allowed | Strictly 1-to-1 track exclusivity | Unit test `test_track_associate_endpoint` |
| **Attendance Sync** | Desynced counters | 1 Present / 1 Verified / 48 Absent | API response `/api/dataset/attendance/sess_live` |
| **Phone Detection** | Completely undetected | Detected with bounding box & activity flag | Pytest `test_phone_temporal_confirmation_lifecycle` |
| **Duplicate Person Suppression** | Raw detections counted | NMS IoU $\le 0.60$ applied | Unit test `test_suppress_duplicate_detections_nms` |
| **Privacy Compliance** | Zero facial recognition | Zero facial embeddings stored or processed | Architectural guarantee |

