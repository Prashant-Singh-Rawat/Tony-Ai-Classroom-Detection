# ClassVision AI — Dynamic Quick Action, Track Reset & Instant Student Registration Report

**Project:** ClassVision AI — Real-Time Multimodal Classroom Intelligence System  
**Implementation Date:** November 6, 2026  
**System Tested On:** HP Victus (Intel i5, 16GB RAM, NVIDIA GTX 1650 4GB VRAM, Windows 11)  
**Backend:** FastAPI, Python 3.14, SQLAlchemy, SQLite, OpenCV  
**Frontend:** React 19, TypeScript, Vite, Tailwind CSS  

---

## 1. Executive Summary

This phase directly addresses the operational classroom workflow requirements:
1. **Dynamic Quick Action:** Eliminated the static `Link anon_001` button across all students. The Quick Action button now dynamically queries active camera tracks and displays one of four mutually exclusive, context-aware states:
   - `LINKED — anon_XXX` (with an explicit `Unlink` action)
   - `LINK TRACK` / `LINK TRACK (anon_XXX)` (single-click or dropdown for unassigned tracks)
   - `TRACK UNAVAILABLE` (when all active camera tracks are already assigned to other students)
   - `NO ACTIVE TRACK` (when no people are currently detected in frame)
2. **Strict 1-to-1 Track Ownership:** Prevents duplicate associations. Assigning a track to Student B automatically and atomically disassociates it from Student A in the current session.
3. **Session Reset & Track Lifecycle:** Endpoints and UI actions to clear temporary camera-track associations while strictly preserving historical attendance, verification records, and student profiles. Fresh sessions initialize with clean session-scoped track IDs.
4. **Instant Student Registration with Photo Capture (No Biometrics):**
   - Professional ID-card photo capture modal with live camera preview.
   - Oval face positioning guide overlay.
   - Automated quality analysis (lighting/brightness, blur/sharpness, face framing).
   - Multi-angle capture: Frontal (required), Left (optional), Right (optional).
   - Form for student details: Name, Roll number (uniqueness enforced), Department, Semester, Section, Email, Notes.
   - Instant association with an active unassigned camera track.
   - Immediate roster and camera overlay update without YOLO model retraining.
5. **Student Profile Management:** View profiles, update details, and deactivate students per institutional retention policy.

---

## 2. Files Modified & Added

### Backend:
- `backend/app/database/models.py`: Added `photo_url`, `photo_left_url`, `photo_right_url`, `department`, `semester`, `email`, `is_active`, `registration_method`, `notes` to `Student` model.
- `backend/app/database/db.py`: Added automatic schema migration in `init_db()` using `PRAGMA table_info` and atomic `ALTER TABLE ADD COLUMN`.
- `backend/app/services/student_registration_service.py` (**NEW**):
  - `decode_base64_image`: Decodes data URI or raw base64 strings to OpenCV arrays.
  - `check_photo_quality`: Evaluates brightness (too dark / optimal / too bright), blur via Laplacian variance (sharp vs blurry), and face framing via Haar Cascade.
  - `save_student_profile_photo`: Saves portraits to `data/student_photos/{stu_id}/` at high quality.
  - Guarantees zero biometrics and zero facial embeddings.
- `backend/app/api/routes/dataset_routes.py`:
  - `POST /api/dataset/photo/check-quality`: Photo framing and quality checks.
  - `POST /api/dataset/student/capture-register`: Instant student registration with reference photos and session linking.
  - `GET /api/dataset/photos/{student_id}/{filename}`: Photo serving endpoint.
  - `GET /api/dataset/tracks/active`: Dynamic active tracks, assigned tracks, and unassigned tracks.
  - `POST /api/dataset/track/unlink`: Clean unlinking of a camera track from a student.
  - `POST /api/dataset/session/reset`: Reset temporary track associations for a session.
  - `POST /api/dataset/session/start`: Start a new session with clean track state.
  - `GET /api/dataset/student/{student_id}`: Full student profile query with attendance stats.
  - `PUT /api/dataset/student/{student_id}`: Student profile update with roll uniqueness check.
  - `DELETE /api/dataset/student/{student_id}`: Student deactivation.
- `tests/api/test_quick_action_and_registration.py` (**NEW**): Comprehensive test suite covering all 14 requirements.

### Frontend:
- `frontend/src/types/index.ts`: Added `ActiveTracksResponse`, `PhotoQualityResponse`, `StudentCaptureRegisterData`, `StudentProfileData`, and enhanced `AttendanceRosterItem`.
- `frontend/src/services/api.ts`: Added `getDatasetActiveTracks`, `unlinkTrack`, `resetSessionTracks`, `startNewSession`, `checkPhotoQuality`, `captureRegisterStudent`, `getStudentProfile`, `updateStudentProfile`, and `deleteStudentProfile`.
- `frontend/src/components/StudentRegistrationModal.tsx` (**NEW**):
  - ID-card camera viewfinder with oval face positioning guide.
  - Live lighting, sharpness, and framing quality feedback badges.
  - Shutter capture, retake, and multi-angle tabs (Frontal, Left, Right).
  - Registration form with unassigned track dropdown and teacher verification checkbox.
- `frontend/src/components/StudentProfileModal.tsx` (**NEW**):
  - Profile viewer with reference photo portrait, attendance stats, edit mode, and deactivation.
- `frontend/src/components/StudentDatasetPanel.tsx`:
  - Dedicated **REGISTER NEW STUDENT** button with `UserPlus` icon.
  - **Reset Tracks** button with `RotateCcw` icon.
  - Dynamic Quick Action button rendering all 4 states (`LINKED — anon_XXX`, `LINK TRACK`, `TRACK UNAVAILABLE`, `NO ACTIVE TRACK`).
  - Small avatar thumbnails in roster with click-to-profile integration.

---

## 3. Database Schema Changes

All changes were implemented using the existing SQLite and SQLAlchemy database (`classvision_ai.db`). Zero duplicate tables were created.

### `students` Table Columns:
| Column | Type | Default | Description |
|---|---|---|---|
| `id` | VARCHAR(64) | Primary Key | e.g. `stu_18` |
| `name` | VARCHAR(128) | NOT NULL | Full name |
| `roll_no` | VARCHAR(32) | UNIQUE, INDEX | Unique institutional roll number |
| `class_name` | VARCHAR(64) | 'ClassVision-2026' | Class identifier |
| `section` | VARCHAR(16) | 'A' | Class section |
| `department` | VARCHAR(64) | 'Computer Science' | Academic department |
| `semester` | VARCHAR(16) | '6th' | Semester |
| `email` | VARCHAR(128) | NULL | Student email |
| `photo_url` | VARCHAR(256) | NULL | Path to primary frontal portrait |
| `photo_left_url` | VARCHAR(256) | NULL | Path to optional left angle portrait |
| `photo_right_url` | VARCHAR(256) | NULL | Path to optional right angle portrait |
| `is_active` | BOOLEAN | 1 (True) | Active student flag |
| `registration_method` | VARCHAR(32) | 'TEACHER_CAMERA_REGISTRATION' | Registration origin |
| `notes` | TEXT | NULL | Teacher remarks |
| `qr_code_token` | VARCHAR(128) | UNIQUE, INDEX | Institutional QR token |
| `created_at` | DATETIME | Current UTC | Registration timestamp |
| `updated_at` | DATETIME | Current UTC | Last update timestamp |

---

## 4. Test Results

### 4.1 Pytest Suite Execution (20/20 Passed)
```
============================= test session starts =============================
platform win32 -- Python 3.14.3, pytest-9.1.1, pluggy-1.6.0
collected 20 items

tests/api/test_critical_identity_pipeline.py::test_canonical_track_id_normalization PASSED
tests/api/test_critical_identity_pipeline.py::test_prashant_database_records_and_attendance_counters PASSED
tests/api/test_critical_identity_pipeline.py::test_track_associate_endpoint PASSED
tests/api/test_critical_identity_pipeline.py::test_attendance_update_preserves_verified_status PASSED
tests/api/test_critical_identity_pipeline.py::test_unidentified_track_remains_unidentified PASSED
tests/api/test_student_verification.py::test_bounding_box_student_fields PASSED
tests/api/test_student_verification.py::test_student_checkin_and_attendance_link PASSED
tests/api/test_student_verification.py::test_verified_track_lookup_mapping PASSED
tests/api/test_phone_and_object_detection.py::test_suppress_duplicate_detections_nms PASSED
tests/api/test_phone_and_object_detection.py::test_classroom_object_detection_schema PASSED
tests/api/test_phone_and_object_detection.py::test_phone_temporal_confirmation_lifecycle PASSED
tests/api/test_phone_and_object_detection.py::test_verified_track_resolver_for_prashant PASSED
tests/api/test_quick_action_and_registration.py::test_photo_quality_check_endpoint PASSED
tests/api/test_quick_action_and_registration.py::test_student_capture_registration_and_duplicate_prevention PASSED
tests/api/test_quick_action_and_registration.py::test_serve_student_photo_endpoint PASSED
tests/api/test_quick_action_and_registration.py::test_dynamic_active_tracks_and_unassigned_calculation PASSED
tests/api/test_quick_action_and_registration.py::test_one_to_one_track_ownership_and_duplicate_prevention PASSED
tests/api/test_quick_action_and_registration.py::test_unlink_track_endpoint PASSED
tests/api/test_quick_action_and_registration.py::test_session_reset_and_start_endpoints PASSED
tests/api/test_quick_action_and_registration.py::test_student_profile_management_lifecycle PASSED

============================= 20 passed in 10.93s =============================
```

### 4.2 Frontend Production Build
```
> frontend@0.0.0 build
> tsc -b && vite build

vite v8.3.1 building client environment for production...
transforming...
✓ 1925 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                   0.50 kB │ gzip:   0.33 kB
dist/assets/index-B77JMfhx.css   99.74 kB │ gzip:  15.04 kB
dist/assets/index-CM-KtYS2.js   623.03 kB │ gzip: 158.65 kB
✓ built in 976ms
```
**Result:** 0 TypeScript or lint errors.

### 4.3 Live Server Active Verification
Queried `http://127.0.0.1:8000/api/dataset/tracks/active?session_id=sess_live`:
- `active_tracks`: `["anon_001"]`
- `assigned_tracks`: `{"anon_001": {"student_id": "stu_18", "name": "Prashant", "roll_no": "18"}}`
- `unassigned_tracks`: `[]` (All other students accurately display `TRACK UNAVAILABLE`)

---

## 5. Strict Zero-Biometrics Privacy Compliance

> **Privacy Guarantee:**  
> Captured profile photographs are never converted into facial embeddings, vector representations, or biometric matrices. They serve strictly as visual reference portraits for human teacher verification. Face detection during registration is used exclusively for photo framing feedback (centering, brightness, and sharpness).

---

## 6. Remaining Limitations & Recommendations

1. **Client-Side Camera Permissions:**  
   Browser camera access for the registration modal requires standard `navigator.mediaDevices.getUserMedia` permissions. In non-HTTPS or non-localhost environments, browsers may block camera access unless HTTPS is configured.
2. **Multiple Simultaneous Unassigned People:**  
   When multiple unknown students enter the room concurrently, the teacher uses the dropdown selector on each student's Quick Action button to link them to their respective track ID (`anon_002`, `anon_003`, etc.).

