# CLASSVISION AI — ATTENDANCE AUTOMATION & VALIDATION SPECIFICATION

**Document Version:** 2.0.0  
**Status:** Validated & Production-Ready  
**Scope:** Automated Attendance Check-in, Idempotency Guarantees, Live Roster Synchronization, Session Isolation

---

## 1. Overview and Core Invariants

ClassVision AI automates classroom attendance by linking entrance verification with real-time video surveillance. The system solves the primary vulnerability of camera-only biometric attendance (identity spoofing and false associations) by maintaining a separated two-tier pipeline:

1. **Deterministic Verification Gate:** A student is marked `PRESENT` only when validated via a permanent QR credential (`CV-QR-*`), an institutional roll check-in, or explicit instructor manual override.
2. **Session Track Association:** Once verified, the student is paired with an active camera track (`anon_XXX`). If the student has not yet entered the camera's field of view or is occluded, their status remains cleanly delineated as `WAITING_FOR_CAMERA_ASSOCIATION`.
3. **Idempotency Invariant:** A student can be marked present at most once per active lecture session. Repeated scans or API calls update verification timestamps without inflating aggregate attendance counts.

$$\text{Attendance Rate} = \frac{|\{s \in \text{Enrolled} \mid \text{Checkin}(s, \text{session}) = \text{PRESENT}\}|}{|\text{Enrolled}|} \times 100\%$$

---

## 2. End-to-End Attendance Pipeline Architecture

```
                                      STUDENT CHECK-IN
                                             |
            +--------------------------------+--------------------------------+
            |                                |                                |
            v                                v                                v
     [ QR Scan Gate ]               [ Manual Roll Entry ]          [ Instructor Override ]
  POST /dataset/qr/verify        POST /dataset/checkin/roll    POST /dataset/checkin/override
            |                                |                                |
            +--------------------------------+--------------------------------+
                                             |
                                             v
                           +-----------------------------------+
                           |  Checkin Service (Idempotency)    |
                           |  - Check existing student_checkin |
                           |  - If exists: return 200 (no-op)  |
                           |  - If new: INSERT student_checkin |
                           +-----------------+-----------------+
                                             |
                                             v
                           +-----------------------------------+
                           |     Update Attendance Aggregates  |
                           |  - Upsert student_attendance      |
                           |  - Set is_present = True          |
                           |  - Set verification_status        |
                           +-----------------+-----------------+
                                             |
                                             v
                           +-----------------------------------+
                           |  Camera Track Association Stage   |
                           +-----------------+-----------------+
                                             |
                    +------------------------+------------------------+
                    | Active Unbound Track                           | No Active Track Found
                    v Available in Frame                             v or Ambiguous
       +-------------------------------+               +-------------------------------+
       | Set camera_tracking_status:   |               | Set camera_tracking_status:   |
       | 'TRACKED'                     |               | 'UNTRACKED'                   |
       | Set anonymous_track_id:       |               | Set verification_status:      |
       | 'anon_001'                    |               | 'WAITING_FOR_ASSOCIATION'     |
       +---------------+---------------+               +---------------+---------------+
                       |                                               |
                       +-----------------------+-----------------------+
                                               |
                                               v
                             +-----------------------------------+
                             |     Broadcast WebSocket Event     |
                             |  - Update MonitoringPage.tsx HUD  |
                             |  - Sync StudentDatasetPanel.tsx   |
                             |  - Recalculate KPIs               |
                             +-----------------------------------+
```

---

## 3. Verification & Tracking State Matrix

To prevent misattributions on the camera HUD and roster, ClassVision AI specifies explicit operational states:

| Verification Status | Camera Tracking Status | Visual Indicator | Meaning / Recommended Action |
| :--- | :--- | :--- | :--- |
| `NOT_VERIFIED` | `UNTRACKED` | Gray Badge | Student is absent or has not checked in at the entrance gate. |
| `VERIFIED` | `TRACKED` | Green Badge | Student is verified via QR/Roll and actively identified on a stable camera track (`anon_XXX`). |
| `WAITING_FOR_CAMERA_ASSOCIATION` | `UNTRACKED` | Amber Badge | Student has verified at the gate, but their face/body is not yet uniquely bound to a camera track. |
| `ASSOCIATION_REQUIRES_TEACHER_REVIEW` | `UNTRACKED` | Red Badge | Multiple candidate tracks detected or a conflict occurred; instructor manual review requested. |
| `MANUAL_OVERRIDE` | `TRACKED` / `UNTRACKED`| Blue Badge | Instructor manually confirmed attendance or track binding via the Quick Action panel. |

---

## 4. Idempotency & Concurrency Validation

### 4.1 Verification Idempotency Test
When a student repeatedly presents their QR credential at a check-in scanner:
- **First Call:** `POST /api/dataset/qr/verify` creates a new row in `student_checkins`, sets `student_attendance.is_present = True`, and returns `{status: "VERIFIED", is_present: true}`. KPI `total_present` increments by 1.
- **Second Call:** `POST /api/dataset/qr/verify` recognizes existing check-in for `(student_id, session_id)`, updates `last_seen_at`, and returns `{status: "ALREADY_VERIFIED", is_present: true}`. KPI `total_present` remains unchanged.
- **Third Call:** Roll check-in attempt for the same student returns HTTP 200 without duplicate records.

### 4.2 Multi-Student Isolation Test
In an active classroom session (`sess_live`), Student A (`stu_18`, Roll 18) and Student B (`stu_001`, Roll 01) check in:
- Student A is bound to `anon_001`.
- If Student B attempts to bind to `anon_001`, the system rejects the operation or flags `ASSOCIATION_REQUIRES_TEACHER_REVIEW`.
- Total enrolled count is exactly 50. Total present count increments strictly by 1 for each distinct verified student.

---

## 5. Live Production Audit Results: Prashant (Roll 18, `stu_18`)

The live state of student Prashant in `sess_live` was verified via direct HTTP API inspection (`GET /api/dataset/attendance/sess_live`):

```json
{
  "session_id": "sess_live",
  "total_enrolled": 50,
  "total_present": 1,
  "present_percentage": 2.0,
  "roster": [
    {
      "student_id": "stu_18",
      "name": "Prashant",
      "roll_no": "18",
      "class_name": "ClassVision-2026",
      "department": "Computer Science & Engineering",
      "semester": "6th",
      "section": "A",
      "email": "prashant.audit@university.edu",
      "is_active": true,
      "registration_method": "TEACHER_CAMERA_REGISTRATION",
      "is_present": true,
      "verification_status": "VERIFIED",
      "camera_tracking_status": "TRACKED",
      "anonymous_track_id": "anon_001",
      "photo_url": "/api/dataset/photos/stu_18/frontal.jpg",
      "photo_left_url": "/api/dataset/photos/stu_18/left_original.jpg",
      "photo_right_url": "/api/dataset/photos/stu_18/right_original.jpg"
    }
  ]
}
```

### 5.1 Verification Checklist
- [x] Exactly one record exists for Prashant (`stu_18`).
- [x] Prashant's attendance is marked `is_present = True`.
- [x] Prashant's status is `VERIFIED`.
- [x] Prashant is accurately mapped to `anon_001`.
- [x] No other student is erroneously bound to `anon_001`.
- [x] Total present students in session: **1**.

