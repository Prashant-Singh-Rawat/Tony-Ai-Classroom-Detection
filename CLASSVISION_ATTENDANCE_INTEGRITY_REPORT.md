# CLASSVISION AI — ATTENDANCE INTEGRITY & AUDIT REPORT

**Module:** Automated Classroom Attendance State Machine  
**Date:** November 7, 2026  
**Status:** COMPLETED & VERIFIED (Zero Regressions)  
**Target Tables:** `student_attendance`, `student_checkins`, `face_recognition_attempts`  

---

## 1. CORE ATTENDANCE INVARIANTS

To comply with university academic governance and data integrity standards, the attendance engine adheres to four strict invariants:

| Invariant | Description | Enforcement Mechanism |
| :--- | :--- | :--- |
| **INV-1: Verified Only** | Attendance is NEVER marked from person detection, bounding box presence, or raw headcounts alone. | Requires confirmed biometric match or authenticated QR credential. |
| **INV-2: Identity Idempotency** | One student can have at most ONE attendance record per session. | Unique constraint on `(session_id, student_id)`. Secondary attempts update timestamps without duplicate inserts. |
| **INV-3: Session Isolation** | Attendance recorded in Session A cannot bleed into or affect Session B. | All queries explicitly filter by `session_id`. Session reset isolates active track states. |
| **INV-4: Conflict Immunity** | If identity conflict occurs (e.g. face mismatch on linked track), attendance writing is immediately aborted. | `IDENTITY_CONFLICT_REJECTED` state prevents execution of `record_attendance`. |

---

## 2. THE DANGERS OF HEADCOUNT-BASED ATTENDANCE

In earlier iterations of automated computer vision, systems frequently assumed that if YOLO detected 18 people in the room, the top 18 students on the roster could be marked present. 

**This practice is strictly prohibited in ClassVision AI.**
- Bounding box detection tells us *how many human bodies* are present.
- It does **not** authenticate *who* is present.
- Visitors, auditors, professors, and teaching assistants must never be credited as enrolled students.

Under the updated pipeline:
- A person detected without biometric match remains labeled `ANON_XXX: NOT IDENTIFIED`.
- No attendance record is created in `student_attendance`.
- Headcount increments the aggregate room count, but leaves student attendance untouched.

---

## 3. IDEMPOTENT TRANSACTIONAL RECORDING

When an enrolled student is verified via facial recognition (cosine similarity $\ge 0.40$, margin $\ge 0.08$, $\ge 3$ consecutive frames), attendance is recorded via atomic transaction:

```python
# Atomic Idempotent Write in websocket.py / face_recognition_routes.py:
existing_attendance = (
    db.query(models.StudentAttendance)
    .filter(
        models.StudentAttendance.session_id == session_id,
        models.StudentAttendance.student_id == matched_student_id,
    )
    .first()
)

if not existing_attendance:
    attendance_entry = models.StudentAttendance(
        id=f"att_{session_id}_{matched_student_id}",
        session_id=session_id,
        student_id=matched_student_id,
        status="PRESENT",
        verification_method="FACE_RECOGNITION",
        confidence=res.similarity,
        marked_at=datetime.now(timezone.utc),
    )
    db.add(attendance_entry)
    db.commit()
    logger.info("Marked attendance for %s (id: %s) via FACE_RECOGNITION", res.name, matched_student_id)
else:
    # Update latest seen timestamp and confidence without duplicating row
    existing_attendance.last_seen_at = datetime.now(timezone.utc)
    if res.similarity > (existing_attendance.confidence or 0.0):
        existing_attendance.confidence = res.similarity
    db.commit()
```

---

## 4. AUDIT TRAILS & BIOMETRIC ATTEMPT LOGGING

Every recognition event is recorded in `models.FaceRecognitionAttempt`:
- `session_id`: Unique active classroom session identifier.
- `track_id`: Ephemeral track handle.
- `matched_student_id`: Student matched (or NULL if unassigned).
- `top_similarity`: Highest cosine similarity score.
- `second_similarity`: Second-best match score for margin evaluation.
- `margin`: Difference between top and second scores ($\ge 0.08$ required).
- `consecutive_frames`: Number of frames identity has persisted.
- `status`: One of `CONFIRMED`, `AMBIGUOUS_REJECTED`, `BELOW_THRESHOLD`, `CONSENT_MISSING`.

This audit trail ensures complete transparency for academic appeals or administrative reviews.

