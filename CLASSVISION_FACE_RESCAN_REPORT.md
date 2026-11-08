# CLASSVISION AI — BIOMETRIC FACE RESCAN & ENROLLMENT AUDIT REPORT
**Document Reference:** `CLASSVISION_FACE_RESCAN_REPORT.md`  
**Subsystem:** Biometric Enrollment & Lifecycle Management  
**Compliance Standard:** FERPA / GDPR-Aligned Academic Biometrics  
**Date of Audit:** November 2026  

---

## 1. Executive Summary

Reference facial photographs degrade in relevance over time due to natural aging, hairstyle transformations, eyeglasses, or poor initial enrollment conditions. ClassVision AI now provides a **transactional, verifiable face rescan workflow** that allows students and authorized instructors to capture updated reference photographs and refresh mathematical facial embeddings without corrupting existing database records.

---

## 2. The Rescan Workflow Architecture

```mermaid
sequenceDiagram
    autonumber
    actor User as Instructor / Student
    participant UI as StudentProfileModal.tsx
    participant Quality as Quality Pre-Check (Laplacian/YuNet)
    participant Engine as FaceRecognitionService
    participant DB as SQLite (classvision_ai.db)
    participant Audit as FaceAuditEvent & History

    User->>UI: Select angle (Frontal, Left 45°, Right 45°) & Capture
    UI->>Quality: POST /api/dataset/registration/precheck-quality
    Quality-->>UI: Sharpness (>100), Eye-to-Eye (>50px), Lighting (Passed)
    User->>UI: Click "Save & Update Face Template" with Reason
    UI->>Engine: POST /api/face/rescan
    Engine->>DB: Check Biometric Consent (Must be GRANTED)
    Engine->>Engine: YuNet Detect & Align Face
    Engine->>Engine: SFace 128-d Feature Embedding
    Engine->>DB: Query Current Active Template
    Engine->>Engine: Compute Comparative Cosine Similarity
    alt Rescan Valid & SFace Successful
        Engine->>DB: Mark Old Template is_active = False
        Engine->>DB: Insert New FaceTemplateRecord (v_next, unique id)
        Engine->>Audit: Insert FaceRescanHistory & FaceAuditEvent
        Engine->>Engine: Invalidate & Refresh In-Memory Gallery Cache
        Engine-->>UI: HTTP 200: SUCCESS (Similarity: 95.4%, Version: v2)
        UI-->>User: Visual Confirmation Badge
    else Face Detection Fails or Poor Framing
        Engine->>DB: Transaction Rollback (No DB Changes)
        Engine-->>UI: HTTP 400: Rollback Triggered (Old template retained)
    end
```

---

## 3. Comparative Similarity & Drift Analysis

When a student rescans their facial reference image, the engine computes the cosine similarity between the newly generated 128-d vector and the previous active template vector:

$$\text{Similarity}_{\text{rescan}} = \frac{\mathbf{v}_{\text{new}} \cdot \mathbf{v}_{\text{prev}}}{\lVert \mathbf{v}_{\text{new}} \rVert \lVert \mathbf{v}_{\text{prev}} \rVert}$$

### Similarity Tiers & Automated Actions:

| Comparative Cosine Similarity | Biological / Contextual Interpretation | System Action | Approval Required |
| :--- | :--- | :--- | :--- |
| **0.88 – 1.00** | **Identical Individual / Stable Features**: Same student under varied lighting or updated haircut. | **Auto-Approved & Activated**: Prior template archived (`is_active = False`), new template activated (`is_active = True`). | Standard teacher log |
| **0.40 – 0.87** | **Significant Appearance Change**: Eyeglasses change, facial hair growth, or aging. Still within true match cluster. | **Approved with Flag**: Registered with notice in audit logs (`RESCAN_DRIFT_FLAGGED`). | Teacher sign-off |
| **< 0.40** | **Identity Mismatch / Different Person**: The captured image does not match the enrolled student record. | **Rejection & Escalation**: Prevents account takeover; previous template remains active; requires admin biometric override. | Admin review |

---

## 4. Rollback & Atomic Integrity Guarantees

In accordance with strict database ACID compliance:
1. **Pre-Validation First:** If image decoding fails, if YuNet finds zero faces, or if sharpness is below the 50.0 variance threshold, the engine immediately aborts with an informative exception before touching template tables.
2. **Atomic Inactivation:** Previous templates are never deleted; their `is_active` flag is set to `False`, preserving historical biometric state.
3. **Rollback Resilience:** Unit test `test_09_rollback_on_failed_rescan` proves that attempting to rescan with corrupt or blank imagery leaves active templates completely intact and uncorrupted.

---

## 5. UI & Audit Trail Components

The rescan capability is exposed through three intuitive interface locations:
1. **Live Classroom Student Roster:** Each row features a dedicated `RESCAN` button that opens the modal directly to the rescan tab.
2. **Student Profile Modal — Rescan Tab:**
   - Multi-angle selector (`Frontal`, `Left 45°`, `Right 45°`).
   - Real-time video viewfinder with dashed framing guide and quality feedback.
   - Rescan Reason / Audit Justification input field.
   - Comparative similarity summary chip (`Comparative Similarity: 98.4% - CONFIRMED`).
3. **Face Gallery & History Tab:**
   - Visual cards showing all registered angle templates (Version, Quality score, SHA256 checksum).
   - Chronological rescan history log with operator timestamp and similarity score.

