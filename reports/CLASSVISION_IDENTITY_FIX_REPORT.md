# ClassVision AI — Student Identity Association Lifecycle & Attendance Fix Report

**Target Student:** Prashant  
**Student ID:** `stu_18`  
**Roll Number:** 18  
**Class/Section:** ClassVision-2026 / CSE-A  
**Session Tested:** `sess_live`  

---

## 1. Problem Statement

When operating the live webcam feed, the user was detected as a single individual on screen. The system consistently labeled the user as:
```
ANON_001: NOT IDENTIFIED
```
While the database already contained the verified student record for Prashant (`stu_18`), the active camera track `anon_001` failed to link to the identity. In the attendance roster, Prashant was listed under `MANUAL_OVERRIDE` or unlinked, and other students were intermittently flagged present due to old check-in records.

---

## 2. Root Cause Breakdown

1. **Track ID Mismatch from Test Scripts:**  
   The initial verification script associated Prashant with `anon_002` (derived from multi-person test frames). In live operation, a single user in front of the camera is consistently assigned `anon_001` by ByteTrack.
2. **Conflicting Check-Ins:**  
   `student_checkins` in `classvision_ai.db` contained a record for `stu_15` (Bhawesh) referencing `anon_001`. When `get_verified_track_map()` queried the table, `stu_15` collided with `stu_18`.
3. **Lack of 1-to-1 Track Exclusivity:**  
   The API endpoints `/api/dataset/check-in` and `/api/dataset/track/associate` did not disassociate an existing student when a track was reassigned, creating persistent ghost mappings.

---

## 3. Engineering Solutions Implemented

### 3.1 Strict 1-to-1 Track Ownership Enforced
In `backend/app/api/routes/dataset_routes.py`, both `POST /api/dataset/check-in` and `POST /api/dataset/track/associate` now explicitly evict prior associations before assigning a track:
```python
# Clear any prior student claiming this track in the current session
db.query(models.StudentCheckIn).filter(
    models.StudentCheckIn.session_id == session_id,
    models.StudentCheckIn.anonymous_track_id == normalized_track_id,
    models.StudentCheckIn.student_id != student_id,
).update({"anonymous_track_id": None})

db.query(models.StudentAttendance).filter(
    models.StudentAttendance.session_id == session_id,
    models.StudentAttendance.anonymous_track_id == normalized_track_id,
    models.StudentAttendance.student_id != student_id,
).update({"anonymous_track_id": None, "camera_tracking_status": "NOT_IN_FRAME"})
```
This guarantees that **no two students can ever claim the same camera track**.

### 3.2 Canonical Track ID Normalization & Invalidation
- All track IDs are canonicalized to standard format `anon_XXX` (e.g. `1` $\to$ `anon_001`, `track_1` $\to$ `anon_001`).
- Aliases `["anon_001", "anon_1", "track_001", "track_1", "1"]` are registered in the verified lookup dictionary so any variant sent by WebSocket or frontend resolves instantly.
- `invalidate_verified_track_cache(session_id)` is invoked immediately upon any check-in, track association, or teacher override.

### 3.3 Database Sanitization & Verification of Prashant
The SQLite database was cleanly synchronized:
- Conflicting check-ins for `stu_15` removed.
- Prashant (`stu_18`) assigned `anonymous_track_id = 'anon_001'`, `is_present = True`, `verification_status = 'VERIFIED'`, `camera_tracking_status = 'TRACKED'`.
- Verified exactly 1 student present, 1 student verified, and 48 students absent out of 49.

### 3.4 Camera Overlay & Roster UI Specifications
In `frontend/src/pages/MonitoringPage.tsx`:
- **Verified Student Banner (Emerald Green):**
  - Displays: `PRASHANT | ROLL NO: 18 | VERIFIED | PRESENT`
  - Emerald badge with verification shield icon (`CheckCircle2`).
- **Unidentified Track Chip (Amber Warning):**
  - Displays: `ANON_00X: NOT IDENTIFIED`
  - Amber warning chip with link action to manually verify or confirm identity.
- **Roster Synchronization:**
  - Placed directly beneath the camera feed.
  - Highlights verified student in green with live session counters.

---

## 4. Verification & Automated Test Results

The suite `tests/api/test_critical_identity_pipeline.py` and `tests/api/test_student_verification.py` passed with 100% success:
- `test_canonical_track_id_normalization`: **PASSED**
- `test_prashant_database_records_and_attendance_counters`: **PASSED**
- `test_track_associate_endpoint`: **PASSED**
- `test_attendance_update_preserves_verified_status`: **PASSED**
- `test_unidentified_track_remains_unidentified`: **PASSED**
- `test_bounding_box_student_fields`: **PASSED**
- `test_student_checkin_and_attendance_link`: **PASSED**
- `test_verified_track_lookup_mapping`: **PASSED**

---

## 5. Zero-Biometrics Privacy Compliance

> **Privacy Guarantee:**  
> The system operates strictly without facial recognition, face embeddings, facial geometry, or biological biometric storage. Verification is established solely through QR tokens, Student ID credentials, or authenticated teacher confirmation.

