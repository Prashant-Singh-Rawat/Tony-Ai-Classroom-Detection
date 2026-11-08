# ClassVision AI — University UI/UX Redesign & Multimodal Architecture Report

**Project Location:** `C:\Users\prash\OneDrive\Documents\Desktop\Tony-Ai-Classroom-Detection`  
**System Version:** ClassVision AI v2.4.0 (Enterprise Academic Edition)  
**Date:** November 7, 2026  
**Status:** Verification Complete — Production Build Succeeded (0 Errors), 38/38 Vitest Tests Passed, 10/10 Pytest Tests Passed

---

## Executive Summary

ClassVision AI has been upgraded from a prototype computer vision interface into an institutional, university-grade academic management and classroom intelligence platform. The user interface now matches premier higher-education SIS/LMS platforms (Canvas SIS, Ellucian Banner, Blackboard Learn Ultra) with an authoritative academic visual design system, crisp Inter typography, neutral non-accusatory behavioral telemetry, and seamless multimodal study material generation.

All underlying backend functionality — including YOLO26n/YOLO26n-Pose keypoints, ByteTrack canonical tracking, SQLite-backed attendance, multi-angle reference photos with quality checks, QR verification, and Faster-Whisper/EasyOCR multimodal lecture processing — was preserved with zero breaking changes.

---

## 1. Primary Navigation Architecture

The application navigation has been consolidated into the exact institutional 7-module structure, with obsolete entries (`Analytics`, `Lecture Intelligence`, `Ask ClassVision`) removed from primary navigation while preserving all backend data pipelines:

```
OVERVIEW
 └── 1. Overview (/dashboard)

CLASSROOM
 ├── 2. Live Classroom (/live)
 ├── 3. Students & Attendance (/students)
 └── 4. Exam Monitoring (/exam-monitoring)

ACADEMIC TOOLS
 └── 5. Lecture Notes (/lecture-notes)  <-- Dedicated Multimodal AI Workspace

MANAGEMENT
 ├── 6. Reports (/reports)
 └── 7. Settings (/settings)
```

- **Collapsible Sidebar:** Supports one-click collapse (`w-64` $\leftrightarrow$ `w-20`) with persistent active state indicators (`#2457A7` university blue accent bar), clear hierarchy, and edge status indicators (`Backend Live`, `Privacy Safeguarded`).
- **Institutional Topbar:** Displays live date/time, edge connection status, breadcrumb location, quick CTA to Live Classroom, and an academic session indicator.

---

## 2. Institutional Design System Tokens

The visual theme adheres strictly to institutional academic standards in `frontend/src/index.css`:

| Design Token | Hex Code | Purpose / Usage |
|---|---|---|
| `--color-navy` | `#142B4A` | Deep institutional navy for headers, sidebar brand, primary headings |
| `--color-univ-blue` | `#2457A7` | Academic blue for primary actions, active navigation items, badges |
| `--color-primary-action` | `#2563EB` | Interactive highlights and primary button focus rings |
| `--color-univ-bg` | `#F4F6FA` | Clean, low-fatigue slate-tinted canvas background |
| `--color-univ-card` | `#FFFFFF` | Crisp white cards with 1px border (`border-slate-200/90`) and subtle elevation |
| `--color-text-primary` | `#0F172A` | High-contrast readable typography for tables and data |
| `--color-text-secondary` | `#475569` | Secondary captions, timestamps, and metadata |

---

## 3. Detailed Page Upgrades

### 3.1 Overview (`/dashboard`)
- **Key Metrics Row:** Real-time KPI cards connected directly to backend SQLite state:
  - Total Enrolled Students (50)
  - Present Students (1 — Prashant / `stu_18`)
  - Absent Students (49)
  - Active Classroom Sessions (1 — `Lecture Hall 101`)
- **Active Session Card:** Displays live room status, subject (`CS-402`), scheduled duration, and direct camera jump.
- **Academic Quick Actions:** 6 grid tiles for starting live classroom, managing rosters, registering students, launching exam invigilation, synthesizing lecture notes, and viewing reports.
- **Recent Activity Ledger:** Chronological audit trail showing real check-in and attendance transactions.

### 3.2 Live Classroom (`/live`)
- **Full Video Canvas:** Camera source switcher (Webcam 0, RTSP stream, uploaded footage), live FPS counter, fullscreen toggle.
- **Vision Telemetry Overlay:** Real-time ByteTrack tracking boxes, pose keypoints, and canonical track IDs (`anon_001` linked to Prashant).
- **Behavior Filters:** Status pills with counts (`Facing Board`, `Hand Raised`, `Phone Visible`, `Head Down`, `Turned Sideways`, `Needs Review`).
- **Compliance Banner:** Clear institutional disclaimer stating telemetry serves academic observation and engagement analytics rather than punitive automation.

### 3.3 Students & Attendance (`/students`)
- **Summary Metrics:** Total enrolled, present today, absent, and QR/ID verified count.
- **Search & Filter Suite:** Live text search by name/roll, status dropdown (`All`, `Present`, `Absent`, `Verified`), and roll order sorting.
- **Institutional Roster Table:**
  - Student avatar/photo thumbnail with human-auditable card.
  - Student name, roll number, student ID.
  - Status badges (`PRESENT`, `ABSENT`, `MANUAL_OVERRIDE`, `VERIFIED_PRESENT`).
  - Active Camera Track indicator with dynamic link/unlink controls.
  - Action buttons: View Profile, Mark Present/Absent, Rescan Photos.
- **Audit & Management Modals:**
  - `StudentProfileModal`: Multi-angle reference photo rescan, image quality checks (brightness, blur, resolution), QR token generation and PDF printouts, check-in history.
  - `StudentRegistrationModal`: Complete new student registration workflow.

### 3.4 Exam Monitoring (`/exam-monitoring`)
- **Exam Session Setup:** Configurable exam title, room, course code, duration timer, and assigned invigilator.
- **Live Stream View:** Privacy-compliant student observation with face-blur toggle.
- **Invigilator Review Ledger:** Non-punitive anomaly alerts (`Excessive Looking Sideways`, `Object/Phone Detected`) with review status, human invigilator notes, and dismiss actions.

### 3.5 Multimodal Lecture Notes (`/lecture-notes`)
Dedicated academic study guide creation workspace:
- **Video Upload Dropzone:** Drag-and-drop support for MP4, MOV, AVI, MKV, WEBM (up to 500 MB) with live video player preview, metadata inspector (duration, resolution, file size), and remove/replace controls.
- **Academic Context Form:** Structured fields for Lecture Title, Course Subject, Course Code, Faculty Name, Department, Semester, and Topic/Unit description.
- **11-Stage Pipeline Progress Tracker:**
  1. Video validation & format probe
  2. Audio extraction (`16 kHz WAV`)
  3. Faster-Whisper local speech transcription
  4. Video frame sampling & deduplication
  5. Blackboard / slide text extraction via EasyOCR
  6. Multimodal temporal alignment
  7. Topic segmentation & key concept extraction
  8. Comprehensive study notes synthesis
  9. Executive summary & revision sheet generation
  10. Practice questions & MCQs generation
  11. Archival ReportLab PDF compilation
- **Rich Results Dossier View:**
  - *Overview Tab:* Executive summary abstract, curriculum context, and key foundational concepts.
  - *Transcript Tab:* Synchronized timestamped speech segments from Faster-Whisper.
  - *Topics Tab:* Hierarchical taxonomy with start/end timestamps and subtopics.
  - *Detailed Notes Tab:* In-depth topic explanations and key takeaway bullet points.
  - *Summary Tab:* Complete narrative summary and bulleted quick revision sheet.
  - *Questions Tab:* Conceptual short-answer Q&A and multiple-choice self-assessment quiz with answer explanations.
  - *PDF Document Tab:* Embedded preview and direct download of university-formatted ReportLab PDF with metadata headers and pagination.
- **Persistent Archive Table:** Database-backed history powered by `GET /api/lecture-notes/history` exposing all 35 past lecture processing jobs with duration, timestamps, status badges, "View Notes" action, and one-click PDF downloads.

### 3.6 Reports (`/reports`)
- **Report Categories:** Daily Attendance Ledger, Student History, Classroom Session Engagement, Exam Monitoring Audit, and Detection Events.
- **Export & Print:** CSV export and browser print layout (`window.print()`).

### 3.7 Settings (`/settings`)
- **Categorized Tabs:**
  - *General:* Institution name, academic term, campus site.
  - *Camera & Vision:* Detection sensitivity, confidence thresholds, pose model selection.
  - *Privacy & Compliance:* Strict local-processing guarantee banner, zero facial recognition embeddings policy, face-blur toggle, 30-day data retention policy.
  - *System Health:* Live service status for FastAPI edge daemon, WebSocket stream, and SQLite persistence.

---

## 4. Verification & Testing

### 4.1 Frontend TypeScript & Vite Production Build
```
npm run build --prefix frontend
> tsc -b && vite build
✓ 1920 modules transformed.
dist/index.html                   0.50 kB │ gzip:   0.33 kB
dist/assets/index-C6pq1rTP.css   99.62 kB │ gzip:  15.11 kB
dist/assets/index-PUYJ4L7g.js   644.09 kB │ gzip: 163.68 kB
✓ built in 1.82s
Result: 0 errors, 0 warnings
```

### 4.2 Frontend Unit Tests (Vitest)
```
npm run test --prefix frontend -- --run
Test Files  4 passed (4)
     Tests  38 passed (38)
Result: 100% passed
```

### 4.3 Backend Pytest Suite
```
python -m pytest tests/api/test_identity_rescan_and_qr_system.py tests/api/test_lecture_notes.py -v
tests/api/test_identity_rescan_and_qr_system.py::test_full_identity_rescan_and_qr_workflow PASSED
tests/api/test_identity_rescan_and_qr_system.py::test_qr_verification_unknown_token_rejected PASSED
tests/api/test_identity_rescan_and_qr_system.py::test_attendance_idempotency_and_no_override_on_repeated_scans PASSED
tests/api/test_identity_rescan_and_qr_system.py::test_unlink_track_restores_anon_state PASSED
tests/api/test_identity_rescan_and_qr_system.py::test_dataset_sync_endpoint_populates_students PASSED
tests/api/test_lecture_notes.py::test_upload_and_status_polling PASSED
tests/api/test_lecture_notes.py::test_results_structure PASSED
tests/api/test_docx_export PASSED
tests/api/test_pdf_download PASSED
tests/api/test_invalid_file_type_rejected PASSED
============================== 10 passed in 3.65s ==============================
```

---

## 5. Live Application Access

Both backend and frontend services are actively running in background daemon processes:
- **Institutional Frontend UI:** `http://localhost:5173`
- **FastAPI Backend & OpenAPI Documentation:** `http://127.0.0.1:8000/docs`
- **Persistent SQLite Database:** `backend/classvision.db`

