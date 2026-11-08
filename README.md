# ClassVision AI — Intelligent University Classroom & Examination Management Platform

[![Python Version](https://img.shields.io/badge/Python-3.12%20%7C%203.14-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19.0+-61DAFB.svg?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.5+-3178C6.svg?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![NVIDIA CUDA](https://img.shields.io/badge/NVIDIA-GTX%201650%20%7C%20CUDA%2012.4-76B900.svg?logo=nvidia&logoColor=white)](https://developer.nvidia.com/cuda-toolkit)
[![ArcFace](https://img.shields.io/badge/Face%20Biometrics-ArcFace%20512--d-EE4C2C.svg?logo=pytorch&logoColor=white)](https://github.com/deepinsight/insightface)
[![YOLO](https://img.shields.io/badge/YOLO-YOLO26%20%7C%20YOLOv8%20%7C%20YOLO11-00FFFF.svg?logo=ultralytics&logoColor=black)](https://github.com/ultralytics/ultralytics)
[![License](https://img.shields.io/badge/License-Proprietary%20University%20Academic-blue.svg)](#26-security-and-privacy-considerations)

> **ClassVision AI** is an enterprise-grade university classroom intelligence, autonomous biometric attendance, examination invigilation, and multi-modal lecture notes generation platform. Powered by hardware-accelerated computer vision (NVIDIA GTX 1650), universal 512-dimensional ArcFace deep feature representations, and real-time WebSocket pipelines, ClassVision AI bridges physical classroom dynamics with digital academic operations.

---

## Table of Contents
1. [Project Overview](#1-project-overview)
2. [Problem Statement](#2-problem-statement)
3. [Project Objectives](#3-project-objectives)
4. [Key Features](#4-key-features)
5. [System Architecture](#5-system-architecture)
6. [Technology Stack](#6-technology-stack)
7. [AI and ML Models](#7-ai-and-ml-models)
8. [Face Recognition Workflow](#8-face-recognition-workflow)
9. [Automatic Student Enrollment](#9-automatic-student-enrollment)
10. [Smart Attendance Workflow](#10-smart-attendance-workflow)
11. [Live Classroom Monitoring](#11-live-classroom-monitoring)
12. [Hand-Raise Detection](#12-hand-raise-detection)
13. [Phone Detection](#13-phone-detection)
14. [Head-Pose Monitoring](#14-head-pose-monitoring)
15. [Examination Monitoring](#15-examination-monitoring)
16. [AI Lecture Video-to-Notes Generation](#16-ai-lecture-video-to-notes-generation)
17. [Reports and Analytics](#17-reports-and-analytics)
18. [Administrator, Faculty, and Invigilator Roles](#18-administrator-faculty-and-invigilator-roles)
19. [Database Architecture](#19-database-architecture)
20. [Installation Instructions](#20-installation-instructions)
21. [Frontend Startup](#21-frontend-startup)
22. [Backend Startup](#22-backend-startup)
23. [Environment Configuration](#23-environment-configuration)
24. [Model Setup](#24-model-setup)
25. [Testing Instructions](#25-testing-instructions)
26. [Security and Privacy Considerations](#26-security-and-privacy-considerations)
27. [Current Limitations](#27-current-limitations)
28. [Future Improvements](#28-future-improvements)

---

## 1. Project Overview
ClassVision AI provides automated perception and operational intelligence for higher education lecture halls. It eliminates manual, paper-based roll calls and subjective exam proctoring while delivering rich multimodal study guides synthesized directly from recorded whiteboard lectures.

## 2. Problem Statement
1. **Manual Attendance Inefficiencies**: Roll calling in classes with 50–100 students wastes 10–15 minutes of instructional time and remains vulnerable to proxy signing.
2. **Subjective Exam Invigilation**: A single proctor cannot continuously track 40+ students simultaneously for unauthorized smartphone usage, peer-to-peer signaling, or abnormal head orientation.
3. **Whiteboard Lecture Information Loss**: Students frequently struggle to capture handwritten whiteboard derivations, formulas, and spoken lecture explanations simultaneously.

## 3. Project Objectives
- Enable real-time, non-intrusive student identification and attendance logging via calibrated facial biometrics.
- Support instant continuous student enrollment without needing to restart the application or retrain deep neural network weights.
- Detect behavioral classroom dynamics (hand raises, board orientation, smartphone distraction, head-down postures) at 30+ FPS.
- Deliver automated examination anomaly logging for university invigilators.
- Convert raw lecture video recordings into structured, university-grade study notes and downloadable PDFs.

## 4. Key Features
- **Autonomous Biometric Recognition**: 512-dimensional ArcFace matching on a unit hypersphere with multi-angle gallery representations (`frontal`, `left`, `right`).
- **Real-Time Visual Canvas Overlays**: Instant bounding boxes, activity color badges, and identity tags rendered over camera streams with sub-30 ms latency.
- **Observable Pose & Object Tracking**: Detects hand-raising, head-down postures, sideways peer interaction, and cell phones using 17-keypoint COCO geometry.
- **Smart Attendance System**: Automatically confirms presence after 3 consistent frames and links anonymous camera tracks to authorized university student records.
- **Examination Invigilator Portal**: Dedicated proctoring dashboard highlighting suspicious head turning, continuous downward looking, and phone usage.
- **Multimodal Lecture Synthesizer**: PaddleOCR keyframe extraction paired with Qwen-2.5-VL / Qwen-2.5-72B for university exam preparation notes.
- **FERPA & Statutory Privacy Governance**: Stores only encrypted mathematical vectors (never raw photos for recognition); supports instant consent revocation.

## 5. System Architecture
The application is structured into decoupled frontend, backend, AI inference, and database layers:
- **Frontend**: Single-page application built with React 19, TypeScript, TailwindCSS, and WebSocket streaming.
- **Backend**: Asynchronous FastAPI service running on Uvicorn with SQLite/PostgreSQL persistence.
- **Inference**: NVIDIA GTX 1650 CUDA acceleration executing ONNX Runtime `CUDAExecutionProvider` and Ultralytics YOLO engines.

*For complete architectural specifications, see [docs/PROJECT_ARCHITECTURE.md](docs/PROJECT_ARCHITECTURE.md).*

## 6. Technology Stack
- **Language**: Python 3.12+ (Backend & AI), TypeScript 5.5+ (Frontend)
- **Web Framework**: FastAPI, Starlette, WebSockets, Uvicorn (ASGI)
- **Frontend Stack**: React 19, Vite, TailwindCSS, Lucide React, Context API
- **Computer Vision**: OpenCV (v5.0.0), Ultralytics YOLO (v8, v11, v26), ONNX Runtime with CUDA / TensorRT
- **Biometrics & NLP**: InsightFace RetinaFace SCRFD, MobileFaceNet ArcFace 512-d, PaddleOCR, Qwen-2.5-VL / Qwen-2.5-72B
- **Database & Storage**: SQLAlchemy 2.0, SQLite 3, ReportLab (PDF Engine)

## 7. AI and ML Models
| Capability | Model Architecture | Weights / Artifact | Precision | Execution Provider |
| :--- | :--- | :--- | :---: | :--- |
| **Person & Object Detection** | YOLO26n / YOLOv8n / YOLO11n | `yolov8n.pt`, `yolo11n.pt` | FP16 / FP32 | PyTorch CUDA / TensorRT |
| **Human Pose Estimation** | YOLO26n-Pose / YOLOv8n-Pose | `yolov8n-pose.pt` | FP16 / FP32 | PyTorch CUDA (17 Keypoints) |
| **Face Detection & Alignment**| RetinaFace SCRFD / YuNet | `face_detection_yunet_2023mar.onnx` | FP32 | ONNX Runtime / OpenCV DNN |
| **Biometric Face Recognition**| ArcFace MobileFaceNet | `w600k_mbf.onnx` | FP32 | 512-d Vector on $\mathbb{S}^{511}$ |
| **Head Pose Estimation** | SQPNP 3D-2D / SixDRepNet | Landmark Perspective Solver | Mathematical | Real-time Yaw / Pitch / Roll |
| **Blackboard Text OCR** | PaddleOCR (DBNet + CRNN) | Pretrained Mobile OCR | FP32 | Text & Equation Extraction |
| **Lecture Note Synthesis** | Qwen-2.5-VL & Qwen-2.5-72B | Multi-Modal API Endpoint | Cloud / Local | Structured Academic Markdown |

## 8. Face Recognition Workflow
1. **Detection**: Primary face bounding box is extracted from tracked person regions.
2. **5-Point Alignment**: Eyes, nose, and mouth corners are mapped via similarity transform to standard $112 \times 112\text{ px}$ coordinates.
3. **Embedding Extraction**: ArcFace produces a 512-dimensional unit vector $\mathbf{q} \in \mathbb{S}^{511}$.
4. **Calibrated Comparison**: Vectorized dot products evaluate similarity against all active gallery templates:
   - **Operational Threshold**: $\tau = 0.42$ ($\text{FAR} < 0.1\%$, Impostor Rejection Rate = $99.903\%$).
   - **Ambiguity Margin**: $\Delta = 0.08$. Rejects matches if runner-up candidate is within $\Delta$.
5. **Temporal Confirmation**: Requires 3 consecutive matching frames before confirming identity.

## 9. Automatic Student Enrollment
1. Instructors open the **Student Registration Modal**.
2. Demographic fields are entered: Name, Roll Number, Registration / Student ID (`reg_no`), Department, Semester, Section, and Biometric Consent.
3. Guided camera stream captures Frontal, Left, and Right profile photographs.
4. The system validates image quality (Laplacian blur $\ge 25.0$, resolution $\ge 64\text{ px}$), extracts 512-d embeddings, stores them in SQLite (`face_template_records`), and creates a FERPA consent record.
5. Invalidation of the memory cache immediately enables live recognition without restarting servers.

## 10. Smart Attendance Workflow
- Live camera tracks students in the lecture hall.
- When an individual's identity is verified, their status transitions from `ANON_XXX` to `IDENTITY_VERIFIED`.
- System records presence, session timestamp, and verification method (`AUTOMATIC_FACE_RECOGNITION`) in `student_attendance`.
- Manual teacher linking remains available as an override for edge cases.

## 11. Live Classroom Monitoring
- **Multi-Person Tracking**: Simultaneously tracks up to 50+ students with persistent ByteTrack track IDs.
- **Visual Overlays**: Renders live bounding boxes, confidence scores, activity badges, and student names directly over video streams.
- **Latency Telemetry**: Real-time display of FPS, frame inference latency, and hardware acceleration status.

## 12. Hand-Raise Detection
- **Mechanism**: Analyzes relative vertical coordinates of wrist keypoints against eye and shoulder landmarks.
- **Rule**: $y_{\text{wrist}} < y_{\text{eye}}$ with confidence $> 0.45$.
- **Indicator**: Solid BLUE bounding box; increments classroom participation analytics.

## 13. Phone Detection
- **Mechanism**: Dual-stage verification checks for `cell phone` object detections overlapping person bounding boxes.
- **Rule**: Object class `cell phone` inside person crop with confidence $\ge 0.35$.
- **Indicator**: Solid RED bounding box and flashing alert banner.

## 14. Head-Pose Monitoring
- **Mechanism**: 3D-2D facial landmark projection via SQPNP / SixDRepNet.
- **States**:
  - `Facing Board`: $|\theta_{\text{yaw}}| \le 35^\circ$ and $\theta_{\text{pitch}} \ge -20^\circ$ (GREEN).
  - `Turned Sideways`: $|\theta_{\text{yaw}}| > 35^\circ$ (ORANGE).
  - `Head Down`: $\theta_{\text{pitch}} < -20^\circ$ and nose below mid-shoulder line (YELLOW).

## 15. Examination Monitoring
- Dedicated portal tailored for invigilators and exam administrators.
- Continuous posture and object monitoring flags:
  - Unauthorized cell phone visibility.
  - Frequent sideways glances (peer communication).
  - Sustained head-down behavior (unauthorized desk materials).
- Logs time-stamped incident anomalies linked to student seat numbers.

## 16. AI Lecture Video-to-Notes Generation
- Uploads MP4/AVI classroom recordings.
- Identifies whiteboard scene changes and captures crisp keyframes.
- Applies PaddleOCR to extract handwritten equations, code, and diagrams.
- Synthesizes comprehensive study notes, formula tables, and exam questions using Qwen-2.5-VL.
- Generates downloadable, publication-styled PDF study guides via ReportLab.

## 17. Reports and Analytics
- Generates exportable CSV/PDF attendance rosters.
- Summarizes individual student attendance rates, punctuality, and participation.
- Provides session-level classroom engagement and attention heatmaps.

## 18. Administrator, Faculty, and Invigilator Roles
- **Administrator**: System settings, model threshold adjustments, user provisioning, and full audit log inspection.
- **Faculty**: Classroom session initiation, attendance review, live monitoring, student enrollment, and lecture notes generation.
- **Invigilator**: Exam session monitoring, real-time proctoring alerts, and cheating anomaly reports.

## 19. Database Architecture
ClassVision AI uses SQLAlchemy models supporting SQLite (development) and PostgreSQL (production):
- `students`: Core student demographic information and photo URLs.
- `face_template_records`: 512-d ArcFace mathematical vectors (Base64-encoded + SHA-256 hash).
- `student_biometric_consents`: Institutional FERPA consent status (`GRANTED`, `REVOKED`).
- `student_attendance`: Session attendance records, check-in timestamps, and tracking status.
- `student_checkins`: Verification audit records (`AUTOMATIC_FACE_RECOGNITION`, `QR_CODE`).
- `student_audit_logs` & `face_audit_events`: Immutable institutional audit trails.
- `exam_sessions` & `exam_anomalies`: Examination integrity logs.

## 20. Installation Instructions

### Prerequisites
- Python 3.12+ (64-bit)
- Node.js 18+ and npm
- NVIDIA GPU (GTX 1650 or higher recommended) with NVIDIA Driver $\ge 528.33$

### Step-by-Step Setup
```bash
# Clone the repository
git clone https://github.com/Prashant-Singh-Rawat/Tony-Ai-Classroom-Detection.git
cd Tony-Ai-Classroom-Detection

# Create a clean virtual environment
python -m venv .venv_cuda

# Activate the virtual environment
# Windows PowerShell:
.venv_cuda\Scripts\Activate.ps1
# Linux / macOS:
source .venv_cuda/bin/activate

# Install PyTorch with CUDA 12.4 support
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124

# Install backend dependencies
pip install -r backend/requirements.txt

# Install frontend dependencies
cd frontend
npm install
cd ..
```

## 21. Frontend Startup
```bash
cd frontend
npm run dev
# Dashboard launches at: http://localhost:5174
```

## 22. Backend Startup
```bash
# From project root with virtual environment activated:
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
# API documentation available at: http://127.0.0.1:8000/docs
```

## 23. Environment Configuration
Copy `.env.example` to `.env` in the project root:
```bash
cp .env.example .env
```
Key configuration parameters:
```env
BACKEND_HOST=0.0.0.0
BACKEND_PORT=8000
DATABASE_URL=sqlite:///./classvision_ai.db
DEVICE=cuda
DETECTION_MODEL=yolo26n
POSE_MODEL=yolo26n-pose
FACE_COSINE_THRESHOLD=0.42
FACE_AMBIGUITY_MARGIN=0.08
OPENROUTER_API_KEY=your_key_here
```

## 24. Model Setup
Pretrained ONNX and PyTorch checkpoints reside in the `models/` directory:
- `models/face_recognition/w600k_mbf.onnx` (ArcFace 512-d MobileFaceNet)
- `models/face_recognition/face_detection_yunet_2023mar.onnx` (YuNet Face Detector)
- `models/yolov8n.pt` and `models/yolov8n-pose.pt` (Ultralytics YOLO)

If downloading weights manually:
```bash
python scripts/ensure_all_512d_enrolled.py
```

## 25. Testing Instructions
ClassVision AI includes an extensive automated verification test suite:

```bash
# 1. Run 15-scenario Face Recognition & Continuous Enrollment Acceptance Test
python scripts/verify_15_face_recognition_scenarios.py

# 2. Run 9-scenario Live Detection & Activity Regression Test
python scripts/verify_live_detection_regression.py

# 3. Run API endpoint tests
pytest tests/api/test_vision_endpoints.py
pytest tests/api/test_pose_endpoints.py
```

## 26. Security and Privacy Considerations
- **No Raw Face Matching**: Recognition operates exclusively on irreversibly mapped 512-d unit vectors.
- **FERPA Compliance**: Institutional biometric consent opt-in/opt-out tracking is enforced. Students who opt out are immediately excluded from active gallery matching and can use QR badge credentials.
- **SHA-256 Checksums**: Every biometric vector is hashed to detect tampering or unauthorized modification.
- **Confidential Credentials**: `.env` and production SQLite database files (`*.db`) are strictly excluded via `.gitignore`.

## 27. Current Limitations
- Single-camera setups may experience occlusion when students in front rows obstruct students directly behind them.
- Extreme head yaw angles ($> 65^\circ$) prevent accurate 5-point facial landmark alignment.
- Low-light classrooms (< 30 lux) require camera sensor exposure compensation for reliable face detection.

## 28. Future Improvements
- Multi-camera synchronized spatial fusion for large-scale auditorium tracking.
- Edge-compute deployment on NVIDIA Jetson Orin Nano modules.
- End-to-end integration with Canvas, Moodle, and Blackboard LMS platforms.

---

**Developed for University Classroom Intelligence & Academic Research.**
