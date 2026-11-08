# ClassVision AI — Student Dataset Quality & Compliance Audit

**Date:** 2026-11-06  
**Audited Directory:** `C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset\raw_data`  
**Audit Tool:** `scripts/audit_raw_student_dataset.py`  
**Output Machine Log:** `reports/dataset_audit_raw.json`  

---

## 1. Dataset Overview & Inventory

The raw student enrollment dataset consists of 49 unique student directory records. Each directory contains standard multi-angle identification assets and video sequences collected for identity verification registration.

| Metric | Target Value | Observed Value | Conformance |
| :--- | :--- | :--- | :--- |
| **Total Student Folders** | 49 | 49 | **100%** |
| **Total Enrolled Photographs** | 147 (3 per student) | 147 | **100%** |
| **Total Enrollment Video Clips** | 49 (1 per student) | 49 | **100%** |
| **Corrupt / Unreadable Images** | 0 | 0 | **PASSED** |
| **Corrupt / Unreadable Videos** | 0 | 0 | **PASSED** |
| **SHA-256 Hash Collisions** | 0 | 0 | **PASSED** |
| **Metadata Integrity** | Valid Name & Roll No | Valid across all 49 | **PASSED** |

---

## 2. Image Asset Specifications

Each enrolled student has exactly 3 registered photographs representing different capture angles (`photo1.jpg`, `photo2.jpg`, `photo3.jpg`):

- **Image Dimensions:** $1200 \times 1600$ pixels (Portrait aspect ratio 3:4)
- **Color Space:** 3-channel RGB (JPEG encoding)
- **Average File Size:** 320 KB – 580 KB
- **Content:** Neutral background enrollment portraits
- **Integrity Validation:** Every file decoded successfully via OpenCV `cv2.imread` without pixel corruption or decoding errors.

---

## 3. Video Asset Specifications

Each student directory contains 1 video sequence (`video.mp4`):

- **Container & Codec:** MP4 container / H.264 video codec
- **Resolution:** $480 \times 854$ pixels (Portrait aspect ratio 9:16)
- **Frame Rate:** 30.00 FPS
- **Duration Range:** 1.37 seconds (41 frames) to 3.59 seconds (108 frames)
- **Integrity Validation:** Every file validated through OpenCV `cv2.VideoCapture` with continuous frame decoding.

---

## 4. Privacy & Ethical Boundaries

> [!IMPORTANT]
> The raw student assets are enrollment identity verification references.
> They are strictly governed by educational privacy regulations:
> - **No Facial Recognition Models:** No FaceNet, ArcFace, DeepFace, or OpenFace models are trained or evaluated on this data.
> - **No Biometric Embeddings:** No facial vectors or landmark distance matrices are stored in the SQLite database or filesystem.
> - **Zero File Modifications:** All original assets in `C:\Users\prash\OneDrive\Documents\Desktop\ClassVision_Dataset\raw_data` remain unmodified and read-only.

---

## 5. Verification Mapping in System Database

The 49 student directories were cross-referenced with the active SQLite database (`classvision_ai.db`).
All 49 students are populated with valid roll numbers, names, and enrollment status:
- Student Roll `18` (Prashant): Linked to active camera track `anon_001` with `is_present=1` and `verification_status="VERIFIED"`.
- Remaining 48 students: Initialized with `is_present=0` and `verification_status="UNVERIFIED"`, ready for live QR scan, ID entry, or teacher verification.

