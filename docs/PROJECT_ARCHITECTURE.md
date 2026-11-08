# ClassVision AI — Project Architecture & Technical Specifications

**Platform:** ClassVision AI — University Classroom Intelligence, Smart Attendance & Examination Management Platform  
**System Architecture Version:** 2.5 (Production Release)  
**Hardware Engine:** NVIDIA GeForce GTX 1650 (4GB VRAM) / CUDA 12.4 + TensorRT / ONNX Runtime  
**Backend Framework:** FastAPI (Python 3.12+ ASGI) | **Frontend Framework:** React 19 + TypeScript + Vite  

---

## 1. System Overview & Architectural Topology

ClassVision AI is an enterprise-grade academic computer vision and intelligence platform engineered for university lecture halls, smart attendance automation, real-time examination monitoring, and automated multi-modal lecture notes generation.

```mermaid
flowchart TD
    subgraph ClientLayer["🖥️ Frontend Application (React 19 + TypeScript + Vite)"]
        UI_Dash[Executive Dashboard]
        UI_Live[Live Camera Monitoring]
        UI_Exam[Examination Hall Monitoring]
        UI_Notes[Lecture Video-to-Notes]
        UI_Enroll[Student Profile & Biometric Registration]
        UI_WS[WebSocket Visual Overlay Engine]
    end

    subgraph GatewayLayer["⚡ API & Gateway Layer (FastAPI + ASGI)"]
        WS_Route["/api/ws/detections (Streaming Engine)"]
        REST_Auth["/api/auth (JWT Security)"]
        REST_Vision["/api/vision (Frame Pipeline)"]
        REST_Dataset["/api/dataset (Continuous Enrollment)"]
        REST_Face["/api/face-recognition (ArcFace 512-d)"]
        REST_Exam["/api/exam (Invigilator Anomaly Engine)"]
        REST_Notes["/api/lecture-notes (Multi-Modal Pipeline)"]
    end

    subgraph InferenceLayer["🧠 AI/ML Inference Pipeline (NVIDIA GTX 1650 GPU Acceleration)"]
        YOLO_Det["YOLO26n / YOLOv8n (Person & Object Detection)"]
        YOLO_Pose["YOLO26n-Pose / YOLO11n-Pose (17 COCO Keypoints)"]
        Face_Det["RetinaFace SCRFD / YuNet (Face Detection & 5-pt Alignment)"]
        Face_Rec["ArcFace 512-d MobileFaceNet (Cosine Distance on S^511)"]
        Pose_Est["SQPNP / SixDRepNet (Yaw, Pitch, Roll Head Pose)"]
        Act_Class["Geometry & Activity Classifier (Hand-Raise, Sideways, Phone)"]
        ByteTrack["ByteTrack & Canonical Track Association"]
    end

    subgraph MultiModalLayer["📚 Multi-Modal Lecture Intelligence"]
        KF_Extractor[Adaptive Keyframe Extractor]
        PaddleOCR[PaddleOCR Blackboard Text Extractor]
        LLM_Synthesis[Qwen-2.5-VL / Qwen-Text Synthesizer]
        PDF_Engine[ReportLab University Notes Exporter]
    end

    subgraph PersistenceLayer["💾 Data & Biometric Storage Layer (SQLite / PostgreSQL)"]
        DB_Students[(students)]
        DB_Attendance[(student_attendance & checkins)]
        DB_Biometrics[(face_template_records - 512d Encrypted)]
        DB_Consent[(student_biometric_consents - FERPA)]
        DB_Audit[(student_audit_logs & face_audit_events)]
        DB_Exam[(exam_sessions & anomalies)]
    end

    UI_WS <-->|Binary Base64 JPEG & JSON Metadata| WS_Route
    ClientLayer -->|REST HTTPS Requests| GatewayLayer

    WS_Route --> YOLO_Det
    WS_Route --> YOLO_Pose
    WS_Route --> Face_Det
    Face_Det --> Face_Rec
    YOLO_Pose --> Act_Class
    YOLO_Pose --> Pose_Est
    YOLO_Det --> ByteTrack

    REST_Notes --> KF_Extractor --> PaddleOCR --> LLM_Synthesis --> PDF_Engine

    GatewayLayer --> PersistenceLayer
    InferenceLayer --> PersistenceLayer
```

---

## 2. Deep Biometric Face Recognition Architecture

ClassVision AI implements a **multi-angle gallery enrollment** architecture operating over an invariant 512-dimensional hypersphere $\mathbb{S}^{511}$, eliminating the need to retrain or fine-tune neural network weights when new students register.

### 2.1 The Two-Stage Biometric Pipeline
1. **Face Detection & Canonical 5-Point Alignment**:
   - Primary: InsightFace RetinaFace SCRFD / OpenCV YuNet ONNX model.
   - Detects face bounding box $[x_1, y_1, x_2, y_2]$ and 5 canonical facial landmarks: left eye, right eye, nose tip, left mouth corner, right mouth corner.
   - Computes an affine transformation matrix $\mathbf{T}_{2 \times 3}$ to map landmarks to standardized coordinates ($112 \times 112\text{ px}$ aligned face crop).
2. **512-d ArcFace Deep Embedding Extraction**:
   - Model: MobileFaceNet backbone trained with Additive Angular Margin Loss (`w600k_mbf.onnx`).
   - Produces a raw vector $\mathbf{v} \in \mathbb{R}^{512}$.
   - Normalizes to unit length: $\mathbf{e} = \frac{\mathbf{v}}{\|\mathbf{v}\|_2}$, such that $\|\mathbf{e}\| = 1.0$.

### 2.2 Mathematical Decision Boundaries & Calibration
- **Operational Threshold**: $\tau = 0.42$ (Calibrated on 147 genuine matches vs. 7,203 unconstrained impostor pairs from raw classroom videos).
  - Impostor Rejection Rate: **$99.903\%$** ($\text{FAR} = 0.097\% < 0.1\%$).
  - Genuine Acceptance Rate: **$93.20\%$** ($\text{FRR} = 6.80\%$).
- **Ambiguity Margin**: $\Delta = 0.08$. If $\text{sim}_{\text{top}} \ge 0.42$, but:
  $$\text{sim}_{\text{top}} - \text{sim}_{\text{runner\_up}} < 0.08$$
  the match is rejected with status `AMBIGUOUS IDENTITY` to prevent twin or lookalike false accepts.
- **Temporal Multi-Frame Confirmation**: 3 consecutive frames within $1.0\text{ s}$ matching the same candidate identity are required before transitioning from `ANON_XXX` to `IDENTITY_VERIFIED`.

---

## 3. Real-Time Activity & Behavior Recognition

The behavior recognition engine operates on observable 17-keypoint COCO skeleton geometry without relying on black-box heuristics.

```mermaid
flowchart LR
    A[YOLO Pose Keypoints] --> B{Hand Raised?}
    B -- "Wrist Y < Eye Y & Conf > 0.45" --> C[Blue Box: Hand Raised Left/Right/Both]
    B -- "No" --> D{Phone in Hand?}
    D -- "YOLO Object 'cell phone' overlapping Person BBox" --> E[Red Box: Phone Visible]
    D -- "No" --> F{Head Pose SQPNP}
    F -- "Pitch < -20 deg & Nose Y > Shoulder Y" --> G[Yellow Box: Head Down]
    F -- "abs Yaw > 35 deg" --> H[Orange Box: Turned Sideways]
    F -- "Nominal" --> I[Green Box: Facing Board / Attentive]
```

| Activity State | Keypoint Geometric Rule | Visual UI Cue | Priority |
| :--- | :--- | :---: | :---: |
| **Phone Visible** | YOLO object detection detects `cell phone` overlapping person crop with confidence $\ge 0.35$ | **Solid RED Box & Flashing Alert** | 1 (Highest) |
| **Hand Raised** | Wrist landmark $y$-coordinate is higher than eye landmark: $y_{\text{wrist}} < y_{\text{eye}}$ ($confidence > 0.45$) | **Solid BLUE Box & Counter Increment** | 2 |
| **Head Down** | Pitch angle $\theta_{\text{pitch}} < -20^\circ$ and nose landmark sits below mid-shoulder line | **Solid YELLOW Box & Inattention Timer** | 3 |
| **Turned Sideways**| Yaw angle $|\theta_{\text{yaw}}| > 35^\circ$ (away from classroom board center) | **Solid ORANGE Box & Peer Interaction Warning** | 4 |
| **Facing Board** | $|\theta_{\text{yaw}}| \le 35^\circ$ and $\theta_{\text{pitch}} \ge -20^\circ$ | **Solid GREEN Box & Present Status** | 5 (Normal) |

---

## 4. Continuous Student Enrollment & Governance

ClassVision AI supports **zero-downtime continuous student enrollment**:
1. When a student registers via `StudentRegistrationModal.tsx`:
   - Enters Full Name, Roll Number, Registration / Student ID (`reg_no`), Department, Semester, Section, and Biometric Consent.
   - Captures Frontal, Left, and Right profile reference photos.
2. The backend (`/api/dataset/student/capture-register`):
   - Computes 512-d normalized embeddings for each photo angle.
   - Writes `models.Student` record.
   - Writes `models.StudentBiometricConsent` record with institutional authorization ID.
   - Writes `models.FaceTemplateRecord` storing Base64-encoded float32 vector and SHA-256 integrity hash.
   - Calls `face_recognition_service.invalidate_template_cache()`.
3. The live streaming WebSocket refreshes its memory gallery matrix on the next camera frame ($<50\text{ ms}$). The newly enrolled student is immediately identifiable in live cameras without restarting the server.

---

## 5. Multi-Modal Lecture Video-to-Notes Generation

ClassVision AI transforms raw lecture video recordings into structured, university-grade study guides and revision textbooks:
1. **Adaptive Keyframe Extraction**: Detects scene transitions and blackboard wipe events using structural similarity (SSIM) and frame difference metrics.
2. **Blackboard OCR**: PaddleOCR extracts handwritten notes, mathematical derivations, equations, and code snippets from keyframes.
3. **Multi-Modal Synthesis**: Integrates Qwen-2.5-VL / Qwen-2.5-72B Instruct via OpenRouter to analyze visual keyframes and OCR text, synthesizing:
   - Detailed Conceptual Explanations
   - Step-by-Step Mathematical Proofs
   - Technical Definitions & Syntax Guides
   - Markdown Tables & Mermaid Diagrams
   - University Exam Preparation Questions (Short & Long Answer)
4. **ReportLab Direct PDF Export**: Generates a university-branded, formatted PDF document with embedded high-resolution blackboard keyframes.

---

## 6. Database Entity-Relationship Architecture

```mermaid
erDiagram
    STUDENT ||--o{ FACE_TEMPLATE_RECORD : "has multiple angle templates"
    STUDENT ||--o| STUDENT_BIOMETRIC_CONSENT : "governed by"
    STUDENT ||--o{ STUDENT_ATTENDANCE : "logged in sessions"
    STUDENT ||--o{ STUDENT_CHECKIN : "checks in"
    STUDENT ||--o{ STUDENT_PHOTO_HISTORY : "photo versioning"
    STUDENT ||--o{ STUDENT_AUDIT_LOG : "audit trail"
    STUDENT ||--o{ FACE_AUDIT_EVENT : "biometric actions"
    CLASSROOM_SESSION ||--o{ STUDENT_ATTENDANCE : "contains"
    EXAM_SESSION ||--o{ EXAM_ANOMALY : "logs violations"

    STUDENT {
        string id PK "e.g. stu_018"
        string name "Student Full Name"
        string roll_no UK "Unique Roll Number"
        string reg_no UK "Registration Number"
        string class_name "e.g. CSE-A"
        string section "e.g. A"
        string photo_url "Frontal Profile Photo Path"
        string photo_left_url "Left Profile Photo Path"
        string photo_right_url "Right Profile Photo Path"
        string qr_code_token UK "QR Badge Credential"
        boolean is_active "Active Enrollment Status"
    }

    FACE_TEMPLATE_RECORD {
        string id PK "e.g. ft_stu_018_frontal_v1"
        string student_id FK
        string angle "frontal | left | right"
        int version "Incremental Version"
        string model_name "ArcFace_v2_512d"
        int embedding_dim "512"
        text embedding_data "Base64 Encoded Float32 Vector"
        string embedding_hash "SHA-256 Checksum"
        float quality_score "Crop Quality Metric"
        boolean is_active "Active in Gallery"
    }

    STUDENT_BIOMETRIC_CONSENT {
        string id PK "e.g. consent_stu_018"
        string student_id FK
        string consent_status "GRANTED | REVOKED"
        string consent_version "v1.0-2026"
        string authorized_by "STUDENT | PARENT | GUARDIAN"
        datetime granted_at
        datetime revoked_at
    }

    STUDENT_ATTENDANCE {
        string id PK
        string session_id FK
        string student_id FK
        boolean is_present
        string verification_status "VERIFIED | NOT_VERIFIED"
        string camera_tracking_status "TRACKED | NOT_IN_FRAME"
        string anonymous_track_id "e.g. anon_002"
    }
```

---

## 7. Hardware & Deployment Specifications

| Component | Minimum Specification | Recommended Production Specification |
| :--- | :--- | :--- |
| **Processor** | Intel Core i5 (8th Gen) / AMD Ryzen 5 | Intel Core i7 (11th Gen+) / AMD Ryzen 7 |
| **Memory (RAM)** | 8 GB DDR4 | 16 GB DDR4 / DDR5 |
| **Graphics (GPU)** | CPU Fallback (Inference: ~320 ms, 3.1 FPS) | **NVIDIA GeForce GTX 1650 (4GB VRAM) or RTX 3050+** |
| **GPU Inference Latency** | N/A | **$\approx 22.4\text{ ms}$ per frame (30–38 FPS)** |
| **Fast-Path Face Lookup** | $\approx 1.2\text{ ms}$ (CPU) | **$\le 0.12\text{ ms}$ (Vectorized NumPy on GPU-cached memory)** |
| **Operating System** | Windows 10/11 64-bit or Ubuntu 22.04 LTS | Windows 11 64-bit or Ubuntu 22.04 LTS |
| **CUDA Driver** | NVIDIA Driver $\ge 528.33$ | NVIDIA Driver $\ge 592.82$ (CUDA 12.4+) |
| **Storage** | 10 GB Free SSD Space | 25 GB NVMe SSD |
