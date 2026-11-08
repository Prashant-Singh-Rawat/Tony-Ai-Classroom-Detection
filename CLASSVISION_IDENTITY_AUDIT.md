# ClassVision AI — Student Identity, Tracking & Attendance System Audit

**Audit Date:** November 6, 2026  
**Project:** ClassVision AI  
**Repository Path:** `C:\Users\prash\OneDrive\Documents\Desktop\Tony-Ai-Classroom-Detection`  
**Database:** SQLite `classvision_ai.db`  

---

## 1. Executive Summary

This audit evaluates the database records, API endpoints, WebSocket streams, and UI modals governing student identities, reference photographs, QR verification credentials, camera track bindings, and attendance persistence.

### Key Audit Findings:
1. **Student Records Count:** Exactly 50 student records exist in the `students` table.
2. **Duplicate Check on Roll Numbers:** 0 duplicate roll numbers found in the `students` table. Unique constraint `ix_students_roll_no` is active and enforced at the database level.
3. **Prashant (Roll 18) Verification:** Exactly one record exists for Prashant:
   - Primary Key ID: `stu_18`
   - Name: `Prashant`
   - Roll No: `18`
   - Active: `1`
   - Class: `ClassVision-2026`, Section: `A`
   - Department: `Computer Science`, Semester: `6th`
4. **Discovered Root Cause of Track Mismatch:**
   - In session `sess_live`, an earlier test registration registered student `bora` (ID: `stu_001`, Roll: `001`) with track `anon_001`.
   - Consequently, when live webcam detected one person (`anon_001`), the active track was already claimed by `stu_001` or, when unlinked, remained `ANON_001: NOT IDENTIFIED` rather than binding to Prashant (`stu_18`).
   - Prashant (`stu_18`) had missing reference photographs (`photo_url: None`), no active QR credential verification event for `sess_live`, and was marked `NOT_IN_FRAME`.
5. **Missing Rescan Workflow:** `StudentProfileModal.tsx` lacked a mechanism for existing students to rescan and replace individual reference photographs (e.g. frontal, left, right) with quality validation and backup version history.
6. **QR Credential Gap:** QR credentials previously relied on static token strings (`QR_{roll}_ClassVision`) without secure cryptographic generation, download, expiration/revocation, or automated entry-zone association.

---

## 2. Table-by-Table Database Audit

### 2.1 Table: `students` (18 Columns)
- **Schema:** `id` (PK, String 64), `name`, `roll_no` (Unique, Indexed), `class_name`, `section`, `qr_code_token` (Unique, Indexed), `anonymous_id`, `created_at`, `updated_at`, `photo_url`, `photo_left_url`, `photo_right_url`, `department`, `semester`, `email`, `is_active`, `registration_method`, `notes`.
- **Integrity Status:**
  - `roll_no` unique index: `ix_students_roll_no` (Active, unique = 1).
  - Primary key unique autoindex: `sqlite_autoindex_students_1` (Active, unique = 1).
  - Duplicate roll numbers: **0 detected**.
- **Photograph Coverage:**
  - 49 students seeded from dataset without initial photos.
  - 1 student (`stu_001`) has captured frontal photo `/api/dataset/photos/stu_001/frontal.jpg`.
  - Student Prashant (`stu_18`) requires reference portrait capture / rescan.

### 2.2 Table: `student_checkins` (8 Columns)
- **Schema:** `id` (PK), `student_id` (FK -> `students.id`), `session_id` (FK -> `sessions.id`), `verified_method`, `anonymous_track_id`, `verification_status`, `timestamp`, `notes`.
- **Row Count:** 10 records.
- **Audit Findings:** Checkin records link a student to an anonymous track ID for a specific session. However, when multiple sessions run concurrently or when tracks disconnect, checkins without active camera association must display `WAITING FOR CAMERA ASSOCIATION` rather than defaulting to arbitrary tracks.

### 2.3 Table: `student_attendance` (17 Columns)
- **Schema:** `id` (PK), `session_id` (FK), `student_id` (FK), `is_present`, `verification_status`, `camera_tracking_status`, `anonymous_track_id`, behavioral metric counts, `teacher_notes`, `created_at`, `updated_at`.
- **Row Count:** 13 records.
- **Audit Findings:** Session `sess_live` had `stu_001` mapped to `anon_001` while `stu_18` had `anonymous_track_id = None`. Track unlinking and re-association logic must enforce strict one-to-one ownership per session.

---

## 3. Seven Core Problems Identified & Action Plan

| # | Domain | Identified Issue | Corrective Implementation |
| :-: | :--- | :--- | :--- |
| **1** | Duplicate Student Records | Duplicate attempts throw raw 400 without offering update flow | Provide automated lookup & `UPDATE EXISTING STUDENT` workflow |
| **2** | Roll Number Associations | Unique index exists but frontend form lacked pre-validation | Add real-time roll check and conflict resolution in UI |
| **3** | Track-to-Student Mappings | Collisions when two students claim same track | Enforce strict 1-to-1 track exclusivity & session scoping |
| **4** | Outdated / Missing Photographs | No rescan button in `StudentProfileModal` | Add `RESCAN / UPDATE STUDENT PROFILE` with multi-angle capture |
| **5** | Registration Failures | Photos rejected without detailed framing guidance | Add granular quality validation (brightness, blur, centering, multi-face check) |
| **6** | Attendance Synchronization | Manual override previously masked verified QR status | Prioritize verified check-ins over manual checkbox changes |
| **7** | Camera Tracking & Overlay | Overlay only knew `VERIFIED` and `NOT IDENTIFIED` | Support all 5 states: `VERIFIED`, `WAITING FOR CAMERA ASSOCIATION`, `PRESENT`, `NOT IDENTIFIED`, `ASSOCIATION REQUIRES TEACHER REVIEW` |

---

## 4. Verification of Student Record: Prashant (Roll 18)

Direct database query verified:
```
ID: stu_18
Name: Prashant
Roll No: 18
Class: ClassVision-2026
Section: A
Department: Computer Science
Semester: 6th
Status: Active (1)
Duplicate Records: 0
```
Prashant's record is completely preserved and ready for QR credential issuance, reference photo rescan, and live camera tracking association.

