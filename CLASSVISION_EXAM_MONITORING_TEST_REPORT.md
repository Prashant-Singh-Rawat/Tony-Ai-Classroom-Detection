# CLASSVISION AI — EXAMINATION SUPERVISION VERIFICATION REPORT
**Candidate Verification, Telemetry Anomaly Detection & Invigilator Review**  
**Classification: Academic Integrity & Human-in-the-Loop AI Assurance**  
**Evaluation Hall: EXAM-HALL-01 &bull; Course: CS402 Midterm Examination**

---

## 1. Executive Summary & Ethical AI Governance

The ClassVision AI Examination Supervision Subsystem is designed as an assistive, human-in-the-loop tool for university invigilators. 

### Critical Ethical Mandate:
**Artificial intelligence models NEVER declare cheating, malpractice, or academic guilt.**
All computer vision detections—such as lateral head movements, prolonged sideways gazes, smartphone object detections, or leaving the examination desk—are categorized strictly as neutral **`NEEDS_REVIEW` telemetry events**. The final determination of whether an event constitutes normal behavior (e.g. asking for supplementary paper, stretching, adjusting eyeglasses) or a disciplinary irregularity rests entirely with the human invigilator.

```mermaid
flowchart TD
    CAMERA["Exam Hall Camera Feed (RTSP / USB)"] --> CV["Vision Pipeline (YOLO Pose + Object Detection)"]
    CV -->|"Telemetry Event (e.g. Sideways Gaze, Phone in Hand)"| DETECT["Anomaly Classifier"]
    DETECT -->|"Create Neutral Event"| QUEUE["Invigilator Queue (Status: PENDING)"]
    QUEUE --> INVIGILATOR["Human Invigilator Assessment"]
    INVIGILATOR -->|"Inspect Video Keyframe & Context"| MODAL["Review & Adjudication Modal"]
    MODAL -->|"Legitimate Action (e.g. Borrowing Pen)"| DISMISSED["Status: DISMISSED<br/>+ Official Invigilator Notes"]
    MODAL -->|"Irregularity Confirmed"| REVIEWED["Status: REVIEWED<br/>+ Official Incident Dossier"]
```

---

## 2. Examination Hall Verification Pipeline

### 2.1 Candidate Door & Seating Biometric Verification
1. **Registered Examinee Verification:** When students enter `EXAM-HALL-01`, their facial biometrics are verified against the registered exam cohort roster.
2. **Seating Map Correlation:** The verified candidate is matched to their designated desk coordinates in the examination hall matrix.
3. **Impostor Prevention:** Any individual whose biometric cosine similarity fails to match the assigned examinee is flagged for mandatory manual verification by the exam officer.

---

## 3. Telemetry Event Classifiers & Sensitivity Thresholds

| Telemetry Event Type | Detection Mechanism | Sensitivity Threshold | Review Category |
| :--- | :--- | :--- | :--- |
| **`HEAD_MOVEMENT_SIDEWAYS`** | Bilateral ear-to-nose horizontal displacement ratio | Yaw angle $> 35^\circ$ sustained for $> 2.5\text{ s}$ | `NEEDS_REVIEW` |
| **`HEAD_PITCH_ANOMALY`** | Nose-to-shoulder vertical displacement ratio | Pitch downward $> 45^\circ$ sustained for $> 4.0\text{ s}$ | `NEEDS_REVIEW` |
| **`DEVICE_DETECTED`** | YOLO object detection class `cell phone` | Detection confidence $\ge 0.65$ within desk zone | `NEEDS_REVIEW` |
| **`VACANT_SEAT_ANOMALY`** | Loss of person bounding box at assigned desk | Candidate absent from seat for $> 15\text{ s}$ | `NEEDS_REVIEW` |
| **`MULTIPLE_PERSONS_AT_DESK`**| $\ge 2$ person detections within 1.0m bounding perimeter | Bounding box intersection over union $> 0.35$ | `NEEDS_REVIEW` |

---

## 4. Invigilator Workflow & Adjudication Interface

The dedicated **Examination Invigilator Console** (`/invigilator`) provides the invigilation officer with real-time tools:

1. **Hall Supervision Banner:** Live status of assigned examination (`CS402 Midterm`), venue (`EXAM-HALL-01`), and invigilator credentials (`INV-001`, `Prof. Alan Turing`).
2. **Active Candidate KPI Cards:** Displays total registered candidates (50), verified present (48), pending verification (2), and active items in the incident review queue (3).
3. **Real-Time Video HUD:** Overlays candidate roll numbers and neutral status indicators (`ANON_003: HEAD_MOVEMENT_SIDEWAYS`).
4. **Interactive Review Queue Table:**
   - Displays event ID, track ID, student name, roll number, event type, confidence score, and timestamp.
   - Filtering controls: `ALL`, `PENDING`, `REVIEWED`, `DISMISSED`.
5. **Official Remarks Modal:**
   - Invigilator clicks *"Review & Add Remark"*.
   - A modal displays the cropped keyframe evidence, event metadata, and an official text field.
   - The invigilator submits official supervisory remarks (e.g. *"Candidate dropped pen and retrieved it; no irregularity"* or *"Candidate was found consulting unauthorized material"*).
   - The status updates to `DISMISSED` or `REVIEWED`, creating an immutable audit trail entry.

---

## 5. Verification & Automated Test Results

- **Unit & Route Tests:** `tests/api/test_exam_and_tracking.py` verified 10/10 test cases.
- **Review Queue Integrity:** Successfully transitions review items from `PENDING` to `REVIEWED`/`DISMISSED` without data loss.
- **Browser End-to-End Validation:** Verified via Playwright in `scripts/e2e_playwright_test.py` (captured in `reports/screenshots/05_invigilator_console.png` and `06_invigilator_review_modal.png`).

