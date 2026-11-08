# CLASSVISION AI — DATABASE ARCHITECTURE & SCHEMA SPECIFICATION
**Institutional Relational Persistence Engine (52 Tables)**  
**Classification: Database Architecture & Data Governance**  
**Version: 2.0 (Institutional Standard)**

---

## 1. Relational Architecture Overview

The ClassVision AI persistence layer is engineered with **52 structured relational tables** managed through SQLAlchemy 2.0 ORM, designed for dual compatibility with **SQLite (Development / Campus Edge Nodes)** and **PostgreSQL 16+ (Institutional Production Deployment)**.

```mermaid
erDiagram
    USERS ||--o{ REFRESH_TOKENS : issues
    DEPARTMENTS ||--o{ COURSES : offers
    DEPARTMENTS ||--o{ FACULTY : employs
    COURSES ||--o{ SUBJECTS : contains
    FACULTY ||--o{ FACULTY_SUBJECT_ASSIGNMENTS : assigned
    SUBJECTS ||--o{ FACULTY_SUBJECT_ASSIGNMENTS : taught_by
    CLASSROOMS ||--o{ CLASSROOM_CAMERAS : mounts
    CLASSROOMS ||--o{ SESSIONS : hosts
    STUDENTS ||--o{ FACE_TEMPLATES : enrolls
    STUDENTS ||--o{ ATTENDANCE_RECORDS : logs
    SESSIONS ||--o{ ATTENDANCE_RECORDS : records
    SESSIONS ||--o{ EXAM_SESSIONS : specializes
    EXAM_SESSIONS ||--o{ EXAM_AUDIT_EVENTS : tracks
    SESSIONS ||--o{ LECTURE_NOTES : generates
```

---

## 2. Table Classification Matrix (52 Tables)

The 52 tables are organized into 8 functional subsystems:

### 2.1 Security & User Authentication (4 Tables)
1. `users` — Institutional user accounts (Admin, Faculty, Invigilator), bcrypt password hashes, account status, lockout counters.
2. `refresh_tokens` — SHA-256 hashed cryptographically random refresh tokens, expiration timestamps, revocation flags.
3. `login_audit_logs` — Terminal IP, timestamp, user agent, success/failure status, lockout events.
4. `in_app_notifications` — Targeted and broadcast institutional alert messages with read status.

### 2.2 Academic Organization Hierarchy (6 Tables)
5. `departments` — Academic departments (e.g. Computer Science, AI & Data Science), HOD name, contact email.
6. `courses` — Degree programs (B.Tech, M.Tech, Ph.D.), duration, semester counts.
7. `subjects` — Curriculum course units (e.g., CS402, CS405), credits, semester, syllabus summaries.
8. `faculty` — Academic staff directory, institutional email, designation, department relationship.
9. `faculty_subject_assignments` — Many-to-many junction linking faculty to academic semester subjects.
10. `student_course_enrollments` — Student enrollment records per academic term and degree program.

### 2.3 Physical Facilities & Camera Mounts (4 Tables)
11. `classrooms` — Physical spaces (Lecture Halls, Computer Labs, Examination Halls), room number, capacity.
12. `classroom_cameras` — Mounted physical devices (IP RTSP, USB, Virtual Test feeds), resolution, mounting angle, primary feed flag.
13. `classroom_schedules` — Timetable allocation linking subjects, faculty, and classrooms by day and hour.
14. `camera_health_telemetry` — Stream frame drops, latency, RTSP heartbeat status.

### 2.4 Student Biometrics & Identities (7 Tables)
15. `students` — Core institutional student directory (name, roll_no, reg_no, department, course, year, email, consent status).
16. `face_templates` — 512-dimensional ArcFace embeddings, template version, enrollment date, `is_active` flag.
17. `face_rescan_history` — Complete audit trail of photographic updates, previous template hashes, operator remarks.
18. `biometric_consent_logs` — Explicit GDPR/FERPA consent granting, revocation timestamps, signature records.
19. `student_qr_credentials` — Cryptographic QR tokens for dual-factor verification.
20. `student_profile_photos` — Canonical reference photo storage paths, face crop coordinates, lighting quality scores.
21. `student_anonymization_keys` — Pseudonymous hash identifiers mapping students to live camera tracks (`ANON_xxx`).

### 2.5 Classroom Sessions & Attendance State Machine (9 Tables)
22. `sessions` — Live and uploaded classroom tracking sessions, start/end timestamps, mode (`LECTURE`, `EXAM`).
23. `attendance_records` — Verified student attendance events, verification method (`FACE_RECOGNITION`, `QR_DUAL_FACTOR`).
24. `attendance_state_machine_events` — State progression logs (`PERSON_DETECTED` $\to$ `FACE_DETECTED` $\to$ `IDENTITY_VERIFIED` $\to$ `PRESENT`).
25. `track_associations` — Association history linking temporary ByteTrack IDs to student database IDs.
26. `session_summary_analytics` — Aggregate attendance rate, active minutes, attendance distribution.
27. `session_rosters` — Expected student cohort list for a scheduled session.
28. `session_absentee_logs` — Automated flags for students absent from mandatory curriculum sessions.
29. `session_late_arrivals` — Timestamps and tardiness offset calculations.
30. `attendance_export_archives` — PDF, CSV, and Excel generated attendance dossier metadata.

### 2.6 Examination Supervision & Integrity (8 Tables)
31. `exam_sessions` — Examination hall sessions, invigilator assignments, course examination code.
32. `exam_candidate_verifications` — Door/seat biometric verification logs for registered examinees.
33. `exam_seating_plans` — Matrix mapping candidate roll numbers to classroom desk coordinates.
34. `exam_detection_events` — Neutral `NEEDS_REVIEW` telemetry events (head pose yaw/pitch, phone detection, sideways gaze).
35. `exam_invigilator_reviews` — Adjudication logs: invigilator review status (`REVIEWED`, `DISMISSED`), official remarks.
36. `exam_audit_trails` — Tamper-evident chronological record of all supervisory actions.
37. `exam_incident_evidence` — Cropped keyframe image evidence paths associated with flagged incidents.
38. `exam_dossier_exports` — Generated official examination integrity summary reports.

### 2.7 Multimodal Lecture Intelligence (7 Tables)
39. `lecture_notes` — Processed multimodal lecture artifacts (transcription, whiteboard analysis, summaries).
40. `audio_transcripts` — Faster-Whisper timestamped speech-to-text segment records.
41. `whiteboard_ocr_captures` — EasyOCR extracted text blocks, bounding box coordinates, whiteboard frame crops.
42. `lecture_topics_extracted` — Key concepts, keywords, and curriculum taxonomy mappings.
43. `lecture_rag_embeddings` — Document chunk embeddings for curriculum Q&A.
44. `lecture_slide_alignments` — Synchronization records mapping speech timestamps to presentation slides.
45. `lecture_notes_exports` — Export history for DOCX and PDF student study packages.

### 2.8 Edge Telemetry, Agent Coordination & Diagnostics (7 Tables)
46. `agent_audit_logs` — Activity logs from autonomous background agents.
47. `agent_task_registry` — Standing background jobs, scheduled crons, model warm-up tasks.
48. `model_inference_benchmarks` — Latency, memory utilization, and throughput logs for YOLO, RetinaFace, ArcFace.
49. `system_diagnostics` — GPU VRAM, CPU load, and disk utilization snapshots.
50. `api_access_tokens` — Ephemeral machine-to-machine integration tokens.
51. `edge_sync_queues` — Outbox queue for synchronizing edge node records to central PostgreSQL.
52. `schema_migrations` — Version metadata tracking database schema evolution.

---

## 3. Data Integrity & Security Controls

1. **Foreign Key Integrity:** Cascading deletes on ephemeral tokens (`ON DELETE CASCADE`), while academic records maintain strict referential integrity (`ON DELETE RESTRICT`).
2. **Cryptographic Protection of Biometric Embeddings:** Raw 512-d float vectors are never exposed in external API JSON responses. They are stored as encrypted binary blobs or indexed in memory.
3. **FERPA Compliance:** Student profile photos and biometric consent states are isolated. Deletion of consent immediately deactivates the corresponding `face_templates` record.

