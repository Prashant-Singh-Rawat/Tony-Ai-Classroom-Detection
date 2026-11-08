# CLASSVISION AI — ROLE & PERMISSION MATRIX (RBAC)
**University Institutional ERP Access Governance**  
**Classification: Cybersecurity & Governance Specification**  
**Version: 2.0 (Institutional Production Standard)**

---

## 1. Role Definitions & Institutional Profiles

ClassVision AI enforces a strict Role-Based Access Control (RBAC) model. Privileges are segregated across three non-overlapping institutional archetypes:

```mermaid
graph TD
    subgraph Roles["Institutional User Archetypes"]
        A["ADMINISTRATOR<br/>(e.g., Dean, IT Director, Registrar)"]
        F["FACULTY<br/>(e.g., Professors, Lecturers, TAs)"]
        I["INVIGILATOR<br/>(e.g., Exam Officers, Hall Supervisors)"]
    end

    subgraph Scope["Accessible Domains"]
        AS["System Configuration, Staff Directory, Academic Hierarchy"]
        FS["Assigned Courses, Lecture Monitoring, Attendance, Notes"]
        IS["Exam Halls, Candidate Verification, Alert Review Queue"]
    end

    A --> AS
    F --> FS
    I --> IS
```

### 1.1 Role Archetypes

1. **ADMINISTRATOR (`ADMINISTRATOR`)**
   - **Primary Function:** Overall governance of university physical and digital assets.
   - **Default Seed User:** `ADMIN-001` (`Dr. Arthur Pendelton`, `admin@classvision.edu`).
   - **Assigned Permissions:** Full administrative control over departments, courses, subjects, classrooms, hardware cameras, faculty onboarding, invigilator credentials, and institutional broadcast notifications.

2. **FACULTY (`FACULTY`)**
   - **Primary Function:** Academic instruction, classroom attendance recording, and multimodal lecture note generation.
   - **Default Seed Users:** `FAC-001` (`Dr. Robert Vance`), `FAC-002` (`Dr. Sarah Connor`).
   - **Assigned Permissions:** View assigned teaching subjects, initiate lecture camera sessions, review automated face-verified attendance rosters, and trigger transcription and whiteboard OCR pipelines.

3. **EXAMINATION INVIGILATOR (`INVIGILATOR`)**
   - **Primary Function:** Neutral examination supervision, candidate biometric verification, and non-accusatory incident logging.
   - **Default Seed Users:** `INV-001` (`Prof. Alan Turing`), `INV-002` (`Dr. Ada Lovelace`).
   - **Assigned Permissions:** View assigned examination halls, verify candidates against exam rosters, supervise real-time vision telemetry, and review flagged `NEEDS_REVIEW` incidents with official written remarks.

---

## 2. Granular Permissions Registry

| Permission Code | Description | Role Assignment |
| :--- | :--- | :--- |
| `MANAGE_STUDENTS` | Create, update, rescan, and manage student biometric profiles | Admin |
| `MANAGE_FACULTY` | Onboard faculty, provision accounts, assign academic departments | Admin |
| `MANAGE_INVIGILATORS` | Onboard examination invigilators and issue credential pairs | Admin |
| `MANAGE_DEPARTMENTS` | Create and restructure academic faculties and departments | Admin |
| `MANAGE_COURSES` | Define degree programs, syllabi, and semester curriculums | Admin |
| `MANAGE_CLASSROOMS` | Register lecture halls, laboratories, and mount RTSP camera feeds | Admin |
| `VIEW_ALL_CAMERAS` | Campus-wide overview of all networked classroom video feeds | Admin |
| `VIEW_ALL_REPORTS` | Export institutional analytics, attendance dossiers, and audit trails | Admin |
| `MANAGE_SETTINGS` | Configure edge inference parameters, thresholds, and server ports | Admin |
| `MANAGE_USERS` | Reset passwords, lock accounts, manage role assignments | Admin |
| `VIEW_MY_SUBJECTS` | Access assigned teaching curriculum modules | Faculty, Admin |
| `VIEW_MY_CLASSROOMS` | Access classrooms designated for faculty lectures | Faculty, Admin |
| `START_LECTURE_SESSION` | Initiate live classroom session with pose and attendance tracking | Faculty, Admin |
| `SMART_ATTENDANCE` | Real-time biometric attendance roster review | Faculty, Admin |
| `UPLOAD_LECTURE_VIDEO` | Upload recorded MP4/AVI classroom video for batch AI processing | Faculty, Admin |
| `GENERATE_LECTURE_NOTES`| Run Faster-Whisper audio transcription and EasyOCR whiteboard analysis| Faculty, Admin |
| `VIEW_LECTURE_REPORTS` | Export PDF and DOCX summaries of lecture attendance and notes | Faculty, Admin |
| `VIEW_ASSIGNED_EXAMS` | Access designated examination sessions and candidate seating | Invigilator, Admin |
| `START_EXAM_SESSION` | Activate real-time examination supervision mode | Invigilator, Admin |
| `VERIFY_CANDIDATES` | Perform biometric face verification of examinees entering the hall | Invigilator, Admin |
| `LIVE_EXAM_MONITORING` | Real-time observation of posture, head orientation, and mobile detection | Invigilator, Admin |
| `REVIEW_DETECTION_EVENTS`| Inspect AI-flagged telemetry in the neutral `NEEDS_REVIEW` incident queue| Invigilator, Admin |
| `ADD_INVIGILATOR_REMARKS`| Attach official supervisory notes and adjudicate review incidents | Invigilator, Admin |
| `EXPORT_EXAM_REPORTS` | Export tamper-evident examination dossiers and seating records | Invigilator, Admin |

---

## 3. API Route Authorization Matrix

| Endpoint Route | Method | Required Dependency | Allowed Roles |
| :--- | :---: | :--- | :--- |
| `/api/auth/login` | `POST` | Public | Unauthenticated / All |
| `/api/auth/refresh` | `POST` | Public (Requires valid Refresh Token) | All Roles |
| `/api/auth/me` | `GET` | `get_current_user` | All Authenticated |
| `/api/auth/change-password` | `POST` | `get_current_user` | All Authenticated |
| `/api/auth/logout` | `POST` | `get_current_user` | All Authenticated |
| `/api/university/departments` | `GET` | Public / Read-Only | All |
| `/api/university/departments` | `POST` | `require_admin` | **Admin Only** |
| `/api/university/courses` | `GET` | Public / Read-Only | All |
| `/api/university/courses` | `POST` | `require_admin` | **Admin Only** |
| `/api/university/subjects` | `GET` | Public / Read-Only | All |
| `/api/university/subjects` | `POST` | `require_admin` | **Admin Only** |
| `/api/university/faculty` | `GET` | Public / Read-Only | All |
| `/api/university/faculty` | `POST` | `require_admin` | **Admin Only** |
| `/api/university/faculty/assign-subject`| `POST` | `require_admin` | **Admin Only** |
| `/api/university/faculty/{id}/subjects` | `GET` | `get_current_user` | Faculty, Admin |
| `/api/university/invigilators` | `GET` | Public / Read-Only | All |
| `/api/university/invigilators` | `POST` | `require_admin` | **Admin Only** |
| `/api/university/classrooms` | `GET` | Public / Read-Only | All |
| `/api/university/classrooms` | `POST` | `require_admin` | **Admin Only** |
| `/api/university/classrooms/{id}/cameras` | `POST` | `require_admin` | **Admin Only** |
| `/api/university/notifications` | `GET` | `get_current_user` | All Authenticated |
| `/api/university/notifications/{id}/read`| `POST` | `get_current_user` | All Authenticated |
| `/api/university/notifications/send` | `POST` | `require_admin` | **Admin Only** |
| `/api/students/*` | `GET`, `POST` | `require_faculty` | Faculty, Admin |
| `/api/attendance/*` | `GET`, `POST` | `require_faculty` | Faculty, Admin |
| `/api/exam/alerts/review` | `POST` | `require_invigilator` | Invigilator, Admin |
| `/api/lecture-notes/*` | `GET`, `POST` | `require_faculty` | Faculty, Admin |

---

## 4. Frontend Route Protection Matrix

| Path | Component | Guard | Permitted Roles | Unauthorized Fallback |
| :--- | :--- | :--- | :--- | :--- |
| `/login`, `/` | `<LandingPage />` | None | Public | N/A |
| `/dashboard` | `<DashboardPage />` | `<ProtectedRoute>` | `ADMINISTRATOR` | Redirects to role home |
| `/admin/*` | `<InstitutionalManagementPage />` | `<ProtectedRoute>` | `ADMINISTRATOR` | Redirects to role home |
| `/faculty/*` | `<FacultyPortalPage />` | `<ProtectedRoute>` | `FACULTY`, `ADMINISTRATOR` | Redirects to `/dashboard` |
| `/invigilator/*`| `<InvigilatorPortalPage />` | `<ProtectedRoute>` | `INVIGILATOR`, `ADMINISTRATOR` | Redirects to `/dashboard` |
| `/live`, `/monitoring`| `<MonitoringPage />` | `<ProtectedRoute>` | `FACULTY`, `ADMINISTRATOR` | Redirects to `/invigilator` |
| `/students`, `/attendance`| `<StudentsPage />` | `<ProtectedRoute>` | `FACULTY`, `ADMINISTRATOR` | Redirects to `/invigilator` |
| `/exam-monitoring`| `<ExamMonitoringPage />` | `<ProtectedRoute>` | `INVIGILATOR`, `ADMINISTRATOR`| Redirects to `/faculty` |
| `/reports` | `<ReportsPage />` | `<ProtectedRoute>` | `ADMINISTRATOR`, `FACULTY`, `INVIGILATOR` | Redirects to `/login` |
| `/lecture-notes`| `<LectureNotesPage />` | `<ProtectedRoute>` | `FACULTY`, `ADMINISTRATOR` | Redirects to `/invigilator` |
| `/settings` | `<SettingsPage />` | `<ProtectedRoute>` | `ADMINISTRATOR` | Redirects to role home |

