# CLASSVISION AI — BIOMETRIC RESCAN & REFERENCE PHOTO FIX REPORT

**Module:** Student Profile & Biometric Lifecycle Engine  
**Date:** November 7, 2026  
**Status:** FULLY OPERATIONAL & REGRESSION TESTED  
**Files Impacted:**  
- `frontend/src/components/StudentProfileModal.tsx`  
- `backend/app/api/routes/face_recognition_routes.py`  
- `backend/app/services/face_recognition_service.py`  
- `backend/app/services/student_registration_service.py`  

---

## 1. OBJECTIVE & ARCHITECTURAL OVERVIEW

The student rescan workflow allows enrolled students and authorized administrators to capture updated facial photographs, validate quality (sharpness, lighting, pose), generate new mathematical feature embeddings, version the templates, and update the active gallery in real time without downtime or data corruption.

Previous defects caused UI blank-page crashes on modal open, intermittent failure to capture frames from webcams, payload mismatch rejections (HTTP 422), and primary key collisions during persistence.

---

## 2. WEBCAM LIFECYCLE STATE MACHINE

To eliminate race conditions during camera device acquisition and stream binding, an explicit 10-state lifecycle was implemented in `StudentProfileModal.tsx`:

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> CAMERA_STARTING: User clicks "Start Camera"
    CAMERA_STARTING --> CAMERA_READY: stream active & videoWidth > 0
    CAMERA_STARTING --> ERROR: NotAllowedError / NotReadableError
    ERROR --> CAMERA_STARTING: Retry Camera Access
    CAMERA_READY --> FACE_VISIBLE: Face detected in frame
    CAMERA_READY --> PHOTO_CAPTURED: User clicks "Capture Reference Photo"
    FACE_VISIBLE --> PHOTO_CAPTURED: User clicks "Capture Reference Photo"
    PHOTO_CAPTURED --> QUALITY_CHECKING: Validating dimensions & byte length
    QUALITY_CHECKING --> READY_TO_SAVE: Image >= 500 bytes & non-empty
    QUALITY_CHECKING --> CAMERA_READY: Image validation failed (Retake)
    READY_TO_SAVE --> SAVE_IN_PROGRESS: User clicks "Save & Update Face Template"
    SAVE_IN_PROGRESS --> SAVE_SUCCESSFUL: 200 OK from /api/face/rescan
    SAVE_IN_PROGRESS --> SAVE_FAILED: Network or validation error
    SAVE_FAILED --> READY_TO_SAVE: Retry Save
    SAVE_SUCCESSFUL --> IDLE: Stream stopped, modal refreshed
```

### Safety & Readiness Invariants:
1. **Device Readiness Guard:** Capture button is disabled until `video.readyState >= 2` AND `video.videoWidth > 0`.
2. **Buffer Validation:** Captured canvas JPEG base64 strings are inspected to ensure length $\ge 500$ bytes; otherwise, an alert prompts retake.
3. **Resource Leak Prevention:** `stream.getTracks().forEach(track => track.stop())` is invoked unconditionally whenever:
   - The user switches tabs within the modal.
   - The modal is closed or unmounted.
   - A new camera stream is requested.

---

## 3. RESCAN PAYLOAD CONTRACT & RESILIENCE

### Pydantic Contract (`backend/app/api/routes/face_recognition_routes.py`):
```python
class FaceRescanRequest(BaseModel):
    student_id: str
    photo_frontal_base64: Optional[str] = None
    photo_base64: Optional[str] = None           # Resilient alias
    photo_left_base64: Optional[str] = None
    photo_right_base64: Optional[str] = None
    authorized_by: str = "STUDENT"
    operator: Optional[str] = None               # Resilient alias
    reason: str = "REFERENCE_UPDATE"
    rescan_reason: Optional[str] = None          # Resilient alias
```

The endpoint resolves aliases seamlessly:
```python
frontal_raw = req.photo_frontal_base64 or req.photo_base64
operator_raw = req.operator or req.authorized_by or "STUDENT"
reason_raw = req.rescan_reason or req.reason or "REFERENCE_UPDATE"
```

---

## 4. TRANSACTIONAL PERSISTENCE & ROLLBACK GUARANTEES

When a rescan is received, the service executes within an explicit SQLite transaction:

1. **Quality Check:** Validates sharpness (Laplacian variance $> 40$), brightness (mean luminance between $35$ and $245$), and face presence via YuNet.
2. **Feature Extraction:** Generates a 128-dimensional L2-normalized floating-point vector via OpenCV SFace.
3. **Versioning:** Automatically increments `version = previous_version + 1` for the student's frontal template record.
4. **Historical Deactivation:** Marks all prior frontal templates for that student as `is_active = False`.
5. **Physical Storage:** Saves `data/student_photos/{student_id}/frontal.jpg` and archives previous versions to `data/student_photos/{student_id}/history/`.
6. **Audit Event:** Inserts a record into `FaceRescanHistory` with millisecond ID to prevent collision:
   ```python
   history_entry = models.FaceRescanHistory(
       id=f"frh_{student.id}_{int(time.time() * 1000)}",
       student_id=student.id,
       angle="frontal",
       similarity_with_previous=sim_val,
       quality_score=q_frontal.quality_score,
       approved_by=operator_raw,
       reason=reason_raw,
   )
   db.add(history_entry)
   ```
7. **Rollback Guarantee:** If any step fails (e.g. database disk lock, vector extraction anomaly), `db.rollback()` executes immediately. The previous template and photo remain 100% active, preventing corrupted states.

---

## 5. REAL-TIME GALLERY CACHE RE-INDEXING

Previously, facial templates were cached in RAM when the server started. Newly rescanned faces were not recognized until the backend restarted.

The service now features atomic in-memory cache hot-reloading:
```python
def reload_gallery(self, db: DBSession) -> int:
    """Reloads active face templates from SQLite into memory gallery cache."""
    with self._lock:
        records = (
            db.query(models.FaceTemplateRecord)
            .filter(models.FaceTemplateRecord.is_active == True)
            .all()
        )
        new_gallery = []
        for r in records:
            emb = np.frombuffer(r.embedding, dtype=np.float32)
            new_gallery.append({
                "student_id": r.student_id,
                "name": r.student.name if r.student else "Unknown",
                "roll_no": r.student.roll_no if r.student else "",
                "angle": r.angle,
                "embedding": emb,
                "version": r.version,
            })
        self._gallery_cache = new_gallery
        self._diagnostics["gallery_records_loaded"] = len(new_gallery)
        return len(new_gallery)
```
Whenever a rescan completes, `face_recognition_service.reload_gallery(db)` is executed synchronously, making updated biometrics immediately active in all live webcam streams.

---

## 6. ERROR HANDLING & USER FEEDBACK

In `StudentProfileModal.tsx`, explicit user-facing notifications replace silent failures:
- On Quality Failure: Displays `"Photo rejected: [Reason]. Please ensure clear frontal lighting and face the camera directly."`
- On Successful Save: Displays `"Face reference update completed successfully. Active version: vX."`
- On Server Rejection: Displays `"Update failed: [Error message]. Your previous enrollment remains unchanged."`
- On Template View: Safe array unpacking prevents any blank white screen.

