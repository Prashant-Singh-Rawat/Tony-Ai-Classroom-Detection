"""
backend/app/schemas/lecture_notes.py — Schemas for AI Lecture Notes & Video Processing
======================================================================================
Defines typed models for:
- Video metadata & upload
- 9-stage processing progress
- Spoken transcripts & OCR frames
- Topic hierarchy
- 14-section comprehensive study notes
- Summary & revision options
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class TranscriptSegment(BaseModel):
    start: float = Field(..., description="Start timestamp in seconds")
    end: float = Field(..., description="End timestamp in seconds")
    text: str = Field(..., description="Spoken transcript text")
    confidence: Optional[float] = Field(default=None, description="Confidence if available")


class OcrBlock(BaseModel):
    text: str = Field(..., description="Recognized line of text")
    confidence: float = Field(default=0.0, description="OCR confidence score")
    bbox: Optional[List[List[int]]] = Field(default=None, description="Bounding coordinates")


class OcrFrameResult(BaseModel):
    frame_index: int = Field(..., description="Index of extracted frame")
    timestamp_seconds: float = Field(..., description="Timestamp in seconds")
    timestamp_formatted: str = Field(default="00:00:00", description="Formatted HH:MM:SS")
    text_content: str = Field(..., description="Full text extracted from frame")
    text_blocks: List[OcrBlock] = Field(default_factory=list, description="Extracted text blocks")
    confidence: float = Field(default=0.0, description="Mean confidence score")
    has_math: bool = Field(default=False, description="Whether mathematical notation was detected")
    associated_topic: Optional[str] = Field(default=None, description="Topic associated with this frame")


class TopicItem(BaseModel):
    id: str = Field(..., description="Unique topic identifier")
    title: str = Field(..., description="Main topic title")
    description: str = Field(..., description="Educational description of the topic")
    start_time: float = Field(..., description="Earliest appearance in seconds")
    end_time: float = Field(..., description="Latest appearance in seconds")
    start_formatted: str = Field(default="00:00", description="Formatted start time MM:SS or HH:MM:SS")
    end_formatted: str = Field(default="00:00", description="Formatted end time MM:SS or HH:MM:SS")
    subtopics: List[str] = Field(default_factory=list, description="Subtopic names")
    related_transcript_segments: List[int] = Field(default_factory=list, description="Indices of related transcripts")
    related_ocr_frames: List[int] = Field(default_factory=list, description="Indices of related OCR frames")


class StudyNotesSections(BaseModel):
    """The 14 mandatory study notes sections specified in prompt."""
    lecture_title: str = Field(..., description="1. Lecture Title")
    subject_and_overview: str = Field(..., description="2. Subject and Overview")
    introduction: str = Field(..., description="3. Introduction")
    main_topics: List[str] = Field(default_factory=list, description="4. Main Topics list")
    detailed_topic_explanations: List[Dict[str, Any]] = Field(default_factory=list, description="5. Detailed Topic Explanations")
    subtopics: List[Dict[str, Any]] = Field(default_factory=list, description="6. Subtopics breakdown")
    important_definitions: List[Dict[str, str]] = Field(default_factory=list, description="7. Important Definitions with terms")
    important_concepts: List[Dict[str, str]] = Field(default_factory=list, description="8. Important Concepts")
    examples: List[Dict[str, str]] = Field(default_factory=list, description="9. Educational examples")
    formulas_and_equations: List[Dict[str, str]] = Field(default_factory=list, description="10. Formulas and Equations")
    important_points: List[str] = Field(default_factory=list, description="11. Important Points bullet list")
    key_takeaways: List[str] = Field(default_factory=list, description="12. Key Takeaways")
    quick_revision_notes: List[str] = Field(default_factory=list, description="13. Quick Revision Notes")
    important_qa: List[Dict[str, str]] = Field(default_factory=list, description="14. Important Questions and Answers")


class SummaryOptions(BaseModel):
    complete_summary: str = Field(..., description="Comprehensive lecture summary")
    short_summary: str = Field(..., description="Concise executive summary")
    topic_wise_summary: List[Dict[str, str]] = Field(default_factory=list, description="Summary per topic")
    quick_revision_sheet: List[str] = Field(default_factory=list, description="Rapid revision bullets")


class VideoMetadata(BaseModel):
    filename: str
    file_size_bytes: int
    file_size_formatted: str
    duration_seconds: float
    duration_formatted: str
    width: int
    height: int
    fps: float
    total_frames: int
    has_audio: bool
    audio_sample_rate: Optional[int] = None
    audio_channels: Optional[int] = None


class LectureJobStatus(BaseModel):
    job_id: str
    session_id: str
    status: str = Field(..., description="pending | processing | completed | failed")
    stage_index: int = Field(..., description="Stage 1 to 9")
    stage_name: str = Field(..., description="Current pipeline stage name")
    progress_pct: int = Field(..., description="Progress percentage 0-100")
    stage_message: str = Field(..., description="Detailed status message")
    error_message: Optional[str] = None
    created_at: str
    updated_at: str


class LectureJobResults(BaseModel):
    job_id: str
    session_id: str
    status: str
    metadata: VideoMetadata
    has_speech: bool
    has_ocr_text: bool
    content_sufficiency: str = Field(..., description="SUFFICIENT | PARTIAL | INSUFFICIENT")
    content_sufficiency_note: str
    transcript_full_text: str
    transcript_language: str
    transcript_segments: List[TranscriptSegment]
    ocr_frames: List[OcrFrameResult]
    topics: List[TopicItem]
    notes: StudyNotesSections
    summaries: SummaryOptions
    processing_time_seconds: float

