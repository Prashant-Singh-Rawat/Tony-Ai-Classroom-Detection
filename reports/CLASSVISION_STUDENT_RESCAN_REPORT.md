# CLASSVISION AI — STUDENT PHOTO RESCAN & QUALITY SYSTEM SPECIFICATION

**Document Version:** 2.0.0  
**Status:** Validated & Production-Ready  
**Scope:** Photographic Quality Heuristics, Multi-Angle Capture, History Archiving, Update Existing Student Flow

---

## 1. Overview and Objectives

To ensure reliable, auditable student identity verification without resorting to intrusive biometric surveillance, ClassVision AI maintains high-standard human-verifiable reference photographs for every enrolled student. Over academic semesters, students may change hairstyles, wear glasses, or experience lighting degradation during initial enrollment.

The **Student Rescan & Profile Update System** provides:
1. **Interactive Multi-Angle Rescanning:** Frontend webcam integration supporting independent capture of Frontal, Left 45°, and Right 45° portraits with visual positioning guides.
2. **Automated Photo Quality Gates:** Server-side heuristics rejecting underexposed, blurred, low-resolution, or multi-subject frames before acceptance.
3. **Selective Angle Replacement:** Ability to update a single angle (e.g. updating only Left 45°) without discarding existing valid Frontal or Right photographs.
4. **Non-Destructive Version History:** Automatic archival of superseded images to `data/student_photos/{student_id}/history/` backed by SQLite `student_photo_history` metadata.
5. **Pre-Registration Conflict Detection:** Dynamic roll number validation alerting staff when an entered roll number already exists and seamlessly transitioning to the update flow.

---

## 2. Multi-Angle Capture Workflow

```
+--------------------------------------------------------------------------------------------------+
|                                    STUDENT PROFILE MODAL (UI)                                    |
|                                                                                                  |
|    [Profile Details]    * [Rescan Photographs] *    [QR Credential]    [Audit Trail]             |
|                                                                                                  |
|    Select Angle to Capture:                                                                      |
|    (o) Frontal (Primary)      ( ) Left 45° Angle          ( ) Right 45° Angle                    |
|                                                                                                  |
|    +----------------------------------------------------------------------------------------+    |
|    |                                  WEBCAM LIVE FEED                                      |    |
|    |                                                                                        |    |
|    |                                    .-----------.                                       |    |
|    |                                  /               \                                     |    |
|    |                                 |   Face Oval     |                                    |    |
|    |                                 |   Guide         |                                    |    |
|    |                                  \               /                                     |    |
|    |                                    '-----------'                                       |    |
|    |                                                                                        |    |
|    +----------------------------------------------------------------------------------------+    |
|                                                                                                  |
|    [ CAPTURE PHOTO ]              [ RETAKE PHOTO ]              [ SAVE & UPDATE PROFILE ]        |
+--------------------------------------------------------------------------------------------------+
                                             |
                                             v POST /api/dataset/student/rescan-photos
+--------------------------------------------------------------------------------------------------+
|                                     BACKEND QUALITY EVALUATION                                   |
|                                (student_registration_service.py)                                 |
|                                                                                                  |
|    1. Dimension Check:        Width >= 240 px, Height >= 240 px                [ PASS / FAIL ]   |
|    2. Luminance Check:        45.0 <= Mean Brightness <= 225.0                 [ PASS / FAIL ]   |
|    3. Sharpness Check:        Laplacian Variance >= 45.0                       [ PASS / FAIL ]   |
|    4. Face Presence Check:    OpenCV Haar Cascade Face Detections >= 1         [ PASS / FAIL ]   |
|    5. Multi-Face Reject:      OpenCV Haar Cascade Face Detections <= 1         [ PASS / FAIL ]   |
|                                                                                                  |
+--------------------------------------------+-----------------------------------------------------+
                                             | All Checks Passed
                                             v
+--------------------------------------------------------------------------------------------------+
|                                    PERSISTENCE & VERSION ARCHIVE                                 |
|                                                                                                  |
|    1. Archive existing photo:   data/student_photos/{student_id}/history/frontal_20261106_*.jpg  |
|    2. Insert history record:    INSERT INTO student_photo_history(...)                           |
|    3. Save new master image:    data/student_photos/{student_id}/frontal.jpg                     |
|    4. Record audit log:         INSERT INTO student_audit_logs(action='PHOTO_RESCAN', ...)       |
|    5. Commit transaction:       Atomic DB commit across tables                                   |
+--------------------------------------------------------------------------------------------------+
```

---

## 3. Server-Side Quality Heuristics Specification

Each uploaded image (Base64 JPEG or PNG) is subjected to rigorous OpenCV-based analytical gates in `check_photo_quality`:

| Check Parameter | Mathematical Formulation | Acceptance Threshold | Failure Rejection Code |
| :--- | :--- | :--- | :--- |
| **Minimum Resolution** | $\min(W, H)$ | $\ge 240 \text{ pixels}$ | `Photo resolution too low (min 240x240 px)` |
| **Exposure / Brightness** | $\mu = \frac{1}{N} \sum_{(x,y)} I_{\text{gray}}(x,y)$ | $45.0 \le \mu \le 225.0$ | `Photo too dark` ($\mu < 45$) or `Photo overexposed` ($\mu > 225$) |
| **Focus / Sharpness** | $\sigma_{\Delta}^2 = \text{Var}(\nabla^2 I_{\text{gray}})$ | $\sigma_{\Delta}^2 \ge 45.0$ | `Photo too blurry (Laplacian variance < 45.0)` |
| **Face Centering & Presence** | $N_{\text{faces}} = |\text{HaarCascade}(I)|$ | $N_{\text{faces}} \ge 1$ | `No clearly visible face detected` |
| **Single-Subject Isolation** | $N_{\text{faces}} = |\text{HaarCascade}(I)|$ | $N_{\text{faces}} = 1$ | `Multiple faces detected in frame. Exactly 1 face required` |

### 3.1 Mathematical Formulation of Blur Detection
To detect out-of-focus or motion-blurred captures, the image is converted to single-channel 8-bit grayscale $I(x,y)$ and convolved with the standard 2D discrete Laplace operator kernel:
$$K = \begin{bmatrix} 0 & 1 & 0 \\ 1 & -4 & 1 \\ 0 & 1 & 0 \end{bmatrix}$$
$$\nabla^2 I(x,y) = I * K$$
The focus measure is defined as the sample variance of the convolved image:
$$\sigma_{\Delta}^2 = \frac{1}{M \cdot N} \sum_{x=0}^{M-1} \sum_{y=0}^{N-1} \left( \nabla^2 I(x,y) - \bar{\nabla}^2 I \right)^2$$
Images with $\sigma_{\Delta}^2 < 45.0$ are immediately rejected, prompting the student or instructor to retake the photograph under stable conditions.

---

## 4. Archival and History Management (`StudentPhotoHistory`)

To prevent accidental data loss and maintain institutional compliance trails, reference photos are never simply overwritten. When `rescan_and_update_photos` executes:
1. If an existing image file is present on disk at `photo_url`, it is moved to `data/student_photos/{student_id}/history/{photo_type}_{timestamp}_{uuid}.jpg`.
2. A record is inserted into `student_photo_history`:
   - `student_id`: Primary key of student (`stu_XXX`).
   - `photo_type`: `frontal`, `left`, or `right`.
   - `photo_path`: Relative disk path to archived asset.
   - `brightness`: Calculated float luminance $\mu$.
   - `sharpness`: Calculated float variance $\sigma_{\Delta}^2$.
   - `resolution_w` and `resolution_h`: Dimensions in pixels.
   - `reason`: `RESCAN` or `MANUAL_UPDATE`.
   - `archived_at`: UTC ISO timestamp.
3. The new photograph is written to the canonical path `data/student_photos/{student_id}/{photo_type}.jpg`.
4. If an unhandled exception occurs at any point during file manipulation or DB writes, the entire database transaction is rolled back, and disk operations are cleanly aborted.

---

## 5. Duplicate Prevention & "Update Existing Student" Flow

In high-volume registration scenarios, operators may attempt to register a student who already exists in the system.

### 5.1 Real-Time Conflict Detection
- In `StudentRegistrationModal.tsx`, as the operator inputs a Roll Number, a debounced query is dispatched to `GET /api/dataset/student/by-roll/{roll_no}`.
- If a record is matched:
  1. An alert banner appears displaying: *"Student already registered: [Name] (ID: [stu_XXX]). Switch to Update Existing Student mode?"*
  2. The submission button transitions from **Register Student** to **Update Existing Student**.
  3. Clicking this switches the payload parameter `update_if_exists = true`.
- On submission to `POST /api/dataset/student/capture-register`:
  - If `update_if_exists = false` and roll exists: HTTP 400 with detail `Roll number already registered`.
  - If `update_if_exists = true`: The existing student record is retrieved, their personal details and reference photos are updated, a `STUDENT_UPDATE` audit log is created, and the unique roll number is safely preserved.

---

## 6. Audit Trail Integration

All photographic updates trigger immutable audit trail entries in the `student_audit_logs` table:
```json
{
  "student_id": "stu_18",
  "action": "PHOTO_RESCAN",
  "performed_by": "TEACHER",
  "details": {
    "angles_updated": ["frontal", "left", "right"],
    "quality_metrics": {
      "frontal": {"brightness": 128.4, "sharpness": 154.2, "faces": 1},
      "left": {"brightness": 122.1, "sharpness": 141.8, "faces": 1},
      "right": {"brightness": 125.0, "sharpness": 148.6, "faces": 1}
    }
  },
  "created_at": "2026-11-06T18:00:00Z"
}
```
Teachers and administrators can view this complete timeline inside the **Audit Trail** tab of `StudentProfileModal.tsx`.

