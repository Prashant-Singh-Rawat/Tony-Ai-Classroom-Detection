# CLASSVISION AI — IDENTITY INTEGRITY & TRACK DECOUPLING REPORT

**System:** Multimodal Classroom Pipeline & Identity Integrity  
**Date:** November 7, 2026  
**Status:** FULLY OPERATIONAL & VERIFIED  
**Components:**  
- `backend/app/api/routes/websocket.py`  
- `backend/app/services/face_recognition_service.py`  
- `backend/app/database/models.py`  

---

## 1. THE PROBLEM: EPHEMERAL TRACK LEAKAGE

In real-time multi-object tracking (ByteTrack), track IDs (`anon_001`, `anon_002`) are **ephemeral integers**. When the tracker re-initializes (e.g. stream restart, page reload, temporary occlusion), track IDs reset back to `1`.

Previously, the WebSocket pipeline attempted to restore student identity by querying SQLite `student_checkins` or `student_attendance` using the track ID alone:
```python
# FLAWED HISTORICAL LOGIC:
checkin = db.query(StudentCheckIn).filter(StudentCheckIn.anonymous_track_id == b.id).first()
if checkin:
    b.assignedStudent = checkin.student.name # WRONG! anon_001 might be a different person today!
```
This resulted in severe identity leakage:
- If Student A was tracked as `anon_001` at 9:00 AM, a new student or professor walking into the camera view at 11:00 AM as `anon_001` was immediately falsely labeled as Student A.
- Attendance was marked for Student A even if they were no longer in the room.

---

## 2. THE SOLUTION: COMPLETE TRACK DECOUPLING

### Principle 1: Track IDs Are Ephemeral, Non-Persistent Session Handles
- Track IDs (`anon_001`, `anon_002`) exist solely in volatile computer vision memory during an active frame sequence.
- Database records never use `anonymous_track_id` to determine future identity.
- Database check-in history is decoupled from active camera tracking.

### Principle 2: Verified Face Recognition as Primary Identity Source
Identity is established solely through:
1. **Consent-Based Face Recognition**: SFace 128-d cosine similarity $\ge 0.40$ with margin $\ge 0.08$ across $\ge 3$ consecutive frames.
2. **Explicit Credential Check-in**: Physical QR code or student RFID badge scan verified during the active session.

### Principle 3: Single-Student Single-Track Invariant (Frame Isolation)
Within any single camera frame, one student identity can be bound to at most one bounding box.
```python
assigned_students_in_frame: set[str] = set()

for b in tracks:
    # If face recognition identifies Student S, check if S is already assigned:
    if matched_student_id in assigned_students_in_frame:
        logger.warning("Duplicate student %s detected on multiple tracks in frame. Rejecting assignment.", matched_student_id)
        continue
    assigned_students_in_frame.add(matched_student_id)
```

---

## 3. IDENTITY CONFLICT RESOLUTION SAFEGUARD

A critical failure mode in automated surveillance occurs when an existing track is manually or erroneously associated with Student A, but biometrics subsequently confirm the person is actually Student B.

The WebSocket pipeline now enforces strict **Conflict Rejection**:

```mermaid
flowchart TD
    A[New Camera Frame] --> B[ByteTrack Detects Person Track anon_X]
    B --> C{Track anon_X already linked to Student A?}
    C -- No --> D[Extract Face & Query SFace Gallery]
    C -- Yes --> E[Extract Face & Query SFace Gallery]
    
    D -- Confirmed Match Student B --> F[Bind anon_X to Student B]
    D -- No Match / Low Conf --> G[Display ANON_X: NOT IDENTIFIED]
    
    E -- Face Matches Student A --> H[Maintain Identity: Student A]
    E -- Face Matches Student B --> I[TRIGGER CONFLICT SAFEGUARD]
    
    I --> J[Clear Bounding Box Name & Roll No]
    I --> K[Set verificationStatus = IDENTITY_CONFLICT_REJECTED]
    I --> L[Refuse Attendance Write]
    I --> M[Record Security Audit in FaceAuditEvent]
```

### Implementation Code (`websocket.py`):
```python
if existing_student_id and matched_student_id and existing_student_id != matched_student_id:
    # Track conflict detected!
    audit = models.FaceAuditEvent(
        id=f"fae_{int(time.time() * 1000)}",
        event_type="IDENTITY_CONFLICT",
        session_id=session_id,
        track_id=b.id,
        student_id=matched_student_id,
        details=f"Conflict: Track {b.id} was linked to {existing_student_id}, but face matched {matched_student_id}",
    )
    db.add(audit)
    db.commit()
    b.verificationStatus = "IDENTITY_CONFLICT_REJECTED"
    b.assignedStudent = None
    b.assignedRoll = None
```

---

## 4. SESSION RESET MECHANICS

When a classroom session ends or a client sends `{"type": "reset"}`:
1. Volatile track bindings in `session_track_map` are cleared.
2. The ByteTrack tracker state is reset.
3. Active `anonymous_track_id` pointers in SQLite `student_checkins` and `student_attendance` for that session are cleared to `NULL`.
4. Enrolled student records, historical attendance records, and face templates are preserved untouched.
5. New sessions begin with a clean slate: no historical track resurrection can occur.

