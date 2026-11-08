"""
backend/app/schemas/lecture_notes.py — Schemas for Real AI Lecture Notes Pipeline
===================================================================================
Updated for the real multimodal pipeline:
 - Faster-Whisper transcript segments
 - Qwen-VL frame analyses
 - SentenceTransformer topic segments
 - AI-generated study notes (14 sections)
 - Summaries (complete / short / topic-wise / revision)
 - Practice questions (short / descriptive / MCQ)
 - ReportLab PDF output
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ── Transcript ──────────────────────────────────────────────────────────────────
class TranscriptSegment(BaseModel):
    start: float = Field(..., description="Start timestamp in seconds")
    end: float = Field(..., description="End timestamp in seconds")
    text: str = Field(..., description="Spoken transcript text")
    confidence: Optional[float] = Field(default=None)


# ── Visual frame analysis ───────────────────────────────────────────────────────
class FrameAnalysis(BaseModel):
    frame_index: int
    timestamp_s: float
    timestamp_formatted: str
    text_content: str
    topic: str
    concepts: List[str] = Field(default_factory=list)
    frame_description: str = ""


# ── Topic segments ──────────────────────────────────────────────────────────────
class TopicItem(BaseModel):
    id: str
    title: str
    description: str
    start_time: float
    end_time: float
    start_formatted: str
    end_formatted: str
    subtopics: List[str] = Field(default_factory=list)
    window_indices: List[int] = Field(default_factory=list)


# ── Study notes ─────────────────────────────────────────────────────────────────
class StudyNotesSections(BaseModel):
    lecture_title: str
    subject: str = ""
    topic: str = ""
    video_filename: str = ""
    processing_date: str = ""
    source_info: Dict[str, Any] = Field(default_factory=dict)
    subject_classification: str = ""
    introduction: str = ""
    learning_objectives: List[str] = Field(default_factory=list)
    chapters: List[Dict[str, Any]] = Field(default_factory=list)
    main_topics: List[str] = Field(default_factory=list)
    detailed_topic_explanations: List[Dict[str, Any]] = Field(default_factory=list)
    subtopics: List[Dict[str, Any]] = Field(default_factory=list)
    important_definitions: List[Dict[str, Any]] = Field(default_factory=list)
    important_concepts: List[Dict[str, Any]] = Field(default_factory=list)
    mathematical_formulas: List[Dict[str, Any]] = Field(default_factory=list)
    algorithms_and_procedures: List[Dict[str, Any]] = Field(default_factory=list)
    comparison_tables: List[Dict[str, Any]] = Field(default_factory=list)
    examples: List[Dict[str, Any]] = Field(default_factory=list)
    examples_and_case_studies: List[Dict[str, Any]] = Field(default_factory=list)
    diagrams_and_visual_explanations: List[Dict[str, Any]] = Field(default_factory=list)
    formulas_and_equations: List[Dict[str, Any]] = Field(default_factory=list)
    important_points: List[str] = Field(default_factory=list)
    key_takeaways: List[str] = Field(default_factory=list)
    examination_preparation: Dict[str, Any] = Field(default_factory=dict)
    quick_revision: Dict[str, Any] = Field(default_factory=dict)
    quick_revision_notes: List[str] = Field(default_factory=list)
    important_qa: List[Dict[str, Any]] = Field(default_factory=list)
    notes_markdown: str = ""


# ── Summaries ──────────────────────────────────────────────────────────────────
class SummaryOptions(BaseModel):
    complete_summary: str = ""
    short_summary: str = ""
    topic_wise_summary: List[Dict[str, str]] = Field(default_factory=list)
    quick_revision_sheet: List[str] = Field(default_factory=list)


# ── Questions ──────────────────────────────────────────────────────────────────
class MCQItem(BaseModel):
    question: str
    options: List[str] = Field(default_factory=list)
    correct_index: int = 0
    explanation: str = ""


class QuestionsOutput(BaseModel):
    short_answer: List[Dict[str, str]] = Field(default_factory=list)
    descriptive: List[Dict[str, str]] = Field(default_factory=list)
    mcq: List[MCQItem] = Field(default_factory=list)


# ── Video metadata ─────────────────────────────────────────────────────────────
class VideoMetadata(BaseModel):
    filename: str
    file_size_bytes: int = 0
    file_size_formatted: str = ""
    duration_seconds: float = 0.0
    duration_formatted: str = "00:00"
    width: int = 0
    height: int = 0
    resolution: str = "unknown"
    fps: float = 0.0
    total_frames: int = 0
    has_audio: bool = False
    audio_sample_rate: Optional[int] = None
    audio_channels: Optional[int] = None


# ── Job status ─────────────────────────────────────────────────────────────────
class LectureJobStatus(BaseModel):
    job_id: str
    session_id: str
    status: str = Field(..., description="pending | processing | completed | failed")
    stage_index: int = Field(..., description="Stage 1 to 11")
    stage_name: str
    progress_pct: int = Field(..., description="Progress 0-100")
    stage_message: str
    error_message: Optional[str] = None
    created_at: str
    updated_at: str


# ── Full job results ───────────────────────────────────────────────────────────
class LectureJobResults(BaseModel):
    job_id: str
    session_id: str
    status: str
    filename: Optional[str] = None
    metadata: VideoMetadata
    has_speech: bool = False
    has_visual_content: bool = False
    content_sufficiency: str = "PARTIAL"
    transcript_language: str = "en"
    transcript_full_text: str = ""
    transcript_segments: List[TranscriptSegment] = Field(default_factory=list)
    frame_analyses: List[FrameAnalysis] = Field(default_factory=list)
    topics: List[TopicItem] = Field(default_factory=list)
    notes: Optional[StudyNotesSections] = None
    summaries: Optional[SummaryOptions] = None
    questions: Optional[QuestionsOutput] = None
    pdf_available: bool = False
    pdf_filename: Optional[str] = None
    pdf_download_url: Optional[str] = None
    pdf_preview_url: Optional[str] = None
    docx_available: bool = False
    docx_filename: Optional[str] = None
    docx_download_url: Optional[str] = None
    notes_markdown: Optional[str] = None
    processing_time_seconds: float = 0.0


# ── Legacy compatibility aliases ───────────────────────────────────────────────
# These preserve imports from old code that referenced these names
OcrBlock = FrameAnalysis  # rough alias for old references
OcrFrameResult = FrameAnalysis
SummaryOptions = SummaryOptions
TopicItem = TopicItem
TranscriptSegment = TranscriptSegment
VideoMetadata = VideoMetadata
LectureJobStatus = LectureJobStatus
LectureJobResults = LectureJobResults
StudyNotesSections = StudyNotesSections
