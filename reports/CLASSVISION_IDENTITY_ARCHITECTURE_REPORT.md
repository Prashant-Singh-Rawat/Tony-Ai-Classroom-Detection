# CLASSVISION AI — IDENTITY ARCHITECTURE & LIFECYCLE SPECIFICATION

**Document Version:** 2.0.0  
**Status:** Validated & Production-Ready  
**Scope:** Identity Lifecycle, QR Credential Security, Session-Bound Association, Roster Sync

---

## 1. Executive Architecture Summary

ClassVision AI enforces a deterministic, zero-biometric identity management model designed for modern classroom environments. In compliance with strict institutional data privacy policies and computational efficiency constraints, **no live facial recognition, face embeddings, or vector database biometrics are utilized**. 

Instead, the identity system couples:
1. **Authoritative Canonical Student Records:** Master student identities indexed by UUID (`stu_XXX`) and unique institutional Roll Numbers.
2. **Permanent Cryptographic QR Credentials:** Non-guessable high-entropy tokens (`CV-QR-<uuid_hex>`) physically presented or scanned at classroom check-in gates.
3. **Session-Scoped Anonymous Tracking:** Dynamic ByteTrack vision tracks (`anon_XXX`) bound 1-to-1 to verified student identities within an active lecture session.
4. **Human-Auditable Visual Verification:** Multi-angle reference photography (Frontal, Left 45°, Right 45°) serving purely as instructor-verifiable visual proof cards, with historical audit backups and automated quality gates.

```
+--------------------------------------------------------------------------------------------------+
|                                    CLASSROOM ENTRANCE GATE                                       |
|                                                                                                  |
|   +-----------------------+              +------------------------+                              |
|   | Student QR Credential |              | Physical ID Card /     |                              |
|   | (CV-QR-<uuid_hex>)    |              | Roll Number Entry      |                              |
|   +-----------+-----------+              +-----------+------------+                              |
|               |                                      |                                           |
|               +------------------+-------------------+                                           |
|                                  |                                                               |
|                                  v                                                               |
|                   +-------------------------------+                                              |
|                   |  Verification Gate Controller |                                              |
|                   |  (qr_credential_service.py)   |                                              |
|                   +---------------+---------------+                                              |
|                                   |                                                              |
|                     Valid Token / | Idempotent Check-in                                          |
|                     Roll Match    v                                                              |
|                   +-------------------------------+                                              |
|                   |  Attendance Ledger (SQLite)   |                                              |
|                   |  student_checkins: PRESENT    |                                              |
|                   +---------------+---------------+                                              |
+-----------------------------------|--------------------------------------------------------------+
                                    |
                                    v
+--------------------------------------------------------------------------------------------------+
|                                    ACTIVE LECTURE SESSION                                        |
|                                                                                                  |
|   +----------------------+                               +-----------------------------------+   |
|   | Live Camera Stream   |                               | Session Track Association Manager |   |
|   | 30 FPS / HD Video    |                               | (1 Student <---> 1 Track ID)      |   |
|   +----------+-----------+                               +-----------------+-----------------+   |
|              |                                                             |                     |
|              v                                                             |                     |
|   +----------------------+                                                 |                     |
|   | YOLO26 / ByteTrack   |                                                 |                     |
|   | Vision Engine        |                                                 |                     |
|   +----------+-----------+                                                 |                     |
|              |                                                             |                     |
|              v New Spatial Detections                                      |                     |
|   +----------------------+                                                 |                     |
|   | Anonymous Track IDs  | <===============================================+                     |
|   | (anon_001, etc.)     | Bind Verified Student                                                 |
|   +----------+-----------+                                                                       |
|              |                                                                                   |
|              +--------------------------+----------------------------+                           |
|                                         |                            |                           |
|                                         v                            v                           |
|                               +--------------------+       +--------------------+                |
|                               | Camera HUD Overlay |       | Live Roster Panel  |                |
|                               | PRASHANT (Roll 18) |       | PRASHANT: VERIFIED |                |
|                               | anon_001 [TRACKED] |       | anon_001 [TRACKED] |                |
|                               +--------------------+       +--------------------+                |
+--------------------------------------------------------------------------------------------------+
```

---

## 2. Core Identity Entities & Database Schema

The identity subsystem is modeled in SQLite with strict foreign key constraints and transactional integrity:

### 2.1 Entity Relationship Diagram

```mermaid
erDiagram
    STUDENT ||--o{ STUDENT_CHECKIN : logs
    STUDENT ||--o{ STUDENT_ATTENDANCE : aggregates
    STUDENT ||--o{ STUDENT_PHOTO_HISTORY : archives
    STUDENT ||--o{ STUDENT_AUDIT_LOG : tracks
    STUDENT ||--o| QR_CREDENTIAL : owns

    STUDENT {
        string id PK "stu_XXX"
        string roll_no UK "Unique Roll No"
        string name "Student Full Name"
        string class_name "Enrolled Class"
        string email "Student Email"
        string photo_url "Path to frontal.jpg"
        string photo_left_url "Path to left.jpg"
        string photo_right_url "Path to right.jpg"
        boolean is_active "Active Status"
        datetime created_at
        datetime updated_at
    }

    QR_CREDENTIAL {
        string id PK "UUID hex"
        string student_id FK "stu_XXX"
        string credential_token UK "CV-QR-<uuid_hex>"
        string qr_image_path "Path to generated PNG"
        datetime issued_at
        datetime revoked_at
        boolean is_active "True until revoked"
    }

    STUDENT_PHOTO_HISTORY {
        integer id PK "Autoincrement"
        string student_id FK "stu_XXX"
        string photo_type "frontal | left | right"
        string photo_path "Archived filepath"
        float brightness "Calculated luminance"
        float sharpness "Laplacian variance"
        integer resolution_w "Width in px"
        integer resolution_h "Height in px"
        string reason "RESCAN | UPDATE"
        datetime archived_at
    }

    STUDENT_AUDIT_LOG {
        integer id PK "Autoincrement"
        string student_id FK "stu_XXX"
        string action "REGISTER | RESCAN | QR_ISSUE"
        string performed_by "TEACHER | STUDENT | SYSTEM"
        string details "JSON payload"
        datetime created_at
    }

    STUDENT_CHECKIN {
        integer id PK "Autoincrement"
        string student_id FK "stu_XXX"
        string session_id "Session Identifier"
        datetime checkin_time
        string verification_method "QR_CODE | MANUAL_OVERRIDE | ROLL_CALL"
        string status "PRESENT | LATE"
        string anonymous_track_id "anon_XXX"
    }

    STUDENT_ATTENDANCE {
        integer id PK "Autoincrement"
        string student_id FK "stu_XXX"
        string session_id "Session Identifier"
        boolean is_present
        string verification_status "VERIFIED | WAITING"
        string camera_tracking_status "TRACKED | UNTRACKED"
        string anonymous_track_id "anon_XXX"
    }
```

---

## 3. QR Credential Lifecycle & Cryptographic Security

Every student enrolled in ClassVision AI possesses an immutable QR credential managed by `QRCredentialService`.

### 3.1 Token Format and Entropy
- **Prefix:** `CV-QR-`
- **Payload:** 24-character hexadecimal representation generated via CSPRNG (`uuid.uuid4().hex[:24]`).
- **Uniqueness:** Backed by SQLite unique constraints (`UNIQUE(credential_token)`).
- **Collision Probability:** Less than $10^{-28}$ across the entire institutional deployment.

### 3.2 Issuance, Revocation, and Regeneration
1. **Issuance:** On initial registration or on-demand request (`POST /api/dataset/qr/regenerate`), existing active tokens for that student are marked `is_active = False` with `revoked_at = utcnow()`. A fresh high-entropy token is minted and rendered to a 256x256 PNG barcode stored in `data/qr_codes/{student_id}_{token}.png`.
2. **Revocation:** In cases of compromised credentials or student off-boarding (`POST /api/dataset/qr/revoke`), the token is permanently deactivated.
3. **Verification:** `POST /api/dataset/qr/verify` parses the token payload, executes an indexed lookup on `is_active = 1`, and if valid:
   - Identifies the corresponding `Student` model.
   - Marks attendance as `PRESENT` in `student_checkins`.
   - Generates an immutable entry in `StudentAuditLog`.
   - Broadcasts verification state to WebSocket clients.

---

## 4. Track Association & Session Isolation Engine

### 4.1 Strict 1-to-1 Association Invariant
A critical defect identified in legacy versions was track bleeding, where `anon_001` was bound to multiple students simultaneously or persistent between distinct lecture sessions.

ClassVision AI implements strict isolation:
$$\forall s_1, s_2 \in \text{Students}, \quad \forall t \in \text{Tracks}, \quad \text{Bind}(s_1, t) \wedge \text{Bind}(s_2, t) \iff s_1 = s_2$$
$$\forall t_1, t_2 \in \text{Tracks}, \quad \forall s \in \text{Students}, \quad \text{Bind}(s, t_1) \wedge \text{Bind}(s, t_2) \iff t_1 = t_2$$

### 4.2 State Transition Matrix
When a person enters the camera field of view:
1. **Detection & Tracking:** ByteTrack assigns a transient track ID (`anon_XXX`).
2. **Association Check:** The engine evaluates if `anon_XXX` has an active binding in the current `session_id`.
   - *If Unbound:* Displays `ANON_XXX: NOT IDENTIFIED` on the live HUD overlay.
   - *If Bound:* Displays `STUDENT_NAME (Roll XX) | anon_XXX [TRACKED]`.
3. **Session Reset Safeguard:** On session termination (`POST /api/dataset/tracks/reset`), all transient associations (`anonymous_track_id`) are erased from the in-memory lookup cache and marked inactive. Historical check-in logs and attendance records remain permanently preserved.

---

## 5. Architectural Verification & Zero-Biometrics Guarantee

ClassVision AI strictly adheres to the following compliance standards:
- **Zero Facial Embeddings:** The system never executes FaceNet, ArcFace, dlib shape predictor embeddings, or vector cosine distance calculations.
- **Reference Photos as Visual Proof:** Photographs are stored on local disk under `data/student_photos/{student_id}/` strictly for administrative audit, UI roster rendering, and teacher spot-checks.
- **Quality Gates:** Photos uploaded or captured via webcam are evaluated exclusively using geometric heuristics (OpenCV Haar Cascade face count, Laplacian variance for blur, and grayscale luminance histograms). No identity inferences are drawn from pixels.

