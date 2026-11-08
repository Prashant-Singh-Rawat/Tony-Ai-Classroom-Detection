# ClassVision AI — Comprehensive System Audit Report
**Enterprise University Classroom Intelligence, Smart Attendance & Academic Management Platform**  
*Document Version:* 2.0.0 (Phase 1 Baseline Audit)  
*Date:* November 2026  
*Repository Root:* `C:\Users\prash\OneDrive\Documents\Desktop\Tony-Ai-Classroom-Detection`  
*Auditor:* Senior Full-Stack Software Architect, Computer Vision Specialist & Database Architect

---

## 1. Executive Summary

A comprehensive architectural and functional audit of the `ClassVision AI` repository was conducted across the frontend (React 19 + TypeScript + Vite), backend (FastAPI + Python 3.14), database (SQLite + PostgreSQL dual layer), biometric pipeline (RetinaFace + ArcFace + OpenCV), behavioral tracking (YOLOv8/11 Pose + ByteTrack), multimodal speech & OCR (Faster-Whisper + EasyOCR), and reporting subsystems.

The repository possesses strong foundational AI and computer vision modules, including a recently upgraded RetinaFace + ArcFace 512-d biometric engine and an 11-stage lecture notes generation pipeline. However, to transform this application into a true **Institutional University ERP Platform**, significant structural gaps in **authentication, role-based access control, institutional hierarchy (departments, courses, classrooms, faculty, invigilators), and UI consistency** must be resolved.

```
System Health & Maturity Dashboard:
+---------------------------------------------------------------------------------+
| Component                       Maturity   Status                               |
+---------------------------------------------------------------------------------+
| Biometric Face Engine (ArcFace)  95%       Fully operational (RetinaFace/ArcFace)|
| Pose & Spatial Tracking (YOLO)   90%       Functional (YOLO11-pose + ByteTrack) |
| AI Lecture Notes Pipeline        85%       Functional (Whisper + OCR + PDF/DOCX)|
| Attendance State Machine         90%       Strict invariants enforced           |
| Student Database Management      75%       Core exists; lacks academic hierarchy|
| Exam Monitoring Subsystem        70%       Core routes exist; lacks UI linkage  |
| Authentication & Role Portals    20%       MISSING: No JWT, no users table      |
| University Faculty/Invigilators  10%       MISSING: No faculty/staff entities   |
| Multi-Classroom Management       15%       MISSING: No classroom entities       |
| Role-Based ERP UI System         25%       NEEDS REDESIGN: No role-based nav    |
| In-App Notification Engine       10%       MISSING: No user alert notifications |
+---------------------------------------------------------------------------------+
```

---

## 2. Detailed Subsystem Audit

### 2.1 Authentication, Authorization & User Management
- **Current State:**
  - No database table exists for `users`, `roles`, `permissions`, `faculty`, or `invigilators`.
  - The frontend `LandingPage.tsx` displays a cosmetic role selector (`instructor`, `admin`, `observer`) with a static mock email (`academic.evaluator@institution.edu`) that immediately bypasses authentication and navigates directly to `/dashboard`.
  - No JWT token generation, refresh token rotation, bcrypt/argon2id password hashing, session expiration, or login attempt throttling exists.
- **Identified Risk:**
  - Any user can access any URL endpoint without credential verification. There is no isolation between administrative settings, faculty course controls, and invigilator exam supervision.
- **Required Action (Phase 3 & 4):**
  - Create `users`, `roles`, `faculty`, and `invigilators` tables with bcrypt/argon2id password hashing.
  - Implement JWT authentication endpoints (`/api/auth/login`, `/api/auth/refresh`, `/api/auth/me`, `/api/auth/logout`, `/api/auth/change-password`).
  - Seed initial institutional accounts (`ADMIN-001`, `FAC-001`, `INV-001`) with mandatory first-login password change.
  - Implement role-based route guards and customized navigation layouts.

---

### 2.2 Frontend Architecture & UI/UX Design
- **Current State:**
  - Modern React 19 + TypeScript + Vite stack.
  - The UI uses Tailwind CSS, but the styling mixes gaming/dark accents with generic dashboard components.
  - The navigation sidebar is static and does not adapt to user roles.
  - No unified toast notification system, loading skeletons, or standardized empty/error states exist across pages.
- **Identified Deficiencies:**
  - Lack of a coherent University ERP visual identity (Navy/Royal-Blue primary, clean white/light-grey cards, emerald accents).
  - Faculty cannot access a dedicated "My Subjects" or "My Classrooms" view.
  - Invigilators are forced to see administrative settings and student biometric rescan tools that they should not have permissions to access.
- **Required Action (Phase 2):**
  - Implement an enterprise University ERP design system:
    - Primary Palette: Deep Navy (`#0A192F`, `#1E3A8A`), Slate (`#334155`), Emerald (`#059669`).
    - Surfaces: Clean white (`#FFFFFF`) with subtle border lines (`#E2E8F0`) and soft shadows (`shadow-xs`, `shadow-sm`).
    - Dedicated Role-Based Sidebars:
      - **Administrator:** 14 navigation items (Overview, Students, Faculty, Invigilators, Departments, Courses, Classrooms, Attendance, Exams, Lecture Notes, Reports, Users, Audits, Settings).
      - **Faculty:** 11 navigation items (Dashboard, My Subjects, My Classrooms, Live Classroom, Smart Attendance, Video Upload, Lecture Notes, My Students, Attendance History, Reports, My Profile).
      - **Invigilator:** 10 navigation items (Exam Dashboard, Assigned Halls, Start Exam, Candidate Verification, Live Exam, Detection Events, Review Queue, Student Records, Reports, My Profile).
  - Add reusable UI components: Toast notifications, Modal dialogs, Loading skeletons, Empty states, Searchable filter bars.

---

### 2.3 Student & Faculty Database Models
- **Current State:**
  - `Student` model exists in SQLite (`classvision_ai.db`) with 50 enrolled student records.
  - Fields currently populated: `id`, `name`, `roll_no`, `class_name`, `section`, `department`, `is_active`.
  - Missing academic fields: `reg_no`, `course`, `semester`, `email`, `phone`, `enrollment_year`.
  - Completely missing models: `Faculty`, `Invigilator`, `Department`, `Course`, `Subject`, `Classroom`, `ClassroomCamera`.
- **Required Action (Phase 5, 10 & 11):**
  - Expand `Student` model with full academic attributes.
  - Create relational models:
    - `Department` (`id`, `name`, `code`, `head_of_department`, `contact_email`)
    - `Course` (`id`, `department_id`, `name`, `code`, `degree_level`, `total_semesters`)
    - `Subject` (`id`, `course_id`, `name`, `code`, `semester`, `credits`)
    - `Faculty` (`id`, `user_id`, `name`, `faculty_id`, `department_id`, `designation`, `email`, `phone`)
    - `FacultySubjectAssignment` (`id`, `faculty_id`, `subject_id`, `academic_year`, `semester`)
    - `Invigilator` (`id`, `user_id`, `name`, `invigilator_id`, `department_id`, `designation`, `email`)
    - `Classroom` (`id`, `room_number`, `building`, `floor`, `capacity`, `room_type`, `department_id`)
    - `ClassroomCamera` (`id`, `classroom_id`, `camera_name`, `rtsp_url`, `camera_type`, `status`)

---

### 2.4 Smart Face Recognition Attendance
- **Current State:**
  - Upgraded to RetinaFace (SCRFD 500M) and ArcFace (w600k_mbf 512-d).
  - 147 active 512-d templates across 50 students with SHA-256 hashes.
  - 5-point affine alignment and quality gating functioning with high throughput ($28.5\text{ ms}$ on CPU).
  - Strict attendance state machine enforced: Person detection $\ne$ present; anonymous tracks $\ne$ present.
- **Audit Findings:**
  - The recognition engine is functioning at production standard.
  - Needs seamless linkage into faculty-specific classroom sessions (so attendance is tied to a specific subject, lecture, and academic date/time).

---

### 2.5 Live Classroom Intelligence & Spatial Tracking
- **Current State:**
  - YOLOv8/11-pose model (17 keypoints) extracts skeletons.
  - ByteTrack assigns spatial trajectories (`ANON_xxx`).
  - Classroom object detector flags cell phones and laptops.
  - Hand-raise finite state machine tracks raised hands and elapsed duration.
- **Audit Findings:**
  - Working reliably on HP Victus (Intel i5 CPU + GTX 1650 GPU).
  - Need to ensure multi-classroom session isolation so concurrent video feeds in `CS-101` and `CS-102` do not cross-pollinate track IDs or counters.

---

### 2.6 Examination Monitoring Subsystem
- **Current State:**
  - `ExamSession` and `ReviewAlert` models exist in database.
  - Endpoints in `backend/app/api/routes/exam_routes.py` allow creating sessions and retrieving alerts.
  - Frontend `ExamMonitoringPage.tsx` displays live feed, review queue, and alerts.
- **Audit Findings:**
  - The examination workflow is partially disconnected from administrator scheduling and invigilator logins.
  - Administrator currently cannot assign invigilators or candidate rosters from the UI.
  - Invigilator remarks and alert reviews need to persist with invigilator user ID attribution.

---

### 2.7 AI Lecture Notes Generation Subsystem
- **Current State:**
  - 11-stage pipeline in `backend/app/services/lecture_notes/`.
  - Supports MP4, MOV, AVI, MKV, WEBM uploads up to 500 MB.
  - Faster-Whisper audio transcription, EasyOCR whiteboard text extraction, topic modeling, PDF and DOCX export.
- **Audit Findings:**
  - Fully functional. Needs dedicated access in Faculty portal ("My Lecture Notes") with subject assignment and publication status (Draft vs. Published to Students).

---

### 2.8 Reports & Analytics Subsystem
- **Current State:**
  - Endpoints in `reports.py` generate PDF and Excel files via ReportLab and openpyxl.
- **Audit Findings:**
  - Reports need role-specific filtering:
    - Administrator: Campus-wide, department-level, classroom utilization, audit logs.
    - Faculty: Subject-specific attendance rosters, lecture summaries.
    - Invigilator: Exam incident logs, candidate attendance, reviewed alerts.

---

## 3. Disconnected, Broken or Incomplete Feature Summary

| Feature / Module | Current Status | Issues & Gaps | Target Resolution |
| :--- | :--- | :--- | :--- |
| **Authentication System** | Disconnected | No database user records; static mock login; no JWT tokens. | Implement complete auth with bcrypt, JWT, and 3 distinct role portals. |
| **Faculty & Staff Entity** | Missing | No data models or management screens for faculty/invigilators. | Create models, migrations, endpoints, and admin management UI. |
| **Academic Hierarchy** | Missing | No departments, courses, subjects, or academic session mappings. | Implement university organizational models and management views. |
| **Classroom Facilities** | Missing | Rooms are hardcoded strings; no room capacity or camera configuration. | Create `Classroom` and `ClassroomCamera` management views. |
| **Role-Based Sidebars** | Missing | Single static sidebar for all users regardless of responsibilities. | Dynamic role-based navigation for Admin, Faculty, and Invigilator. |
| **In-App Notifications** | Missing | No notification center or badge for alerts. | Implement in-app notification center with real-time alert updates. |
| **Exam Roster Assignment** | Incomplete | Exam sessions exist but cannot assign candidate list or invigilator. | Connect Admin exam scheduler with candidate rosters and invigilators. |
| **Lecture Note Publishing** | Incomplete | Notes generate cleanly but lack subject tagging and student publishing. | Add subject assignment, draft/published state, and student access. |

---

## 4. Phase 1 Conclusion & Roadmap

The existing ClassVision AI codebase provides high-performance AI engines (ArcFace, RetinaFace, YOLO pose, Whisper, EasyOCR) and verified core algorithms. The transformation into a professional University Classroom Intelligence Platform requires:

1. **Phase 2:** Enterprise University ERP Design System (Clean White, Navy Blue, Emerald, responsive layouts, role-based navigation).
2. **Phase 3 & 4:** Secure Role-Based Authentication (Admin, Faculty, Invigilator) with JWT, bcrypt hashing, and login throttling.
3. **Phase 5 & 10:** Comprehensive Student, Faculty, Staff, and Multi-Classroom Management with academic hierarchy.
4. **Phase 6 & 7:** Seamless Smart Attendance & Live Classroom linkage to specific faculty lectures.
5. **Phase 8:** Complete Examination Supervision workflow with candidate verification and invigilator review queues.
6. **Phase 9:** Faculty Lecture Video Upload and Published Student Study Notes.
7. **Phase 11:** Full PostgreSQL dual-layer schema with SQLAlchemy relationships and Alembic/scripted migrations.
8. **Phase 12 & 13:** Role-Specific Reports and In-App Notifications.
9. **Phase 14 & 15:** Comprehensive Automated Tests and Live Chromium Playwright validation across all 3 roles.
10. **Phase 16:** Final Verification and Institutional HOD Proposals.

