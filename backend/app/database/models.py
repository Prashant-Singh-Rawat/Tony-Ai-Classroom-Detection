"""
backend/app/database/models.py — SQLAlchemy ORM Models
=======================================================
All data sources are clearly labeled:
  data_source: "KAGGLE_DATA" | "SYNTHETIC_DATA" | "PRETRAINED_MODEL" | "DEMO_DATA" | "REAL_PROCESSING"
No student identity data is stored — only anonymous tracking IDs.
"""

from __future__ import annotations

import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class Session(Base):
    """Classroom session record (real or demo)."""

    __tablename__ = "sessions"

    id = Column(String(64), primary_key=True)
    title = Column(String(256), nullable=False)
    course_code = Column(String(32))
    date = Column(String(16))
    start_time = Column(String(16))
    duration_minutes = Column(Integer)
    classroom = Column(String(128))
    instructor = Column(String(128))
    status = Column(String(32), default="active")
    data_source = Column(String(32), default="DEMO_DATA")  # DEMO_DATA | KAGGLE_DATA | SYNTHETIC_DATA | REAL_PROCESSING
    privacy_protected = Column(Boolean, default=True)
    instructor_roi_polygon = Column(JSON, nullable=True, default=None)  # Normalized [[x, y], ...]
    zone_filtering_enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)

    # Relationships
    detection_events = relationship("DetectionEvent", back_populates="session", cascade="all, delete-orphan")
    transcripts = relationship("Transcript", back_populates="session", cascade="all, delete-orphan")
    ocr_results = relationship("OcrResult", back_populates="session", cascade="all, delete-orphan")
    nlp_results = relationship("NlpResult", back_populates="session", cascade="all, delete-orphan")
    processing_results = relationship("ProcessingResult", back_populates="session", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Session id={self.id!r} title={self.title!r}>"


class DetectionEvent(Base):
    """Computer vision detection event — single frame analysis result."""

    __tablename__ = "detection_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64), ForeignKey("sessions.id"), nullable=False)
    frame_index = Column(Integer, default=0)
    timestamp_seconds = Column(Float, default=0.0)
    person_count = Column(Integer, default=0)
    hand_raised_count = Column(Integer, default=0)
    hand_not_raised_count = Column(Integer, default=0)
    bounding_boxes = Column(JSON, default=list)     # List[dict] — no face data
    keypoints = Column(JSON, default=list)           # Pose keypoints — no face data
    confidence_scores = Column(JSON, default=list)
    processing_fps = Column(Float)
    model_used = Column(String(64))                 # "yolov8n", "yolov8n-pose", "mediapipe"
    data_source = Column(String(32), default="REAL_PROCESSING")
    notes = Column(Text)
    created_at = Column(DateTime, default=_now)

    session = relationship("Session", back_populates="detection_events")

    def __repr__(self) -> str:
        return f"<DetectionEvent session={self.session_id!r} frame={self.frame_index}>"


class HandRaiseEventRecord(Base):
    """Phase 2.2: Temporal hand-raising event aggregated across consecutive video frames."""

    __tablename__ = "hand_raise_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(String(64), unique=True, nullable=False)
    session_id = Column(String(64), ForeignKey("sessions.id"), nullable=False)
    track_id = Column(String(64), nullable=False)
    hand_side = Column(String(32), default="NONE")       # LEFT_HAND, RIGHT_HAND, BOTH_HANDS
    state = Column(String(32), default="COMPLETED")      # RAISED, COMPLETED, NEEDS_REVIEW
    zone_classification = Column(String(32), default="STUDENT_ZONE")  # STUDENT_ZONE, INSTRUCTOR_ZONE, NEEDS_REVIEW
    start_timestamp_seconds = Column(Float, default=0.0)
    end_timestamp_seconds = Column(Float, default=0.0)
    duration_seconds = Column(Float, default=0.0)
    start_frame = Column(Integer, default=0)
    end_frame = Column(Integer, default=0)
    frame_count = Column(Integer, default=1)
    max_confidence = Column(Float, default=0.0)
    avg_confidence = Column(Float, default=0.0)
    evidence = Column(JSON, default=dict)
    data_source = Column(String(32), default="REAL_PROCESSING")
    created_at = Column(DateTime, default=_now)

    session = relationship("Session", backref="hand_raise_events")

    def __repr__(self) -> str:
        return f"<HandRaiseEventRecord event_id={self.event_id!r} track={self.track_id!r} side={self.hand_side!r}>"


class ActivityEventRecord(Base):
    """Observable physical activity event based on body posture and visible objects."""

    __tablename__ = "activity_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(String(64), unique=True, nullable=False)
    session_id = Column(String(64), ForeignKey("sessions.id"), nullable=False)
    track_id = Column(String(64), nullable=False)
    activity_label = Column(String(64), nullable=False)  # NO_FLAG_OBSERVED, HEAD_DOWN_POSTURE, PHONE_VISIBLE, etc.
    display_label = Column(String(64), nullable=False)
    status_color = Column(String(16), default="GREEN")    # GREEN, RED, ORANGE, BLUE, YELLOW
    status = Column(String(32), default="COMPLETED")      # ACTIVE, COMPLETED, NEEDS_REVIEW
    start_timestamp_seconds = Column(Float, default=0.0)
    end_timestamp_seconds = Column(Float, default=0.0)
    duration_seconds = Column(Float, default=0.0)
    start_frame = Column(Integer, default=0)
    end_frame = Column(Integer, default=0)
    frame_count = Column(Integer, default=1)
    confidence = Column(Float, default=0.0)
    evidence_source = Column(String(64), default="YOLOv8")
    evidence_details = Column(JSON, default=dict)
    data_source = Column(String(32), default="REAL_PROCESSING")
    created_at = Column(DateTime, default=_now)

    session = relationship("Session", backref="activity_events")

    def __repr__(self) -> str:
        return f"<ActivityEventRecord event_id={self.event_id!r} track={self.track_id!r} label={self.activity_label!r}>"



class Transcript(Base):
    """Speech transcription result from Faster-Whisper."""

    __tablename__ = "transcripts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64), ForeignKey("sessions.id"), nullable=False)
    audio_filename = Column(String(256))
    language = Column(String(8), default="en")
    full_text = Column(Text)
    segments = Column(JSON, default=list)   # List[{start, end, text}]
    word_count = Column(Integer, default=0)
    duration_seconds = Column(Float)
    model_used = Column(String(64), default="faster-whisper-tiny")
    data_source = Column(String(32), default="REAL_PROCESSING")
    created_at = Column(DateTime, default=_now)

    session = relationship("Session", back_populates="transcripts")


class OcrResult(Base):
    """Whiteboard / slide OCR result from EasyOCR."""

    __tablename__ = "ocr_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64), ForeignKey("sessions.id"), nullable=False)
    image_filename = Column(String(256))
    extracted_text = Column(Text)
    text_blocks = Column(JSON, default=list)   # List[{text, confidence, bbox}]
    overall_confidence = Column(Float)
    engine = Column(String(64), default="EasyOCR")
    data_source = Column(String(32), default="REAL_PROCESSING")
    created_at = Column(DateTime, default=_now)

    session = relationship("Session", back_populates="ocr_results")


class NlpResult(Base):
    """NLP analysis result for a transcript."""

    __tablename__ = "nlp_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64), ForeignKey("sessions.id"), nullable=False)
    source_type = Column(String(32))     # "transcript" | "ocr" | "combined"
    keywords = Column(JSON, default=list)
    topics = Column(JSON, default=list)
    summary = Column(Text)
    sentiment_label = Column(String(32))   # Only course-level sentiment, not individual
    model_used = Column(String(128))
    data_source = Column(String(32), default="REAL_PROCESSING")
    created_at = Column(DateTime, default=_now)

    session = relationship("Session", back_populates="nlp_results")


class RagDocument(Base):
    """Document indexed in the RAG vector store."""

    __tablename__ = "rag_documents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64))   # Optional — can be global
    doc_type = Column(String(32))     # "transcript" | "ocr_notes" | "uploaded_pdf"
    filename = Column(String(256))
    chunk_index = Column(Integer, default=0)
    content = Column(Text)
    embedding_model = Column(String(128))
    chroma_doc_id = Column(String(256))
    data_source = Column(String(32), default="REAL_PROCESSING")
    created_at = Column(DateTime, default=_now)


class ProcessingResult(Base):
    """Generic processing job result record."""

    __tablename__ = "processing_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64), ForeignKey("sessions.id"), nullable=False)
    job_type = Column(String(64))     # "vision", "speech", "ocr", "nlp", "rag"
    status = Column(String(32))       # "pending", "processing", "completed", "failed"
    input_file = Column(String(512))
    output_summary = Column(JSON)
    error_message = Column(Text)
    processing_time_seconds = Column(Float)
    data_source = Column(String(32), default="REAL_PROCESSING")
    created_at = Column(DateTime, default=_now)
    completed_at = Column(DateTime)

    session = relationship("Session", back_populates="processing_results")


class DatasetRecord(Base):
    """Dataset metadata registry — tracks what datasets are available."""

    __tablename__ = "dataset_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(256), nullable=False)
    dataset_type = Column(String(64))   # "hand_gesture", "classroom_behavior", "speech", etc.
    source = Column(String(32))         # "KAGGLE_DATA" | "SYNTHETIC_DATA"
    path = Column(String(512))
    num_samples = Column(Integer, default=0)
    num_classes = Column(Integer)
    split = Column(String(16))          # "train" | "test" | "val" | "all"
    size_bytes = Column(Integer)
    checksum_verified = Column(Boolean, default=False)
    notes = Column(Text)
    created_at = Column(DateTime, default=_now)


class ModelRecord(Base):
    """Model checkpoint registry."""

    __tablename__ = "model_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(256), nullable=False)
    model_type = Column(String(64))         # "yolov8n", "whisper", "easyocr", etc.
    version = Column(String(64))
    checkpoint_path = Column(String(512))
    is_pretrained = Column(Boolean, default=True)
    is_loaded = Column(Boolean, default=False)
    load_status = Column(String(32), default="NOT_LOADED")
    accuracy_metric = Column(String(128))   # e.g. "mAP50: NOT_EVALUATED"
    data_source = Column(String(32), default="PRETRAINED_MODEL")
    notes = Column(Text)
    created_at = Column(DateTime, default=_now)
    last_used = Column(DateTime)


class Report(Base):
    """Generated report record."""

    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(256), nullable=False)
    report_type = Column(String(32))    # "session" | "analytics" | "dataset" | "model"
    format = Column(String(8))          # "pdf" | "xlsx" | "json"
    file_path = Column(String(512))
    session_id = Column(String(64))     # Optional — report may cover multiple sessions
    data_source = Column(String(32), default="DEMO_DATA")
    report_metadata = Column(JSON)
    created_at = Column(DateTime, default=_now)


class AppSettings(Base):
    """Persisted application settings (key-value store)."""

    __tablename__ = "app_settings"

    key = Column(String(128), primary_key=True)
    value = Column(Text)
    description = Column(Text)
    updated_at = Column(DateTime, default=_now, onupdate=_now)


# =============================================================================
# Autonomous Multi-Agent Software Engineering Records
# =============================================================================

class AgentTaskRecord(Base):
    """Persistent record of an autonomous engineering task and DAG plan."""

    __tablename__ = "agent_tasks"

    id = Column(String(64), primary_key=True)
    title = Column(String(256), nullable=False)
    description = Column(Text)
    priority = Column(String(16), default="MEDIUM")
    status = Column(String(32), default="PENDING")
    assigned_agents = Column(JSON, default=list)
    dependencies = Column(JSON, default=list)
    acceptance_criteria = Column(JSON, default=list)
    plan = Column(JSON, default=list)
    progress = Column(Float, default=0.0)
    result_summary = Column(Text)
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)
    completed_at = Column(DateTime, nullable=True)


class AgentMessageRecord(Base):
    """Message audit log exchanged across the central agent communication bus."""

    __tablename__ = "agent_messages"

    id = Column(String(64), primary_key=True)
    task_id = Column(String(64), nullable=True)
    sender_agent = Column(String(64), nullable=False)
    receiver_agent = Column(String(64), nullable=False)
    message_type = Column(String(32), nullable=False)
    content = Column(JSON, default=dict)
    status = Column(String(32), default="DELIVERED")
    timestamp = Column(DateTime, default=_now)


class AgentExecutionRecord(Base):
    """Auditable log of controlled tool operations executed by an agent."""

    __tablename__ = "agent_executions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(String(64), nullable=True)
    agent_id = Column(String(64), nullable=False)
    action = Column(String(128))
    tool_name = Column(String(64))
    tool_input = Column(JSON, default=dict)
    tool_output = Column(JSON, default=dict)
    status = Column(String(32), default="SUCCESS")
    duration_ms = Column(Float, default=0.0)
    created_at = Column(DateTime, default=_now)


class AgentDebuggingRecord(Base):
    """Diagnostic trace and resolution history tracked by the Debugging Engine."""

    __tablename__ = "agent_debugging_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(String(64), nullable=False)
    error_message = Column(Text, nullable=False)
    error_severity = Column(String(16), default="MEDIUM")
    stack_trace = Column(Text)
    root_cause = Column(Text)
    affected_files = Column(JSON, default=list)
    fix_description = Column(Text)
    repair_attempt = Column(Integer, default=1)
    max_attempts = Column(Integer, default=3)
    tests_executed = Column(JSON, default=list)
    status = Column(String(32), default="ANALYZING")
    created_at = Column(DateTime, default=_now)
    resolved_at = Column(DateTime, nullable=True)


class AgentApprovalRecord(Base):
    """High-risk operations awaiting human approval."""

    __tablename__ = "agent_approvals"

    id = Column(String(64), primary_key=True)
    task_id = Column(String(64), nullable=False)
    agent_id = Column(String(64), nullable=False)
    action_type = Column(String(64), nullable=False)
    description = Column(Text)
    details = Column(JSON, default=dict)
    status = Column(String(32), default="PENDING")
    reviewed_by = Column(String(64), nullable=True)
    review_comment = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_now)
    reviewed_at = Column(DateTime, nullable=True)


class AgentMemoryRecord(Base):
    """Structured persistent engineering knowledge and project memory."""

    __tablename__ = "agent_memory_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    category = Column(String(64), nullable=False)
    key = Column(String(256), nullable=False)
    content = Column(Text, nullable=False)
    metadata_json = Column(JSON, default=dict)
    updated_at = Column(DateTime, default=_now, onupdate=_now)


class LectureJobRecord(Base):
    """Persistent lecture processing job record — real AI pipeline output."""

    __tablename__ = "lecture_jobs"

    id = Column(String(64), primary_key=True)  # job_id
    session_id = Column(String(64), nullable=False)
    filename = Column(String(256), nullable=False)
    file_size = Column(Integer, default=0)
    duration_seconds = Column(Float, default=0.0)
    duration_formatted = Column(String(32), default="00:00")
    resolution = Column(String(32), default="unknown")
    width = Column(Integer, default=0)
    height = Column(Integer, default=0)
    fps = Column(Float, default=0.0)
    status = Column(String(32), default="processing")
    stage_index = Column(Integer, default=1)
    stage_name = Column(String(64), default="Uploading & Validating Video")
    progress_pct = Column(Integer, default=8)
    stage_message = Column(Text, default="Processing initiated.")
    error_message = Column(Text, nullable=True)
    pdf_filename = Column(String(256), nullable=True)
    pdf_path = Column(Text, nullable=True)
    note_title = Column(String(256), nullable=True)
    results_json = Column(JSON, default=dict)
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)


# -----------------------------------------------------------------------------
# Class Dataset & Anonymous Attendance / Verification Models
# -----------------------------------------------------------------------------

class Student(Base):
    """Registered student record. Zero facial embeddings or biometrics stored."""

    __tablename__ = "students"

    id = Column(String(64), primary_key=True)  # e.g. "stu_038" or custom ID
    name = Column(String(128), nullable=False)
    roll_no = Column(String(32), nullable=False, unique=True, index=True)
    reg_no = Column(String(64), nullable=True, unique=True, index=True)
    class_name = Column(String(64), default="CSE-A")
    section = Column(String(16), default="A")
    qr_code_token = Column(String(128), unique=True, index=True)
    anonymous_id = Column(String(64), nullable=True)  # mapped dataset id e.g. "anon_stu_001"
    photo_url = Column(String(256), nullable=True)  # Primary frontal profile photo
    photo_left_url = Column(String(256), nullable=True)  # Optional left profile photo
    photo_right_url = Column(String(256), nullable=True)  # Optional right profile photo
    department = Column(String(64), default="Computer Science")
    course = Column(String(64), default="B.Tech Computer Science")
    semester = Column(String(16), default="6th")
    email = Column(String(128), nullable=True)
    phone = Column(String(32), nullable=True)
    enrollment_year = Column(Integer, default=2023)
    is_active = Column(Boolean, default=True)
    registration_method = Column(String(32), default="TEACHER_CAMERA_REGISTRATION")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)

    checkins = relationship("StudentCheckIn", back_populates="student", cascade="all, delete-orphan")
    attendance_records = relationship("StudentAttendance", back_populates="student", cascade="all, delete-orphan")
    photo_history = relationship("StudentPhotoHistory", back_populates="student", cascade="all, delete-orphan")
    audit_logs = relationship("StudentAuditLog", back_populates="student", cascade="all, delete-orphan")
    qr_credentials = relationship("QRCredential", back_populates="student", cascade="all, delete-orphan")
    biometric_consent = relationship("StudentBiometricConsent", back_populates="student", uselist=False, cascade="all, delete-orphan")
    face_templates = relationship("FaceTemplateRecord", back_populates="student", cascade="all, delete-orphan")
    face_rescans = relationship("FaceRescanHistory", back_populates="student", cascade="all, delete-orphan")


class StudentPhotoHistory(Base):
    """Versioned archive of student reference photographs for rollback and audit."""

    __tablename__ = "student_photo_history"

    id = Column(String(64), primary_key=True)
    student_id = Column(String(64), ForeignKey("students.id"), nullable=False)
    photo_type = Column(String(32), nullable=False)  # frontal | left | right
    file_path = Column(String(256), nullable=False)
    version = Column(Integer, default=1)
    quality_score = Column(Float, default=100.0)
    created_at = Column(DateTime, default=_now)

    student = relationship("Student", back_populates="photo_history")


class StudentAuditLog(Base):
    """Audit log tracking all changes to student profiles, photos, and associations."""

    __tablename__ = "student_audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), ForeignKey("students.id"), nullable=False)
    action = Column(String(64), nullable=False)  # PROFILE_UPDATE | PHOTO_RESCAN | QR_REGENERATE | TRACK_ASSOCIATE | MANUAL_OVERRIDE
    updated_fields = Column(JSON, default=list)
    previous_values = Column(JSON, default=dict)
    new_values = Column(JSON, default=dict)
    update_method = Column(String(32), default="TEACHER_UI")
    authorized_operator = Column(String(64), default="TEACHER")
    timestamp = Column(DateTime, default=_now)

    student = relationship("Student", back_populates="audit_logs")


class QRCredential(Base):
    """Secure, permanent student QR credential for contactless identity verification."""

    __tablename__ = "qr_credentials"

    id = Column(String(64), primary_key=True)  # e.g. "qr_cred_stu_18"
    student_id = Column(String(64), ForeignKey("students.id"), nullable=False)
    token = Column(String(128), unique=True, index=True, nullable=False)
    status = Column(String(16), default="ACTIVE")  # ACTIVE | REVOKED
    created_at = Column(DateTime, default=_now)
    revoked_at = Column(DateTime, nullable=True)
    last_scanned_at = Column(DateTime, nullable=True)

    student = relationship("Student", back_populates="qr_credentials")


class StudentCheckIn(Base):
    """Session check-in event linking verified student to an anonymous camera track."""

    __tablename__ = "student_checkins"

    id = Column(String(64), primary_key=True)
    student_id = Column(String(64), ForeignKey("students.id"), nullable=False)
    session_id = Column(String(64), ForeignKey("sessions.id"), nullable=False)
    verified_method = Column(String(32), default="QR_CODE")  # QR_CODE | STUDENT_ID | MANUAL_TEACHER
    anonymous_track_id = Column(String(64), nullable=True)  # e.g. "anon_001"
    verification_status = Column(String(32), default="VERIFIED")  # VERIFIED | PENDING | UNCERTAIN
    timestamp = Column(DateTime, default=_now)
    notes = Column(Text, nullable=True)

    student = relationship("Student", back_populates="checkins")


class StudentAttendance(Base):
    """Session-level attendance record with teacher override and camera tracking link."""

    __tablename__ = "student_attendance"

    id = Column(String(64), primary_key=True)
    session_id = Column(String(64), ForeignKey("sessions.id"), nullable=False)
    student_id = Column(String(64), ForeignKey("students.id"), nullable=False)
    is_present = Column(Boolean, default=True)
    verification_status = Column(String(32), default="VERIFIED")  # VERIFIED | NOT_VERIFIED | MANUAL_OVERRIDE
    camera_tracking_status = Column(String(32), default="TRACKED")  # TRACKED | UNCERTAIN | NOT_IN_FRAME
    anonymous_track_id = Column(String(64), nullable=True)
    hand_raise_count = Column(Integer, default=0)
    hand_raise_duration_sec = Column(Float, default=0.0)
    left_turns_count = Column(Integer, default=0)
    right_turns_count = Column(Integer, default=0)
    head_down_count = Column(Integer, default=0)
    phone_detection_count = Column(Integer, default=0)
    tracking_interruption_count = Column(Integer, default=0)
    teacher_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)

    student = relationship("Student", back_populates="attendance_records")


# ============================================================
# Phase 8: Autonomous Face Recognition & Biometric Governance Models
# ============================================================

class StudentBiometricConsent(Base):
    """Institutional biometric consent tracking for automated face recognition."""
    __tablename__ = "student_biometric_consents"

    id = Column(String(64), primary_key=True)  # e.g. "consent_stu_18"
    student_id = Column(String(64), ForeignKey("students.id"), unique=True, nullable=False)
    consent_status = Column(String(32), default="GRANTED")  # GRANTED | REVOKED | PENDING_REVIEW
    consent_version = Column(String(32), default="v1.0-2026")
    consent_text = Column(Text, nullable=False)
    authorized_by = Column(String(128), default="STUDENT")
    institutional_authorization_id = Column(String(64), default="INST-AUTH-2026-CS")
    granted_at = Column(DateTime, default=_now)
    revoked_at = Column(DateTime, nullable=True)
    alternative_method = Column(String(64), default="QR_CODE_CREDENTIAL")
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)

    student = relationship("Student", back_populates="biometric_consent")


class FaceTemplateRecord(Base):
    """Encrypted 128-dimensional mathematical face embedding templates."""
    __tablename__ = "face_template_records"

    id = Column(String(64), primary_key=True)  # e.g. "ft_stu_18_frontal_v1"
    student_id = Column(String(64), ForeignKey("students.id"), nullable=False)
    angle = Column(String(32), default="frontal")  # frontal | left | right
    version = Column(Integer, default=1)
    model_name = Column(String(64), default="SFace_v1_128d")
    embedding_dim = Column(Integer, default=128)
    embedding_data = Column(Text, nullable=False)  # Base64-encoded float32 vector with sha256 checksum
    embedding_hash = Column(String(64), nullable=False)
    quality_score = Column(Float, default=100.0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=_now)

    student = relationship("Student", back_populates="face_templates")


class FaceRescanHistory(Base):
    """Audit trail of biometric template updates and re-enrollment comparisons."""
    __tablename__ = "face_rescan_history"

    id = Column(String(64), primary_key=True)
    student_id = Column(String(64), ForeignKey("students.id"), nullable=False)
    previous_template_id = Column(String(64), nullable=True)
    new_template_id = Column(String(64), nullable=False)
    angle = Column(String(32), default="frontal")
    similarity_with_previous = Column(Float, default=1.0)
    quality_score = Column(Float, default=100.0)
    approved_by = Column(String(128), default="ADMINISTRATOR")
    reason = Column(Text, default="Routine reference image update")
    created_at = Column(DateTime, default=_now)

    student = relationship("Student", back_populates="face_rescans")


class FaceRecognitionAttempt(Base):
    """Realtime face recognition attempt log across camera frames."""
    __tablename__ = "face_recognition_attempts"

    id = Column(String(64), primary_key=True)
    session_id = Column(String(64), nullable=False)
    track_id = Column(String(64), nullable=False)
    matched_student_id = Column(String(64), ForeignKey("students.id"), nullable=True)
    top_similarity = Column(Float, default=0.0)
    second_similarity = Column(Float, default=0.0)
    margin = Column(Float, default=0.0)
    consecutive_frames = Column(Integer, default=1)
    status = Column(String(32), default="NOT_IDENTIFIED")  # MATCH_CONFIRMED | NOT_IDENTIFIED | AMBIGUOUS_REJECTED | NO_FACE_DETECTED | LOW_QUALITY
    timestamp = Column(DateTime, default=_now)


class FaceAuditEvent(Base):
    """Institutional audit log of all biometric operations."""
    __tablename__ = "face_audit_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(64), ForeignKey("students.id"), nullable=True)
    action = Column(String(64), nullable=False)  # CONSENT_GRANTED | CONSENT_REVOKED | TEMPLATE_ENROLLED | TEMPLATE_RESCANNED | TEMPLATE_DELETED | AUTO_ATTENDANCE_MARKED
    details = Column(JSON, default=dict)
    operator = Column(String(128), default="SYSTEM")
    timestamp = Column(DateTime, default=_now)


# -----------------------------------------------------------------------------
# Phase 10: Examination Monitoring Models
# -----------------------------------------------------------------------------

class ExamSession(Base):
    """Formal examination monitoring session with invigilator and roster."""

    __tablename__ = "exam_sessions"

    id = Column(String(64), primary_key=True)  # e.g. "exam_sess_001"
    exam_name = Column(String(128), nullable=False)
    subject = Column(String(64), nullable=False)
    date = Column(String(16))
    duration_minutes = Column(Integer, default=180)
    classroom = Column(String(64), default="Room 401")
    invigilator = Column(String(128), default="Dr. Smith")
    camera_id = Column(String(64), default="CAM_01")
    status = Column(String(32), default="ACTIVE")  # ACTIVE | COMPLETED | PAUSED
    total_registered = Column(Integer, default=0)
    total_verified = Column(Integer, default=0)
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)

    alerts = relationship("ReviewAlert", back_populates="exam_session", cascade="all, delete-orphan")


class AnonymousTrack(Base):
    """Anonymous camera tracking session lifecycle. Zero biometrics stored."""

    __tablename__ = "anonymous_tracks"

    id = Column(String(64), primary_key=True)  # "track_001", "track_002"
    session_id = Column(String(64), ForeignKey("sessions.id"), nullable=False)
    first_seen_timestamp = Column(Float, default=0.0)
    last_seen_timestamp = Column(Float, default=0.0)
    total_frames_tracked = Column(Integer, default=1)
    occlusion_count = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    assigned_student_id = Column(String(64), ForeignKey("students.id"), nullable=True)
    created_at = Column(DateTime, default=_now)


class HeadPoseEventRecord(Base):
    """Timestamped 3D head pose orientation event (Yaw, Pitch, Roll)."""

    __tablename__ = "head_pose_events"

    id = Column(String(64), primary_key=True)
    session_id = Column(String(64), nullable=False, index=True)
    track_id = Column(String(64), nullable=False, index=True)
    direction = Column(String(32), nullable=False)  # FRONT | LEFT | RIGHT | DOWN | UP | UNCERTAIN
    yaw = Column(Float, default=0.0)
    pitch = Column(Float, default=0.0)
    roll = Column(Float, default=0.0)
    start_timestamp_seconds = Column(Float, default=0.0)
    end_timestamp_seconds = Column(Float, default=0.0)
    duration_seconds = Column(Float, default=0.0)
    confidence = Column(Float, default=0.0)
    is_exam_alert_candidate = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_now)


class ObjectDetectionEventRecord(Base):
    """Validated object detection event (phone, book, notes) with track association."""

    __tablename__ = "object_detection_events"

    id = Column(String(64), primary_key=True)
    session_id = Column(String(64), nullable=False, index=True)
    track_id = Column(String(64), nullable=True)  # Associated track or UNCERTAIN
    object_class = Column(String(32), nullable=False)  # cell_phone | book | paper | calculator
    confidence = Column(Float, default=0.0)
    bbox = Column(JSON, default=list)
    timestamp_seconds = Column(Float, default=0.0)
    ownership_status = Column(String(32), default="UNCERTAIN")  # ASSOCIATED | UNCERTAIN | AMBIGUOUS
    created_at = Column(DateTime, default=_now)


class ReviewAlert(Base):
    """Invigilator examination review alert requiring human validation."""

    __tablename__ = "review_alerts"

    id = Column(String(64), primary_key=True)
    exam_session_id = Column(String(64), ForeignKey("exam_sessions.id"), nullable=False)
    track_id = Column(String(64), nullable=False)
    student_id = Column(String(64), nullable=True)
    alert_type = Column(String(64), nullable=False)  # REPEATED_HEAD_TURNS | SUSTAINED_SIDEWAYS | PHONE_DETECTED
    description = Column(Text, nullable=False)
    timestamp_seconds = Column(Float, default=0.0)
    severity = Column(String(16), default="MEDIUM")  # LOW | MEDIUM | HIGH
    review_status = Column(String(32), default="PENDING")  # PENDING | REVIEWED | DISMISSED
    invigilator_notes = Column(Text, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_now)

    exam_session = relationship("ExamSession", back_populates="alerts")







# ============================================================
# Lecture Intelligence Module Tables
# ============================================================

class LectureRecording(Base):
    """Uploaded classroom lecture video metadata."""
    __tablename__ = "lecture_recordings"

    recording_id = Column(Integer, primary_key=True, autoincrement=True)
    subject = Column(String(200), nullable=True)
    title = Column(String(500), nullable=True)
    upload_date = Column(DateTime, default=_now)
    video_path = Column(String(1000), nullable=False)
    duration_seconds = Column(Float, nullable=True)
    status = Column(String(50), default="pending")  # pending|processing|complete|failed
    job_id = Column(String(100), nullable=True, unique=True)
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)


class LectureFrame(Base):
    """Sampled key frame from lecture video for analysis."""
    __tablename__ = "lecture_frames"

    frame_id = Column(Integer, primary_key=True, autoincrement=True)
    recording_id = Column(Integer, ForeignKey("lecture_recordings.recording_id"), nullable=False)
    frame_index = Column(Integer, nullable=False)
    timestamp_seconds = Column(Float, nullable=False)
    file_path = Column(String(1000), nullable=True)
    content_type = Column(String(50), nullable=True)   # "SLIDE" | "BOARD" | "LECTURER" | "MIXED"
    perceptual_hash = Column(String(64), nullable=True)
    is_keyframe = Column(Integer, default=1)   # 1=yes, 0=no


class LectureExtractedText(Base):
    """OCR and VLM extracted text items from lecture frames."""
    __tablename__ = "lecture_extracted_text"

    item_id = Column(Integer, primary_key=True, autoincrement=True)
    recording_id = Column(Integer, ForeignKey("lecture_recordings.recording_id"), nullable=False)
    frame_id = Column(Integer, ForeignKey("lecture_frames.frame_id"), nullable=True)
    source_type = Column(String(50), nullable=False)  # "PPT" | "BOARD" | "HANDWRITTEN" | "VLM"
    content = Column(Text, nullable=False)
    confidence = Column(Float, nullable=True)
    ocr_method = Column(String(50), nullable=True)   # "PaddleOCR" | "EasyOCR" | "Qwen3-VL"
    timestamp_seconds = Column(Float, nullable=True)
    created_at = Column(DateTime, default=_now)


class LectureTopic(Base):
    """Topic/section detected in a lecture recording."""
    __tablename__ = "lecture_topics"

    topic_id = Column(Integer, primary_key=True, autoincrement=True)
    recording_id = Column(Integer, ForeignKey("lecture_recordings.recording_id"), nullable=False)
    title = Column(String(500), nullable=False)
    start_seconds = Column(Float, nullable=True)
    end_seconds = Column(Float, nullable=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_now)


class LectureNote(Base):
    """Generated lecture notes (various modes) for a recording."""
    __tablename__ = "lecture_notes_generated"

    note_id = Column(Integer, primary_key=True, autoincrement=True)
    recording_id = Column(Integer, ForeignKey("lecture_recordings.recording_id"), nullable=False)
    mode = Column(String(50), nullable=False)   # "COMPLETE"|"EXAM_PREP"|"REVISION"|"TOPIC"
    content_json = Column(Text, nullable=True)  # JSON string of structured notes
    markdown_text = Column(Text, nullable=True)
    pdf_path = Column(String(1000), nullable=True)
    created_at = Column(DateTime, default=_now)
    llm_model = Column(String(200), nullable=True)
    provenance = Column(String(100), default="REAL_AI_PROCESSING")


# =============================================================================
# University ERP Institutional Models (Users, Faculty, Invigilators, Classrooms)
# =============================================================================

class User(Base):
    """Institutional User Account (Administrator, Faculty, Examination Invigilator)."""
    __tablename__ = "users"

    id = Column(String(64), primary_key=True)               # UUID or custom ID
    user_id = Column(String(32), unique=True, nullable=False, index=True) # e.g. "ADMIN-001", "FAC-001", "INV-001"
    name = Column(String(128), nullable=False)
    email = Column(String(128), unique=True, nullable=False, index=True)
    hashed_password = Column(String(256), nullable=False)
    role = Column(String(32), nullable=False, index=True)   # ADMINISTRATOR | FACULTY | INVIGILATOR
    department = Column(String(128), default="General Administration")
    is_active = Column(Boolean, default=True)
    must_change_password = Column(Boolean, default=False)
    failed_login_attempts = Column(Integer, default=0)
    locked_until = Column(DateTime, nullable=True)
    last_login_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)


class Department(Base):
    """Academic Department (e.g. Computer Science, Artificial Intelligence)."""
    __tablename__ = "departments"

    id = Column(String(64), primary_key=True)
    name = Column(String(128), unique=True, nullable=False)
    code = Column(String(32), unique=True, nullable=False, index=True) # e.g. "CSE", "AI-DS", "ECE"
    head_of_department = Column(String(128), nullable=True)
    contact_email = Column(String(128), nullable=True)
    office_location = Column(String(128), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=_now)


class Course(Base):
    """Degree Program or Course (e.g. B.Tech Computer Science, M.Tech AI)."""
    __tablename__ = "courses"

    id = Column(String(64), primary_key=True)
    department_id = Column(String(64), ForeignKey("departments.id"), nullable=True)
    name = Column(String(128), nullable=False)
    code = Column(String(32), unique=True, nullable=False, index=True) # e.g. "BT-CSE", "MT-AI"
    degree_level = Column(String(32), default="Undergraduate") # Undergraduate | Postgraduate | Doctoral
    total_semesters = Column(Integer, default=8)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=_now)


class Subject(Base):
    """Curriculum Subject / Course Module (e.g. CS402 Advanced Computer Vision)."""
    __tablename__ = "subjects"

    id = Column(String(64), primary_key=True)
    course_id = Column(String(64), ForeignKey("courses.id"), nullable=True)
    department_id = Column(String(64), ForeignKey("departments.id"), nullable=True)
    name = Column(String(128), nullable=False)
    code = Column(String(32), unique=True, nullable=False, index=True) # e.g. "CS402", "CS405"
    semester = Column(String(16), default="6th")
    credits = Column(Integer, default=4)
    syllabus_summary = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=_now)


class Faculty(Base):
    """University Academic Faculty Member."""
    __tablename__ = "faculty"

    id = Column(String(64), primary_key=True)
    user_id = Column(String(64), ForeignKey("users.id"), nullable=False, unique=True)
    faculty_id = Column(String(32), unique=True, nullable=False, index=True) # e.g. "FAC-001"
    name = Column(String(128), nullable=False)
    department = Column(String(128), default="Computer Science")
    designation = Column(String(64), default="Associate Professor")
    email = Column(String(128), nullable=False)
    phone = Column(String(32), nullable=True)
    office_room = Column(String(64), nullable=True)
    specialization = Column(String(128), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=_now)


class FacultySubjectAssignment(Base):
    """Maps Faculty to assigned teaching subjects."""
    __tablename__ = "faculty_subject_assignments"

    id = Column(String(64), primary_key=True)
    faculty_id = Column(String(64), ForeignKey("faculty.id"), nullable=False)
    subject_id = Column(String(64), ForeignKey("subjects.id"), nullable=False)
    classroom = Column(String(64), default="CS-101")
    academic_year = Column(String(32), default="2026-2027")
    semester = Column(String(16), default="Spring 2026")
    created_at = Column(DateTime, default=_now)


class Invigilator(Base):
    """Examination Supervision & Invigilation Officer."""
    __tablename__ = "invigilators"

    id = Column(String(64), primary_key=True)
    user_id = Column(String(64), ForeignKey("users.id"), nullable=False, unique=True)
    invigilator_id = Column(String(32), unique=True, nullable=False, index=True) # e.g. "INV-001"
    name = Column(String(128), nullable=False)
    department = Column(String(128), default="Examination Control Division")
    designation = Column(String(64), default="Senior Invigilator")
    email = Column(String(128), nullable=False)
    phone = Column(String(32), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=_now)


class Classroom(Base):
    """Physical University Classroom / Lecture Hall / Examination Center."""
    __tablename__ = "classrooms"

    id = Column(String(64), primary_key=True)
    room_number = Column(String(64), unique=True, nullable=False, index=True) # e.g. "CS-101", "LAB-01"
    name = Column(String(128), nullable=True)
    building = Column(String(128), default="Academic Block A")
    floor = Column(String(32), default="1st Floor")
    capacity = Column(Integer, default=60)
    room_type = Column(String(64), default="LECTURE_HALL") # LECTURE_HALL | COMPUTER_LAB | EXAM_CENTER | SEMINAR_ROOM
    department = Column(String(128), default="Computer Science")
    is_camera_connected = Column(Boolean, default=True)
    active_session_id = Column(String(64), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=_now)


class ClassroomCamera(Base):
    """Camera mounted within a classroom."""
    __tablename__ = "classroom_cameras"

    id = Column(String(64), primary_key=True)
    classroom_id = Column(String(64), ForeignKey("classrooms.id"), nullable=False)
    camera_name = Column(String(64), nullable=False) # e.g. "CAM_01_REAR"
    rtsp_url = Column(String(256), nullable=True)
    camera_type = Column(String(32), default="OVERHEAD_WIDE") # OVERHEAD_WIDE | FRONTAL_PODIUM | REAR_CORNER
    resolution = Column(String(32), default="1920x1080")
    fps = Column(Integer, default=30)
    status = Column(String(32), default="ONLINE") # ONLINE | OFFLINE | DEGRADED
    created_at = Column(DateTime, default=_now)


class RefreshToken(Base):
    """Secure Refresh Token storage with rotation."""
    __tablename__ = "refresh_tokens"

    id = Column(String(64), primary_key=True)
    user_id = Column(String(64), ForeignKey("users.id"), nullable=False)
    token_hash = Column(String(256), nullable=False, unique=True, index=True)
    expires_at = Column(DateTime, nullable=False)
    revoked = Column(Boolean, default=False)
    created_at = Column(DateTime, default=_now)


class InAppNotification(Base):
    """Real-time In-App Notifications for Users."""
    __tablename__ = "in_app_notifications"

    id = Column(String(64), primary_key=True)
    user_id = Column(String(64), ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(128), nullable=False)
    message = Column(Text, nullable=False)
    type = Column(String(32), default="INFO") # INFO | SUCCESS | WARNING | ALERT
    read = Column(Boolean, default=False)
    link = Column(String(256), nullable=True)
    created_at = Column(DateTime, default=_now)

