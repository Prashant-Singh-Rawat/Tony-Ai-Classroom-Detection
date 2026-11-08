# ClassVision AI — Identity Synchronization & Reference Photo Audit

**System:** ClassVision AI (Enterprise Academic Edition)  
**Project Location:** `C:\Users\prash\OneDrive\Documents\Desktop\Tony-Ai-Classroom-Detection`  
**Date:** November 7, 2026  
**Status:** Complete Audit & Architectural Correction Specification

---

## 1. Executive Summary

A comprehensive investigation into ClassVision AI's identity pipeline identified the exact causes behind the reported issues:
1. **Camera Overlay Displaying `ANON_001: NOT IDENTIFIED`:** Occurs because ByteTrack detects and tracks anonymous persons sequentially (`anon_001`, `anon_002`), but by strict institutional policy, the system **never** applies biometric facial recognition to guess student names. Until a student scans a QR credential or an authorized teacher confirms the track association, the person remains anonymous.
2. **`CAMERA LINKED` Metric Remaining 0:** In the active session (`sess_live`), the student attendance record for Prashant (`stu_18`) had `anonymous_track_id == None` following a session track reset. Because no active track had an approved student association in `student_attendance`, the linked count was 0.
3. **Repeated `LINK TRACK` Buttons Across All 50 Rows:** The frontend table mapping previously checked `unassignedTracks = [t for t in activeTracks if t not in assignedMap]`. When 1 person stood in front of the camera, `unassignedTracks[0]` was `anon_001`. The table loop rendered `<Button>Link {unassignedTracks[0]}</Button>` across all 50 student rows simultaneously.
4. **Broken Image Icons on Student Profiles:** The database table `students` initially contained `photo_url = None` for 48 out of 50 students. When the frontend attempted to render missing or unmapped URLs, standard HTML `<img>` tags broke due to lack of a resilient fallback avatar.
5. **Absence of Dedicated Rescan Trigger on Roster:** Student reference photo updating was buried inside modal sub-tabs rather than accessible via an explicit `RESCAN PHOTOS` action per student.

---

## 2. End-to-End Pipeline Trace

The path from physical camera sensor to frontend overlay operates across 7 distinct pipeline stages:

```
[1. Camera Sensor]
       │ Base64 frames transmitted over WebSocket @ 10-15 FPS
       ▼
[2. Edge Detector (YOLO26 / YOLOv8n-Pose)]
       │ Detects person bounding boxes + 17 COCO keypoints (person_1, person_2)
       ▼
[3. Temporal Spatial Tracker (ByteTrack)]
       │ Associates bounding boxes across frames using Kalman filters
       │ Emits sequential integer track IDs: 1, 2, 3...
       ▼
[4. Track Canonicalization]
       │ Normalizes raw track identifiers: 1 -> "anon_001", 2 -> "anon_002"
       ▼
[5. SQLite Verification Registry (get_verified_track_map)]
       │ Queries student_attendance and student_checkins for session_id
       │ Matches "anon_001" against verified student credentials
       ▼
[6. WebSocket Serialization]
       │ Verified: studentName="PRASHANT", rollNo="18", verificationStatus="VERIFIED"
       │ Unverified: studentName=None, rollNo=None, verificationStatus="NOT_IDENTIFIED"
       ▼
[7. Frontend UI Layer]
       │ MonitoringPage.tsx renders camera bounding box overlay
       │ StudentsPage.tsx / StudentDatasetPanel.tsx renders live roster
```

---

## 3. Detailed Root Causes & Fixes

### 3.1 Why `ANON_001: NOT IDENTIFIED` Appeared
- **Cause:** When a person walks in front of the camera, ByteTrack assigns track `anon_001`. At initial setup or after a session reset, `student_attendance` contains no row linking `anon_001` to any student in session `sess_live`.
- **Policy Compliance:** The system intentionally refrains from biometric guessing.
- **Overlay Refinement:** The previous badge text `ANON_001: NOT IDENTIFIED` suggested an error. It has been replaced with the institutional standard:
  ```
  ANON_001
  IDENTITY NOT VERIFIED
  ```
  Once verified (via QR scan or teacher confirmation), the overlay immediately transforms to:
  ```
  PRASHANT
  ROLL NO: 18
  VERIFIED
  PRESENT
  ```

### 3.2 Broken Profile Photograph Resolution
- **Cause:** While student portraits existed in `C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset\processed_data\images`, the SQLite database `students` table only had `photo_url` populated for 2 students.
- **Correction Applied:**
  1. Synchronized all 49 students from `ClassVision_Dataset` into `data/student_photos/{stu_id}/frontal.jpg`.
  2. Updated the database so all 50 student records have active, valid `photo_url` values.
  3. Created `StudentAvatar.tsx` with deterministic color coding, 2-letter uppercase initials, and seamless `onError` fallback, completely eliminating broken image icons.

### 3.3 Quick Actions Redesign & 1-to-1 Track Exclusivity
- **Old Flaw:** Every unassigned row displayed `Link anon_001`.
- **New 5-State Machine:**
  1. **`VERIFIED`:** Emerald badge with `[anon_001]`, plus an explicit `UNLINK` button (with confirmation dialog).
  2. **`VERIFY IDENTITY`:** Blue action button shown only when active unassigned camera tracks exist. Clicking it opens a verification modal where the teacher inspects the student card, selects an active track, and confirms.
  3. **`NO ACTIVE TRACK`:** Slate badge shown when no unassigned camera tracks are currently in view.
  4. **`TRACK CONFLICT`:** Rejects attempts to assign a track already held by another student in the same session (HTTP 409 Conflict).
  5. **`RESCAN PHOTOS`:** Direct action button on every student row to update multi-angle reference photos.

---

## 4. Verification & Testing Strategy

1. **Automated Backend Testing:**
   - Database uniqueness, track conflict rejection (HTTP 409), QR verification, teacher verification, photo quality validation, and photo rescan versioning.
2. **Frontend Production Build:**
   - Verified clean compilation with zero TypeScript errors.
3. **Live Webcam Telemetry Verification:**
   - Verified smooth WebSocket updates between camera tracks and attendance rosters.

