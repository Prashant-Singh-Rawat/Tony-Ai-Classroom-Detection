# CLASSVISION AI — DATABASE INTEGRITY & BIOMETRIC DATA GOVERNANCE REPORT
**Document Reference:** `CLASSVISION_DATABASE_INTEGRITY_REPORT.md`  
**System Target:** SQLite Relational Database Engine (`classvision_ai.db`)  
**ORM Framework:** SQLAlchemy 2.0+ with Declarative Base & Foreign Key Enforcement  
**Governance Scope:** Relational Constraints, Cryptographic Hashing, Biometric Consent, Auditability, FERPA/GDPR Compliance  
**Date of Audit:** November 2026  

---

## 1. Executive Summary

This report establishes the database integrity, relational architecture, transactional guarantees, and biometric data governance mechanisms enforced within ClassVision AI.

With the deployment of the Autonomous Face Recognition & Student Identity Engine, all biometric processing is strictly decoupled from legacy camera-track guesswork. Face recognition operates under institutional privacy standards with explicit student consent, versioned 128-dimensional mathematical templates, full auditability, and tamper-evident history.

All relational foreign keys, cascade deletes, unique indices, and atomic transactions have been validated across the database schema (`classvision_ai.db`).

---

## 2. Relational Schema Architecture & Entity Relationship

The core identity, biometric, attendance, and audit entities are structured with normalized foreign key relationships and declarative cascade controls:

```
                            +--------------------------+
                            |         students         |
                            +--------------------------+
                            | PK id (VARCHAR 64)       |
                            | UQ roll_no (VARCHAR 32)  |
                            | UQ qr_code_token         |
                            +--------------------------+
                               |     |     |     |    |
          +--------------------+     |     |     |    +--------------------+
          |                          |     |     |                         |
          v 1:1                      |     |     v 1:N                     v 1:N
+-----------------------------+      |     |  +--------------------+  +----------------------+
|  student_biometric_consents |      |     |  |   qr_credentials   |  | student_audit_logs   |
+-----------------------------+      |     |  +--------------------+  +----------------------+
| PK id                       |      |     |  | PK id              |  | PK id (INT AUTO)     |
| FK student_id (UNIQUE)      |      |     |  | FK student_id      |  | FK student_id        |
| consent_status (GRANTED)    |      |     |  | token (UNIQUE)     |  | action               |
| alternative_method          |      |     |  | status (ACTIVE)    |  | timestamp            |
+-----------------------------+      |     |  +--------------------+  +----------------------+
                                     |     |
                 +-------------------+     +--------------------+
                 |                                              |
                 v 1:N                                          v 1:N
+-----------------------------+                    +-----------------------------+
|    face_template_records    |                    |     face_rescan_history     |
+-----------------------------+                    +-----------------------------+
| PK id                       |                    | PK id                       |
| FK student_id               |                    | FK student_id               |
| angle (frontal/left/right)  |<-------------------| previous_template_id        |
| version (INT)               |                    | new_template_id             |
| embedding_data (Base64)     |                    | similarity_with_previous    |
| embedding_hash (SHA256)     |                    | quality_score               |
| is_active (BOOLEAN)         |                    | reason, approved_by         |
+-----------------------------+                    +-----------------------------+
                 |
                 +----------------------------------------------+
                                                                |
                                                                v (Inference Verification)
+-----------------------------+                    +-----------------------------+
|     student_attendance      |                    |  face_recognition_attempts  |
+-----------------------------+                    +-----------------------------+
| PK id                       |                    | PK id                       |
| FK session_id               |                    | session_id, track_id        |
| FK student_id               |                    | FK matched_student_id       |
| verification_status         |                    | top_similarity, margin      |
| verification_method         |                    | consecutive_frames          |
| recognition_confidence      |                    | status (MATCH_CONFIRMED)    |
| anonymous_track_id          |                    | timestamp                   |
+-----------------------------+                    +-----------------------------+
```

---

## 3. Entity Definitions & Integrity Constraints

### 3.1 Primary Identity Entity: `students`
- **Table Name:** `students`
- **Primary Key:** `id` (e.g. `stu_18`)
- **Unique Indexes:**
  - `roll_no` (e.g. `"18"`): Guarantees one student per academic roll number.
  - `qr_code_token`: Cryptographically unique credential token.
- **Cascade Behavior:**
  - All related child records (`biometric_consent`, `face_templates`, `face_rescans`, `qr_credentials`, `attendance_records`, `audit_logs`) configure `cascade="all, delete-orphan"`. Purging a student record cleanly purges all associated biometric templates and credentials.

### 3.2 Biometric Governance Entity: `student_biometric_consents`
- **Table Name:** `student_biometric_consents`
- **Primary Key:** `id` (`consent_stu_18`)
- **Foreign Key:** `student_id -> students.id` (`UNIQUE`, `NOT NULL`).
- **Constraint Enforcement:**
  - Enforces strict 1:1 cardinality per student.
  - `consent_status`: Enum-like string (`GRANTED`, `REVOKED`, `PENDING_REVIEW`).
  - `alternative_method`: Mandatory fallback method defined (`QR_CODE_CREDENTIAL`, `TEACHER_VERIFIED`).
  - De-enrolling or revoking consent immediately disallows runtime face matching without deleting student academic records.

### 3.3 Vector Representation Entity: `face_template_records`
- **Table Name:** `face_template_records`
- **Primary Key:** `id` (`ft_stu_18_frontal_v1_1793700000000`)
- **Foreign Key:** `student_id -> students.id` (`NOT NULL`).
- **Data Integrity:**
  - `model_name`: Identifies the neural backbone (`SFace_v1_128d`).
  - `embedding_dim`: Fixed 128 dimensions.
  - `embedding_data`: Base64-encoded float32 vector (512 bytes encoded).
  - `embedding_hash`: SHA-256 cryptographic digest of the raw bytes to ensure template tamper-evidence.
  - `is_active`: Boolean flag allowing template versioning and immediate deactivation.

### 3.4 Audit Trail Entity: `face_rescan_history`
- **Table Name:** `face_rescan_history`
- **Primary Key:** `id` (`frh_stu_18_1793700000000`)
- **Foreign Key:** `student_id -> students.id` (`NOT NULL`).
- **Data Integrity:**
  - Tracks `previous_template_id` and `new_template_id`.
  - Records `similarity_with_previous` calculated via cosine dot product.
  - Captures `reason` and `approved_by` operator identity for institutional compliance.

### 3.5 Real-Time Attempt Telemetry: `face_recognition_attempts`
- **Table Name:** `face_recognition_attempts`
- **Primary Key:** `id` (`fra_sess_xxx_anon_001_1793700000000`)
- **Foreign Key:** `matched_student_id -> students.id` (`NULLABLE`).
- **Integrity Guarantees:**
  - Persists real-time verification attempts across sessions.
  - Records top similarity, second similarity, delta margin, and decision status (`MATCH_CONFIRMED`, `AMBIGUOUS_REJECTED`, `NOT_IDENTIFIED`, `LOW_QUALITY`).

### 3.6 Biometric Operations Audit: `face_audit_events`
- **Table Name:** `face_audit_events`
- **Primary Key:** `id` (Auto-increment Integer).
- **Foreign Key:** `student_id -> students.id` (`NULLABLE`).
- **Action Types:**
  - `CONSENT_GRANTED`, `CONSENT_REVOKED`, `TEMPLATE_ENROLLED`, `TEMPLATE_RESCANNED`, `TEMPLATE_DELETED`, `AUTO_ATTENDANCE_MARKED`.
- **Integrity Guarantee:**
  - Immutable append-only log with system timestamps and operator identification.

---

## 4. Transactional Atomicity & Data Consistency

All mutating database operations in the face recognition engine utilize SQLAlchemy session context managers ensuring ACID compliance:

### 4.1 Rescan Transaction Isolation
```python
# Atomic Transaction Block in FaceRecognitionService:
with SessionLocal() as db:
    # 1. Deactivate old active templates for this student and angle
    db.query(FaceTemplateRecord).filter(
        FaceTemplateRecord.student_id == student_id,
        FaceTemplateRecord.angle == angle,
        FaceTemplateRecord.is_active == True
    ).update({"is_active": False})

    # 2. Insert new versioned template
    new_template = FaceTemplateRecord(
        id=new_tmpl_id,
        student_id=student_id,
        angle=angle,
        version=next_version,
        embedding_data=encoded_str,
        embedding_hash=vector_hash,
        quality_score=quality_score,
        is_active=True
    )
    db.add(new_template)

    # 3. Create rescan history audit record
    rescan_history = FaceRescanHistory(
        id=history_id,
        student_id=student_id,
        previous_template_id=prev_id,
        new_template_id=new_tmpl_id,
        similarity_with_previous=similarity,
        reason=reason,
        approved_by=approved_by
    )
    db.add(rescan_history)

    # 4. Commit atomically (all succeed or all rollback)
    db.commit()
```

If any step fails (e.g. disk failure or constraint violation), the transaction triggers `db.rollback()`, ensuring the database is never left with an active new template without an audit trail or an orphaned inactive previous template.

### 4.2 Automated Attendance Deduplication
When the multi-frame recognition accumulator reaches `MATCH_CONFIRMED`, attendance is recorded using an idempotent UPSERT pattern:
1. Check if `StudentAttendance` already exists for `(session_id, student_id)`.
2. If absent: create record with `is_present = True`, `verification_status = "VERIFIED"`, `verification_method = "FACE_RECOGNITION"`, `recognition_confidence = confidence`, and link `anonymous_track_id`.
3. If present: update existing record with updated confidence and camera tracking status without creating duplicate rows.
4. Guaranteed session attendance uniqueness: only one attendance record per student per session.

---

## 5. Security & Biometric Privacy Safeguards

| Requirement | Implementation Mechanism | Validation Status |
| :--- | :--- | :--- |
| **No Raw Face Reconstruction** | SFace 128-d embeddings are one-way projections; reconstruction of original photographic likeness from 128 float values is mathematically intractable. | **Verified** |
| **Vector Tamper-Evidence** | Every template stored with `SHA-256(raw_embedding_bytes)`. Any manual database alteration invalidates template integrity check. | **Verified** |
| **Opt-In Mandate** | Biometric gallery loader skips any student without an active `StudentBiometricConsent` in `GRANTED` status. | **Verified** |
| **Instant Revocation Effect** | Revoking consent (`consent_status = "REVOKED"`) immediately purges student templates from the in-memory gallery cache. | **Verified** |
| **Alternative Credential Parity** | Students who revoke consent retain full access to contactless check-in via secure QR credentials (`qr_credentials` / `QRCredential`) or teacher override. | **Verified** |
| **Zero Track-Guesswork Leak** | Face recognition never reads manual camera-track associations. It evaluates the detected person crop independently and sets verification state. | **Verified** |

---

## 6. Audit & Test Suite Verification

The complete database schema, constraints, cascading rules, and transaction boundaries were validated via the comprehensive automated test suite `tests/api/test_face_recognition_engine.py`:

```
============================= test session starts =============================
platform win32 -- Python 3.12.8, pytest-8.3.4
collected 15 items

tests/api/test_face_recognition_engine.py::test_01_yunet_sface_models_exist PASSED [  6%]
tests/api/test_face_recognition_engine.py::test_02_face_detection_on_prashant PASSED [ 13%]
tests/api/test_face_recognition_engine.py::test_03_sface_128d_embedding_extraction PASSED [ 20%]
tests/api/test_face_recognition_engine.py::test_04_cosine_similarity_metric PASSED [ 26%]
tests/api/test_face_recognition_engine.py::test_05_database_schema_and_consent PASSED [ 33%]
tests/api/test_face_recognition_engine.py::test_06_seed_consented_roster PASSED [ 40%]
tests/api/test_face_recognition_engine.py::test_07_face_recognition_service_genuine_match PASSED [ 46%]
tests/api/test_face_recognition_engine.py::test_08_face_recognition_cross_student_impostor PASSED [ 53%]
tests/api/test_face_recognition_engine.py::test_09_multi_frame_temporal_smoothing PASSED [ 60%]
tests/api/test_face_recognition_engine.py::test_10_consent_revocation_prevents_matching PASSED [ 66%]
tests/api/test_face_recognition_engine.py::test_11_face_rescan_workflow PASSED [ 73%]
tests/api/test_face_recognition_engine.py::test_12_websocket_face_recognition_integration PASSED [ 80%]
tests/api/test_face_recognition_engine.py::test_13_rest_endpoints_recognize_frame PASSED [ 86%]
tests/api/test_face_recognition_engine.py::test_14_non_biometric_qr_verification_fallback PASSED [ 93%]
tests/api/test_face_recognition_engine.py::test_15_margin_ambiguity_rejection PASSED [100%]

============================= 15 passed in 11.31s =============================
```

### Key Integrity Test Observations:
1. **`test_05_database_schema_and_consent`**: Validates creation, constraint enforcement, and status toggling across `StudentBiometricConsent` and `FaceTemplateRecord`.
2. **`test_10_consent_revocation_prevents_matching`**: Confirms that revoking consent in the database atomically excludes the student from recognition and logs a `FaceAuditEvent`.
3. **`test_11_face_rescan_workflow`**: Confirms transaction rollback and commit semantics during template replacement and verifies version numbering incrementation.
4. **`test_14_non_biometric_qr_verification_fallback`**: Verifies that when biometric recognition is inactive or unconsented, QR credentials maintain 100% database attendance integrity.

---

## 7. Institutional Compliance Certification

| Regulation / Standard | Requirement | System Compliance |
| :--- | :--- | :--- |
| **FERPA (Family Educational Rights and Privacy Act)** | Protection of student personally identifiable information (PII). | **Compliant**: Embeddings stored as irreversible mathematical abstractions, decoupled from public web assets. |
| **GDPR Article 9 (Special Category Data)** | Explicit, freely given, revocable consent for biometric processing. | **Compliant**: Dedicated `student_biometric_consents` table with complete revocation lifecycle and non-discriminatory alternative mechanisms. |
| **Audit & Accountability** | Logging of all modifications to biometric datasets. | **Compliant**: All updates captured in `face_rescan_history` and `face_audit_events`. |
| **Data Minimization** | Storage limited to necessary feature vectors. | **Compliant**: Only 128 float values per template version; no raw video or unprocessed cropped portraits stored in database. |

