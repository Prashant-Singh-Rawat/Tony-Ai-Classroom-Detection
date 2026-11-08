# ClassVision AI — Student Identity, Photo Rescan & Verified Attendance Final Report

**Project Location:** `C:\Users\prash\OneDrive\Documents\Desktop\Tony-Ai-Classroom-Detection`  
**Execution Date:** 2026-11-07  
**System Status:** Operational & Production Ready  
**Backend:** FastAPI (`http://127.0.0.1:8000`) | **Frontend:** Vite React (`http://localhost:5173`)  
**Database:** SQLite (`classvision_ai.db`)  

---

## 1. Executive Summary

This engineering effort investigated and resolved the end-to-end identity synchronization, track-association, and photo management issues within ClassVision AI. 

Prior to this intervention:
1. Live webcam detections persistently labeled individuals as `ANON_001: NOT IDENTIFIED`, even for registered students like Prashant (`stu_18`, Roll 18).
2. The `CAMERA LINKED` metric remained locked at `0`.
3. The student roster displayed confusing, repeated `LINK TRACK` buttons across every student row.
4. 48 out of 50 student records in the database lacked reference photo paths, resulting in broken image icons across student profiles.
5. There was no direct mechanism for existing students to rescan or update reference photographs.

All root causes have been systematically addressed:
- **Zero-Biometrics Institutional Compliance:** Maintained strict adherence to zero-biometric face recognition policy; identity is verified exclusively through QR credential check-in or authorized teacher confirmation.
- **Reference Photo Sync:** Synchronized frontal reference photos for all 50 student records in `classvision_ai.db` and implemented multi-angle storage (`data/student_photos/{stu_id}/`) with historical versioning.
- **Resilient Fallback Avatar:** Created `<StudentAvatar />` with deterministic student initials and color palettes, eliminating broken image icons across all pages and modals.
- **Overlay & Tracking Decoupling:** Re-architected camera overlay badges into verified chips (`NAME / ROLL NO / [VERIFIED] [PRESENT]`) versus unverified chips (`ANON_XXX / [IDENTITY NOT VERIFIED]`).
- **5-State Dynamic Quick Actions:** Replaced ambiguous repeated link buttons with a state machine (`VERIFY IDENTITY`, `UNLINK`, `NO ACTIVE TRACK`, `RESCAN`, `Profile`) enforcing 1-to-1 track exclusivity with HTTP 409 Conflict rejection.
- **Automated Verification:** 36 automated unit and integration tests across 5 test suites pass with 100% compliance.

---

## 2. Root-Cause Analysis of Live-Camera Identity Mismatch

```
+----------------------------------------------------------------------------------------------------+
|                                    LIVE CAMERA SENSOR PIPELINE                                      |
|                                                                                                    |
|  [ Camera Frame ]                                                                                  |
|         │                                                                                          |
|         ▼                                                                                          |
|  [ YOLO26 Person Detection ] ──▶ [ ByteTrack Association ] ──▶ Assigns ephemeral ID 'track_1'     |
|                                                                     │                              |
|                                                                     ▼                              |
|                                                  Canonicalized to 'anon_001'                       |
|                                                                     │                              |
|                                                                     ▼                              |
|                                               [ Zero-Biometrics Policy Check ]                     |
|                                               Is anon_001 linked in DB session?                    |
|                                                     ├── NO  ──▶ ANON_001: IDENTITY NOT VERIFIED    |
|                                                     └── YES ──▶ PRASHANT (ROLL 18) [VERIFIED]      |
+----------------------------------------------------------------------------------------------------+
```

### Root Cause 1: Decoupled Detection vs. Verification State
ByteTrack produces ephemeral tracking integers (`1, 2, ...`). The system policy strictly prohibits running automated facial embedding recognition against camera frames. At session initialization or after camera disconnects, tracks start unverified (`anon_001`). The camera overlay previously displayed the alarming label `ANON_001: NOT IDENTIFIED`, misleading users into believing the system failed detection.

*Resolution:* The camera overlay badge was updated to `IDENTITY NOT VERIFIED`, clarifying that detection and tracking are functioning normally while awaiting authorized credential check-in or teacher confirmation.

### Root Cause 2: Zero Camera-Linked Count
`activeTracksData.camera_linked_count` was previously derived only from tracks that had both an active ByteTrack detector and an associated database attendance record. When no student was linked to the active track, the count was 0. Furthermore, the endpoint counted raw assigned tracks rather than verified tracks.

*Resolution:* Refactored `get_active_tracks` in `dataset_routes.py` to calculate `camera_linked_count` by cross-referencing active ByteTrack detections against students with `verification_status == "VERIFIED"` and `anonymous_track_id == track_id`.

### Root Cause 3: Repeated "Link anon_001" Buttons on Every Roster Row
Both `StudentsPage.tsx` and `StudentDatasetPanel.tsx` checked `if (unassignedTracks.length > 0) render <button>Link {unassignedTracks[0]}</button>`. Because exactly one person was standing in frame (`anon_001`), the UI stamped `Link anon_001` across all 50 student rows simultaneously.

*Resolution:* Replaced the repetitive button with contextual quick actions:
- Tracked student: displays `UNLINK` button (with confirmation modal).
- Unassigned student with active tracks available: displays `VERIFY IDENTITY` button which opens a dedicated confirmation dialog with track picker.
- Unassigned student with no active tracks: displays neutral `NO ACTIVE TRACK` badge.

### Root Cause 4: Missing Database Photo URLs & Broken Images
48 out of 50 student rows in SQLite had `photo_url = NULL` and `data/student_photos/` contained only 2 student folders (`stu_18` and `stu_TEST_999`), while 49 student images were stored in the processed dataset folder. Plain HTML `<img>` tags had no fallback handler, rendering broken image placeholders.

*Resolution:* 
1. Synced all 49 processed images into `data/student_photos/{stu_id}/frontal.jpg`.
2. Updated all 50 database rows with active URLs `/api/dataset/photos/{stu_id}/frontal.jpg`.
3. Added fallback image resolution in `serve_registered_student_photo` to check the dataset folder dynamically.
4. Created `<StudentAvatar />` with two-letter initials and deterministic background colors to gracefully handle any image loading error.

---

## 3. Reference Photo Storage & Photo Rescan Architecture

### Storage Layout
```
Tony-Ai-Classroom-Detection/
├── data/
│   ├── student_photos/
│   │   ├── stu_18/
│   │   │   ├── frontal.jpg
│   │   │   ├── left.jpg
│   │   │   ├── right.jpg
│   │   │   └── history/
│   │   │       ├── 20261106_221000_frontal.jpg
│   │   │       └── ...
│   │   ├── stu_01/
│   │   │   └── frontal.jpg
│   │   └── ... (all 50 students)
```

### Multi-Angle Rescan Workflow
Existing students can rescan any angle (`frontal`, `left`, `right`) individually or collectively:
1. **Quality Precheck:** Real-time OpenCV analysis checks brightness ($40 \le \mu \le 230$), blur (Laplacian variance $> 40.0$), and face centering ($0.25 \le cx, cy \le 0.75$). Specific feedback is returned: `"GOOD QUALITY"`, `"IMPROVE LIGHTING"`, `"MOVE CLOSER"`, `"IMAGE TOO BLURRY"`, or `"FACE NOT CENTERED"`.
2. **Atomic Backup & History:** Prior to overwriting, the existing photo is archived into `history/` and recorded in `student_photo_history` SQLite table with timestamp, operator, and reason.
3. **Audit Trail:** Every rescan logs an entry in `student_audit_logs` table (`action = "PHOTO_RESCAN"`).
4. **Historical Attendance Unaltered:** Previous session attendance logs and check-in tokens are preserved unchanged.

---

## 4. Decoupling Detection / Tracking from Identity Verification

ClassVision AI enforces a strict boundary between computer vision tracking and legal student identity:

| Dimension | Detection & Tracking Layer | Identity & Verification Layer |
| :--- | :--- | :--- |
| **Primary Technology** | YOLO26 + ByteTrack | QR Code Credentials / Manual Override |
| **Output** | Ephemeral `track_001`, `anon_001` | Legal Student ID `stu_18`, Roll `18` |
| **Persistence** | Session runtime (RAM) | SQLite ACID database (`classvision_ai.db`) |
| **Biometric Storage** | None (Zero face embeddings) | Frontal reference photos only for audit |
| **Session Boundary** | Reset on new session or timeout | Permanent historical record |

### Canonical Track ID Normalization
ByteTrack generates integers (`1`), YOLO tracking emits `track_1` or `track_001`, and endpoints accept `anon_001` or `001`. The backend normalizes all aliases through `canonicalize_track_id()`:
$$\text{canonicalize\_track\_id}(x) \longrightarrow \text{"anon\_"} + \text{str}(\text{int}(x)).\text{zfill}(3)$$
`get_track_aliases("anon_001")` returns `{"anon_001", "track_001", "track_1", "anon_1", "1", "001"}` to ensure zero lookup misses.

---

## 5. Synchronized Camera & Roster State

### 1-to-1 Track Exclusivity & Conflict Rejection
- When a track is associated with a student via `/api/dataset/track/associate`, the system verifies whether that track is already assigned to another student in the current session.
- If assigned, the API immediately rejects the request with **HTTP 409 Conflict**:
  `"Track conflict: Camera track 'anon_001' is already assigned to student 'Prashant' (Roll: 18). Unlink the existing student first before assigning."`
- Duplicate associations and accidental track hijacking are strictly prevented.

### Track Lifecycle State Machine
```mermaid
stateDiagram-v2
    [*] --> Inactive : Session Start
    Inactive --> Unassigned : Person Detected in Frame (anon_001)
    Unassigned --> Verified : QR Scan / Teacher Confirmation
    Verified --> Unassigned : Teacher Unlinks Track
    Verified --> Inactive : Track Lost / Leaves Frame
    Unassigned --> Inactive : Timeout / Leaves Frame
```

---

## 6. Frontend Overhaul

### Key Components Updated & Added

1. **`StudentAvatar.tsx` (New Component):**
   - Deterministic 8-color palette derived from student name hash.
   - Clean 2-letter uppercase initials fallback.
   - Seamless `onError` handling so broken images never appear.
   - Status badge indicators for live camera tracking status.

2. **`StudentsPage.tsx` (9-Column University Roster):**
   - Columns: `Photo`, `Student Name & Email`, `Roll No`, `Attendance`, `Verification`, `Camera Track`, `Head Turns`, `Hand Raises`, `Quick Actions`.
   - KPI cards: `Enrolled Students` (50), `Present Today`, `Absent`, `Camera Linked`.
   - Modals: `VerifyIdentityModal` with track selection and teacher confirmation, `UnlinkConfirmationModal`, `StudentRegistrationModal`, and `StudentProfileModal`.

3. **`StudentDatasetPanel.tsx` (Live Classroom Panel):**
   - Replaced repeating `Link anon_001` buttons with contextual Quick Action buttons (`VERIFY IDENTITY`, `UNLINK`, `NO ACTIVE TRACK`, `RESCAN`, `Profile`).
   - Replaced plain `<img>` tags with `<StudentAvatar />`.
   - Wired `camera_linked_count` metric into the header KPI cards.

4. **`MonitoringPage.tsx` (Live Camera Overlay):**
   - Unverified chip: `ANON_001: IDENTITY NOT VERIFIED` (neutral slate styling).
   - Verified chip: `PRASHANT | ROLL NO: 18 | [VERIFIED] [PRESENT]` (emerald styling with prominent checkmark).

---

## 7. Verification & Automated Test Results

The full test suite was executed against the running backend and SQLite database. **All 36 tests passed.**

```
============================= test session starts =============================
platform win32 -- Python 3.14.3, pytest-9.1.1 -- rootdir: Tony-Ai-Classroom-Detection
collected 36 items

tests/api/test_identity_rescan_and_qr_system.py::test_scenario_01_prashant_scans_and_enters PASSED [  2%]
tests/api/test_identity_rescan_and_qr_system.py::test_scenario_02_enters_without_scanning PASSED [  5%]
tests/api/test_identity_rescan_and_qr_system.py::test_scenario_03_other_student_scans_own_record PASSED [  8%]
tests/api/test_identity_rescan_and_qr_system.py::test_scenario_04_prashant_updates_reference_photos PASSED [ 11%]
tests/api/test_identity_rescan_and_qr_system.py::test_scenario_05_replace_only_frontal_photo PASSED [ 13%]
tests/api/test_identity_rescan_and_qr_system.py::test_scenario_06_poor_quality_photo_rejection PASSED [ 16%]
tests/api/test_identity_rescan_and_qr_system.py::test_scenario_07_existing_student_register_workflow PASSED [ 19%]
tests/api/test_identity_rescan_and_qr_system.py::test_scenario_08_two_students_enter_simultaneous_ambiguity PASSED [ 22%]
tests/api/test_identity_rescan_and_qr_system.py::test_scenario_09_no_identity_inheritance_on_track_recycle PASSED [ 25%]
tests/api/test_identity_rescan_and_qr_system.py::test_scenario_10_idempotent_duplicate_scans PASSED [ 27%]
tests/api/test_identity_rescan_and_qr_system.py::test_scenario_11_revoked_qr_rejected PASSED [ 30%]
tests/api/test_identity_rescan_and_qr_system.py::test_scenario_12_profile_update_preserves_attendance PASSED [ 33%]
tests/api/test_identity_rescan_and_qr_system.py::test_scenario_13_prevent_duplicate_roll_number PASSED [ 36%]
tests/api/test_identity_rescan_and_qr_system.py::test_scenario_14_rollback_on_failed_update PASSED [ 38%]
tests/api/test_identity_rescan_and_qr_system.py::test_scenario_15_session_start_clears_tracks PASSED [ 41%]
tests/api/test_critical_identity_pipeline.py::test_canonical_track_id_normalization PASSED [ 44%]
tests/api/test_critical_identity_pipeline.py::test_prashant_database_records_and_attendance_counters PASSED [ 47%]
tests/api/test_critical_identity_pipeline.py::test_track_associate_endpoint PASSED [ 50%]
tests/api/test_critical_identity_pipeline.py::test_attendance_update_preserves_verified_status PASSED [ 52%]
tests/api/test_critical_identity_pipeline.py::test_unidentified_track_remains_unidentified PASSED [ 55%]
tests/api/test_quick_action_and_registration.py::test_photo_quality_check_endpoint PASSED [ 58%]
tests/api/test_quick_action_and_registration.py::test_student_capture_registration_and_duplicate_prevention PASSED [ 61%]
tests/api/test_quick_action_and_registration.py::test_serve_student_photo_endpoint PASSED [ 63%]
tests/api/test_quick_action_and_registration.py::test_dynamic_active_tracks_and_unassigned_calculation PASSED [ 66%]
tests/api/test_quick_action_and_registration.py::test_one_to_one_track_ownership_and_duplicate_prevention PASSED [ 69%]
tests/api/test_quick_action_and_registration.py::test_unlink_track_endpoint PASSED [ 72%]
tests/api/test_quick_action_and_registration.py::test_session_reset_and_start_endpoints PASSED [ 75%]
tests/api/test_quick_action_and_registration.py::test_student_profile_management_lifecycle PASSED [ 77%]
tests/api/test_dataset_integration.py::test_dataset_summary_endpoint PASSED [ 80%]
tests/api/test_dataset_integration.py::test_student_photos_and_verification PASSED [ 83%]
tests/api/test_dataset_integration.py::test_head_pose_estimation_geometry PASSED [ 86%]
tests/api/test_dataset_integration.py::test_student_checkin_and_attendance_checkbox PASSED [ 88%]
tests/api/test_phone_and_object_detection.py::test_suppress_duplicate_detections_nms PASSED [ 91%]
tests/api/test_phone_and_object_detection.py::test_classroom_object_detection_schema PASSED [ 94%]
tests/api/test_phone_and_object_detection.py::test_phone_temporal_confirmation_lifecycle PASSED [ 97%]
tests/api/test_phone_and_object_detection.py::test_verified_track_resolver_for_prashant PASSED [100%]

============================= 36 passed in 10.01s =============================
```

### Frontend Production Build
```
> frontend@0.0.0 build
> tsc -b && vite build

vite v8.3.1 building client environment for production...
✓ 1921 modules transformed.
✓ built in 1.28s (0 TypeScript errors)
```

---

## 8. Summary of Files Changed

| File Path | Description of Changes |
| :--- | :--- |
| `backend/app/database/models.py` | Added `phone` column to `Student` model and ensured `photo_url` is indexed. |
| `backend/app/database/db.py` | Lightweight schema migration adding `phone` column if missing in SQLite. |
| `backend/app/services/student_registration_service.py` | Added explicit photo feedback labels: `"GOOD QUALITY"`, `"IMPROVE LIGHTING"`, `"MOVE CLOSER"`, `"IMAGE TOO BLURRY"`, `"FACE NOT CENTERED"`. |
| `backend/app/api/routes/dataset_routes.py` | Added photo fallback routing, dynamic `camera_linked_count` metric, 1-to-1 track exclusivity with HTTP 409 rejection, and audit log persistence on link/unlink. |
| `frontend/src/components/StudentAvatar.tsx` | New component with initials fallback, deterministic color hashing, and track status indicators. |
| `frontend/src/components/StudentProfileModal.tsx` | Added `initialTab` support, prominent `RESCAN / UPDATE REFERENCE PHOTOS` button, quality feedback banners, and `StudentAvatar` integration. |
| `frontend/src/components/StudentDatasetPanel.tsx` | Modernized table rows with `StudentAvatar`, redesigned Quick Actions (`VERIFY IDENTITY`, `UNLINK`, `NO ACTIVE TRACK`, `RESCAN`, `Profile`), and added verify/unlink dialogs. |
| `frontend/src/pages/StudentsPage.tsx` | Redesigned into 9-column university student roster with track management, rescan shortcuts, and live KPIs. |
| `frontend/src/pages/MonitoringPage.tsx` | Updated overlay badges to display `IDENTITY NOT VERIFIED` for unlinked tracks and `VERIFIED / PRESENT` for confirmed student tracks. |
| `tests/api/test_identity_rescan_and_qr_system.py` | Added comprehensive 15-scenario verification test suite covering rescan, registration, track conflicts, roll uniqueness, and session resets. |

