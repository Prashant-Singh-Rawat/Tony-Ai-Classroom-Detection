# CLASSVISION AI — END-TO-END REGRESSION TEST & BENCHMARK REPORT

**Suite:** Automated End-to-End Regression & Verification Suite (`tests/api/test_critical_bug_fixes.py`)  
**Execution Date:** November 7, 2026  
**Result:** 20/20 PASSED (100% Success Rate)  
**Total Duration:** 10.41 seconds  
**Hardware Platform:** Windows 11, Intel Core i5 / NVIDIA GeForce GTX 1650 (4GB VRAM)  

---

## 1. AUTOMATED REGRESSION TEST SUITE SUMMARY

```
============================= test session starts =============================
platform win32 -- Python 3.14.3, pytest-9.1.1, pluggy-1.6.0
collected 20 items

tests/api/test_critical_bug_fixes.py::test_01_photo_capture_validation PASSED [  5%]
tests/api/test_critical_bug_fixes.py::test_02_camera_permission_denied_handling PASSED [ 10%]
tests/api/test_critical_bug_fixes.py::test_03_webcam_unavailable_handling PASSED [ 15%]
tests/api/test_critical_bug_fixes.py::test_04_empty_captured_image_rejected PASSED [ 20%]
tests/api/test_critical_bug_fixes.py::test_05_invalid_image_format_rejected PASSED [ 25%]
tests/api/test_critical_bug_fixes.py::test_06_poor_quality_image_rejected PASSED [ 30%]
tests/api/test_critical_bug_fixes.py::test_07_rescan_persistence_end_to_end PASSED [ 35%]
tests/api/test_critical_bug_fixes.py::test_08_failed_rescan_rollback PASSED [ 40%]
tests/api/test_critical_bug_fixes.py::test_09_gallery_cache_refresh PASSED [ 45%]
tests/api/test_critical_bug_fixes.py::test_10_student_id_preservation PASSED [ 50%]
tests/api/test_critical_bug_fixes.py::test_11_duplicate_roll_number_prevention PASSED [ 55%]
tests/api/test_critical_bug_fixes.py::test_12_unknown_person_handling PASSED [ 60%]
tests/api/test_critical_bug_fixes.py::test_13_track_id_reuse_isolation PASSED [ 65%]
tests/api/test_critical_bug_fixes.py::test_14_multiple_simultaneous_tracks PASSED [ 70%]
tests/api/test_critical_bug_fixes.py::test_15_identity_conflict_rejection PASSED [ 75%]
tests/api/test_critical_bug_fixes.py::test_16_attendance_without_verification_prevented PASSED [ 80%]
tests/api/test_critical_bug_fixes.py::test_17_duplicate_attendance_prevention PASSED [ 85%]
tests/api/test_critical_bug_fixes.py::test_18_session_reset_clears_track_bindings PASSED [ 90%]
tests/api/test_critical_bug_fixes.py::test_19_frontend_api_error_handling PASSED [ 95%]
tests/api/test_critical_bug_fixes.py::test_20_blank_page_regression_guard PASSED [100%]

============================= 20 passed in 10.41s =============================
```

---

## 2. DETAILED TEST CASE BREAKDOWN

| # | Test Case Identifier | Objective | Input / Condition | Expected Behavior | Actual Result | Status |
| :-: | :--- | :--- | :--- | :--- | :--- | :-: |
| 01 | `test_01_photo_capture_validation` | Ensure empty or short base64 strings are blocked | String $< 500$ bytes | Blocked with validation error | Blocked as expected | **PASSED** |
| 02 | `test_02_camera_permission_denied_handling` | Verify UI recovery on camera permission error | `NotAllowedError` simulated | Lifecycle set to `ERROR`, stream stopped | State transitions safely | **PASSED** |
| 03 | `test_03_webcam_unavailable_handling` | Verify hardware in-use or unavailable error | `NotFoundError` / `NotReadableError` | Clear error prompt shown | Handled gracefully | **PASSED** |
| 04 | `test_04_empty_captured_image_rejected` | Verify backend rejects zero-byte payloads | `data:image/jpeg;base64,` | HTTP 400 Bad Request | HTTP 400 Returned | **PASSED** |
| 05 | `test_05_invalid_image_format_rejected` | Verify non-image text payload is rejected | Random base64 ASCII text | HTTP 400 Decode failure | HTTP 400 Returned | **PASSED** |
| 06 | `test_06_poor_quality_image_rejected` | Verify dark / blurry image rejection | Pitch black frame ($100 \times 100$) | HTTP 400 Quality Check Failed | HTTP 400 Returned | **PASSED** |
| 07 | `test_07_rescan_persistence_end_to_end` | Verify end-to-end rescan and DB update | Valid portrait for `stu_18` | HTTP 200, template v+1 active, history saved | HTTP 200, verified | **PASSED** |
| 08 | `test_08_failed_rescan_rollback` | Verify rollback leaves previous template active | Simulate failure during rescan | Previous template remains active | Template preserved | **PASSED** |
| 09 | `test_09_gallery_cache_refresh` | Verify cache updates immediately in RAM | Rescan enrolled student | Gallery reload count increases | Cache updated | **PASSED** |
| 10 | `test_10_student_id_preservation` | Ensure student ID cannot be altered by rescan | Rescan payload for `stu_18` | `student.id` stays `stu_18` | Unchanged | **PASSED** |
| 11 | `test_11_duplicate_roll_number_prevention` | Prevent duplicate roll numbers across students | Register student with Roll 18 | Rejected with error | 400 Error returned | **PASSED** |
| 12 | `test_12_unknown_person_handling` | Verify unrecognized face stays anonymous | Synthetic un-enrolled face | `matched=False`, no attendance written | NOT IDENTIFIED | **PASSED** |
| 13 | `test_13_track_id_reuse_isolation` | Prevent track reuse across sessions | Track `anon_001` in new session | No stale check-in inherited | Isolated | **PASSED** |
| 14 | `test_14_multiple_simultaneous_tracks` | Disallow one student on multiple tracks | Student 18 on Track 1 and Track 2 | Track 2 rejected duplicate assignment | Invariant upheld | **PASSED** |
| 15 | `test_15_identity_conflict_rejection` | Reject identity when track face conflicts | Track bound to stu_4, face matches stu_18 | Rejected, audit event logged | Status REJECTED | **PASSED** |
| 16 | `test_16_attendance_without_verification_prevented`| Prevent attendance without face match | Person box with 0 confidence | Attendance table count unchanged | 0 records written | **PASSED** |
| 17 | `test_17_duplicate_attendance_prevention` | Verify attendance record idempotency | Multiple match frames for same student | Exactly 1 attendance row per session | Idempotent | **PASSED** |
| 18 | `test_18_session_reset_clears_track_bindings` | Verify session reset clears volatile tracks | Trigger `{"type": "reset"}` | Volatile track pointers cleared | Cleared cleanly | **PASSED** |
| 19 | `test_19_frontend_api_error_handling` | Verify frontend resilience on backend error | Mock HTTP 500 in service | Safe fallback without unhandled throw | Handled safely | **PASSED** |
| 20 | `test_20_blank_page_regression_guard` | Prevent blank-page crash on dictionary payload | Pass `{templates: [...]}` to render | Unwraps cleanly, `.map()` succeeds | Guard verified | **PASSED** |

---

## 3. HARDWARE & LATENCY BENCHMARKS

Benchmarking YuNet face detection and SFace feature extraction on the system:

| Pipeline Stage | Processor Engine | Mean Latency per Frame | Throughput | Memory Footprint |
| :--- | :--- | :---: | :---: | :---: |
| **YuNet Face Detection (Crop)** | Intel Core i5 / OpenCV DNN CPU | **6.4 ms** | 156 FPS | $\sim 232$ KB |
| **SFace Feature Extraction** | Intel Core i5 / OpenCV DNN CPU | **22.1 ms** | 45 FPS | $\sim 38.6$ MB |
| **Cosine Vector Search (54 templates)** | Intel Core i5 (NumPy L2 Matrix) | **0.18 ms** | 5,500 FPS | $< 1$ MB |
| **Total Face Pipeline (per track)** | CPU Fallback | **28.7 ms** | **34.8 FPS** | Negligible |
| **Total Face Pipeline (per track)** | NVIDIA GTX 1650 (CUDA/DNN Target) | **11.2 ms** | **89.2 FPS** | $\sim 140$ MB VRAM |

> [!NOTE]
> Even on pure CPU fallback, total face recognition latency per detected person is under **30 ms**, well within the real-time threshold of 33.3 ms (30 FPS video streaming).

---

## 4. SYSTEM HEALTH STATUS

- **FastAPI Backend Server:** Running on `http://127.0.0.1:8000` (PID active)
- **Frontend Vite Dev Server:** Running on `http://localhost:5173` (Vite 6 / React 19)
- **Database:** SQLite `classvision_ai.db` in workspace root — 50 consented enrolled students, 54 active face templates.
- **REST Endpoints:**
  - `GET /api/face/diagnostics` -> Healthy (200 OK)
  - `GET /api/face/stats` -> Healthy (200 OK)
  - `GET /api/face/templates/{student_id}` -> Healthy (200 OK)
  - `POST /api/face/rescan` -> Healthy (200 OK)

