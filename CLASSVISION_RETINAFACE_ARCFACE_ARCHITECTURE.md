# ClassVision AI — RetinaFace & ArcFace Architecture Specification
**Enterprise Biometric Identity & Multimodal Classroom Intelligence**  
*Document Version:* 2.0.0 (Production Release)  
*Date:* November 2026  
*Target Audience:* Academic Leadership, Head of Department (HOD), Biometric Systems Reviewers

---

## 1. Executive Summary

ClassVision AI has transitioned from legacy 2D bounding-box heuristics and 128-dimensional SFace prototypes to an enterprise-grade biometric identification pipeline combining **RetinaFace (SCRFD 500M ONNX)** for multi-scale landmark detection and **ArcFace (w600k_mbf ONNX)** for 512-dimensional angular margin feature embeddings.

The system decouples **posture and behavioral analytics** (handled by YOLOv8/YOLO11 Pose and ByteTrack) from **facial biometric identity verification**, ensuring that physical spatial tracking never artificially synthesizes or overrides confirmed biometric identity.

```
+---------------------------------------------------------------------------------------------------+
|                                 ClassVision AI Dual Pipeline Architecture                        |
+---------------------------------------------------------------------------------------------------+
|                                                                                                   |
|  [ Camera Frame (1920x1080 / 1280x720 / 640x480) ]                                                |
|       |                                                                                           |
|       +--------------------------------------------+                                              |
|       |                                            |                                              |
|       v                                            v                                              |
|  [ Spatial & Behavioral Branch ]          [ Biometric Identification Branch ]                     |
|  - YOLOv8/YOLO11 Pose (17 keypoints)      - Person Region Crop                                    |
|  - Classroom Object Detection             - RetinaFace (SCRFD 500M ONNX)                          |
|  - ByteTrack Multi-Object Tracking         - 5-Point Affine Similarity Alignment (112x112)        |
|  - Hand-Raise State Machine               - Quantitative Quality Gate (Laplacian, Luminance)      |
|                                           - ArcFace Deep Feature Extraction (512-d L2 Normalized) |
|                                           - Cosine Similarity Matching Gallery (Threshold >=0.40) |
|                                           - Multi-Frame Confirmation Accumulator (>=3 frames)     |
|                                                    |                                              |
|       +--------------------------------------------+                                              |
|       |                                                                                           |
|       v                                                                                           |
|  [ Biometric State Engine & Identity HUD ]                                                        |
|  - States: PERSON_DETECTED -> FACE_DETECTED -> IDENTITY_PENDING -> MATCH_CONFIRMED                |
|  - Overlay: NAME + ROLL NO + IDENTITY VERIFIED + PRESENT                                         |
|  - Attendance Record: Idempotent Commit to PostgreSQL/SQLite                                      |
+---------------------------------------------------------------------------------------------------+
```

---

## 2. Face Detection Subsystem: RetinaFace (SCRFD 500M)

### 2.1 Model Specifications
- **Model Architecture:** Sample and Computation Redistribution for Efficient Face Detection (SCRFD) 500M parameters.
- **Model File:** `models/face_recognition/det_500m.onnx` (2.41 MB).
- **Execution Engine:** ONNXRuntime (`CPUExecutionProvider` / `CUDAExecutionProvider`).
- **Input Resolution:** Dynamic scaling ($320\times 320$ to $640\times 640$).
- **Outputs:**
  - Multi-scale bounding boxes $(x_1, y_1, x_2, y_2)$
  - Confidence classification scores ($[0.0, 1.0]$)
  - 5 Facial Keypoints: Left Eye, Right Eye, Nose Tip, Left Mouth Corner, Right Mouth Corner

### 2.2 Fallback Strategy
If ONNX runtime fails or weights are unavailable, the engine falls back gracefully to **OpenCV YuNet** (`face_detection_yunet_2023mar.onnx`), ensuring zero downtime.

---

## 3. Facial Quality Governance & Alignment

Prior to feature extraction, every face crop is evaluated against an objective biometric quality gate:

| Metric | Measurement Technique | Acceptable Threshold | Action on Failure |
| :--- | :--- | :--- | :--- |
| **Resolution** | Min bounding box dimension | $\ge 40\times 40\text{ px}$ | Rejected: `LOW_RESOLUTION` |
| **Sharpness** | Variance of Laplacian filter | $\text{Var}(\nabla^2 I) \ge 30.0$ | Rejected: `BLURRY_FACE` |
| **Illumination** | Mean pixel luminance | $35.0 \le \mu_I \le 245.0$ | Rejected: `POOR_LIGHTING` |
| **Contrast** | Standard deviation of luminance | $\sigma_I \ge 18.0$ | Rejected: `POOR_LIGHTING` |
| **Pose Angle** | Roll angle from inter-ocular vector | $\theta_{\text{roll}} \le 35.0^\circ$ | Rejected: `EXTREME_ANGLE` |

### 3.1 5-Point Affine Similarity Transformation
Detected landmarks are mapped into canonical ArcFace $112\times 112$ space using partial affine transformation:
$$\begin{bmatrix} x' \\ y' \end{bmatrix} = \begin{bmatrix} s \cos\theta & -s \sin\theta \\ s \sin\theta & s \cos\theta \end{bmatrix} \begin{bmatrix} x \\ y \end{bmatrix} + \begin{bmatrix} t_x \\ t_y \end{bmatrix}$$
Canonical reference points ($112\times 112$ space):
- Left eye: $(38.29, 51.70)$
- Right eye: $(73.53, 51.50)$
- Nose tip: $(56.03, 71.74)$
- Left mouth: $(41.55, 92.37)$
- Right mouth: $(70.73, 92.20)$

This removes head tilt, yaw variations up to $\pm 30^\circ$, and distance scale differences.

---

## 4. Deep Feature Extraction: ArcFace (w600k_mbf)

### 4.1 Loss Function & Angular Margin
ArcFace employs Additive Angular Margin Loss:
$$L = -\frac{1}{N} \sum_{i=1}^N \log \frac{e^{s(\cos(\theta_{y_i} + m))}}{e^{s(\cos(\theta_{y_i} + m))} + \sum_{j \ne y_i} e^{s \cos \theta_j}}$$
where $s = 64$ is the feature scale and $m = 0.5$ is the additive angular margin. This penalizes intra-class variance and maximizes inter-class geodesic distance on the hypersphere.

### 4.2 Representation Specifications
- **Model File:** `models/face_recognition/w600k_mbf.onnx` (12.99 MB).
- **Dimensionality:** 512 dimensions ($\text{float32}$).
- **Normalization:** Strict L2 normalization:
  $$\hat{\mathbf{v}} = \frac{\mathbf{v}}{\|\mathbf{v}\|_2}, \quad \|\hat{\mathbf{v}}\|_2 = 1.0$$
- **Matching Metric:** Cosine similarity:
  $$\text{sim}(\hat{\mathbf{u}}, \hat{\mathbf{v}}) = \hat{\mathbf{u}} \cdot \hat{\mathbf{v}} = \sum_{k=1}^{512} u_k v_k \in [-1.0, 1.0]$$

---

## 5. Decision Logic & Multi-Frame Confirmation

To eliminate transient lighting spikes or false matches, ClassVision AI implements a multi-frame temporal accumulator:

```
Frame t:    Probe Face -> Match candidate stu_18 (sim=0.72) -> consecutive=1 (PENDING_CONFIRMATION)
Frame t+1:  Probe Face -> Match candidate stu_18 (sim=0.71) -> consecutive=2 (PENDING_CONFIRMATION)
Frame t+2:  Probe Face -> Match candidate stu_18 (sim=0.73) -> consecutive=3 (MATCH_CONFIRMED)
            ==> Mark Attendance: VERIFIED & PRESENT
```

### Threshold Parameters
- **Cosine Similarity Threshold ($\tau$):** $0.40$
- **Ambiguity Margin ($\Delta$):** $0.08$ ($s_{\text{top}} - s_{\text{runner\_up}} \ge 0.08$)
- **Confirmation Frame Count ($K$):** $3$ consecutive frames within $2.5\text{ seconds}$

If an unknown person enters the frame, the top match score remains well below $\tau$ (typically $< 0.15$), and the system safely designates them as `NOT_IDENTIFIED` without triggering attendance.

