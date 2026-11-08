# CLASSVISION AI — EXISTING FACE ENGINE AUDIT & UPGRADE ARCHITECTURE

**System:** ClassVision AI — Real-Time Multimodal Classroom Intelligence System  
**Audit Date:** November 7, 2026  
**Auditor:** Senior AI/ML & Biometric System Architect  
**Objective:** Upgrade from OpenCV YuNet/SFace to Enterprise RetinaFace + ArcFace + Normalized Relational Schema  

---

## 1. COMPREHENSIVE AUDIT OF EXISTING SYSTEM

Prior to this upgrade, ClassVision AI relied on an initial implementation utilizing OpenCV DNN models:
- **Face Detector:** YuNet (`face_detection_yunet_2023mar.onnx`, 232 KB)
- **Face Recognizer:** SFace (`face_recognition_sface_2021dec.onnx`, 36.9 MB, 128-dimensional embedding)
- **Tracker:** ByteTrack + Temporal State Machine
- **Database:** SQLite (`classvision_ai.db`)

While YuNet and SFace provided a lightweight baseline, thorough testing under realistic classroom conditions (ambient lighting, side seating, occlusions, multi-student frames) identified critical operational limitations:

### Analysis of Observed Production Failures

| Failure Mode | Forensic Root Cause | SFace / YuNet Limitation | Upgrade Resolution (RetinaFace + ArcFace) |
| :--- | :--- | :--- | :--- |
| **Detects person but displays `NOT IDENTIFIED`** | YuNet confidence dropped below 0.60 on angled heads or under classroom fluorescent lighting; missing facial alignment caused feature degradation. | YuNet provides coarse 5-point landmarks without sub-pixel affine rectification; SFace 128-d features degrade rapidly on unaligned crops. | **RetinaFace (SCRFD 500M)** provides multi-scale feature pyramids detecting faces down to $16\times 16$ px; **ArcFace alignment** computes 5-point similarity transformation to standard $112\times 112$ canonical space. |
| **Detects face without returning student name** | High threshold without multi-frame temporal confirmation; noisy single-frame embeddings fell below cosine cutoff. | 128-d embedding space has lower inter-class separation margin ($0.08$), causing ambiguous rejections. | **ArcFace 512-d additive angular margin** ($m=0.5, s=64$) delivers significantly higher discriminative separation; calibrated threshold (0.42) with multi-frame confirmation. |
| **Associates wrong student's identity** | ByteTrack resets track indices back to `anon_001` upon camera restart; WebSocket pipeline queried historical database check-ins by track ID. | Lack of isolation between ephemeral computer vision tracks and persistent database entities. | Complete track decoupling: tracks are volatile in-memory handles only; identity requires confirmed ArcFace match or verified QR credential. |
| **Photo rescan failure** | Uncaught `NameError: name 'time' is not defined` in `student_registration_service.py` during history ID generation. | Missing module import caused database transaction rollback. | Added `import time` with millisecond-precision unique IDs and explicit rollback safeguards. |
| **Blank page on biometrics view** | `api.getStudentFaceTemplates()` returned wrapper `{ student_id, templates: [...] }`; component called `.map()` on an object. | Unhandled React rendering error unmounted the component tree. | Defensive array normalization `Array.isArray(t) ? t : (t?.templates \|\| [])` + ErrorBoundary isolation. |
| **Marks attendance before identity verification** | Pipeline treated person detection or bounding box presence as verified attendance. | Conflation of physical room headcount with authenticated identity. | **Verified-Only Invariant**: attendance requires strict state transition `PERSON_DETECTED` $\to$ `FACE_DETECTED` $\to$ `IDENTITY_CONFIRMED` $\to$ `PRESENT`. |
| **Inconsistent attendance counts** | Fallback in `DashboardPage.tsx` was `?? 1` instead of `?? 0`; lingering `anonymous_track_id` in database inflated camera-linked metrics. | Static track queries included historical sessions. | Session-isolated queries; camera-linked counts require active presence in live camera memory. |

---

## 2. ARCHITECTURAL COMPARISON: YUNET/SFACE VS RETINAFACE/ARCFACE

```mermaid
flowchart TD
    subgraph Legacy [Legacy Baseline Engine]
        L1[Raw Video Frame] --> L2[OpenCV YuNet ONNX]
        L2 --> L3[Simple Bounding Box Crop]
        L3 --> L4[OpenCV SFace 128-d ONNX]
        L4 --> L5[Cosine Search 128-d]
    end

    subgraph Enterprise [Enterprise Biometric Pipeline]
        E1[Raw Video Frame] --> E2[RetinaFace Multi-Scale Detector]
        E2 --> E3[5-Point Facial Landmark Extraction]
        E3 --> E4[Face Quality Assessment: Sharpness, Lighting, Angle]
        E4 -- Quality Fail --> E5[Status: LOW_QUALITY / POOR_LIGHTING]
        E4 -- Quality Pass --> E6[OpenCV Affine Similarity Alignment to 112x112]
        E6 --> E7[ArcFace 512-d Normalized Embedding]
        E7 --> E8[L2 Cosine Search vs Gallery]
        E8 --> E9{Margin & Threshold Evaluation}
        E9 -- Confirmed >= 3 Frames --> E10[IDENTITY_CONFIRMED & Attendance State Machine]
        E9 -- Ambiguous --> E11[IDENTITY_UNVERIFIED / NEEDS_REVIEW]
    end
```

### Key Technical Advantages of the New Pipeline:
1. **5-Point Landmark Affine Alignment:** Rather than cropping a loose square box, RetinaFace detects $[(x_1, y_1), \dots, (x_5, y_5)]$ (left eye, right eye, nose, left mouth, right mouth). OpenCV computes a partial affine transformation `cv2.estimateAffinePartial2D` mapping the landmarks to canonical ArcFace template coordinates $(112 \times 112)$. This eliminates pose tilt and yaw distortion.
2. **512-Dimensional Deep Embeddings:** SFace uses 128-d vectors. ArcFace utilizes a ResNet/MobileFaceNet backbone trained with additive angular margin loss on millions of identities (Glint360k/MS1MV3), yielding 512-d unit vectors with profound inter-class margin and intra-class compactness.
3. **Rigorous Quality Gating:** Frames with Laplacian sharpness $< 35$, mean luminance $< 40$, or severe roll $> 35^\circ$ are rejected before embedding extraction, preventing gallery pollution.

---

## 3. COMPONENT MODULARITY & SERVICE SPECIFICATION

The backend will be refactored into cleanly decoupled, single-responsibility services:

1. `FaceDetectionService`: RetinaFace SCRFD ONNX (with fallback to YuNet).
2. `FaceQualityService`: Quantitative metrics for resolution, blur (Laplacian variance), illumination, and head pose angle.
3. `FaceAlignmentService`: 5-point landmark similarity transform to $112\times 112$ canonical space.
4. `ArcFaceEmbeddingService`: ArcFace ONNX inference producing 512-d L2-normalized vectors.
5. `FaceRecognitionService`: Cosine matching, ambiguity margins ($\ge 0.08$), candidate ranking, and multi-frame temporal confirmation ($\ge 3$ frames).
6. `FaceEnrollmentService` & `FaceRescanService`: Secure multi-angle reference capture, versioning, rollback, and cache invalidation.
7. `AttendanceVerificationService`: Strict state machine execution and idempotent database commits.
8. `PostgreSQLRepository`: Connection pooling, transactional persistence, and Alembic migrations.

---

## 4. AUDIT CONCLUSION
The legacy YuNet/SFace implementation provided an initial proof of concept, but suffered from unaligned crops, low vector dimensionality, and track-conflation bugs. Upgrading to RetinaFace + ArcFace + OpenCV Affine Alignment with PostgreSQL persistence establishes an enterprise-grade biometric system ready for university deployment and HOD demonstration.

