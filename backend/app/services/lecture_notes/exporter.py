"""
backend/app/services/lecture_notes/exporter.py — Document Exporters for Study Notes
===================================================================================
Exports generated lecture notes and summaries into:
1. Complete Study Notes (PDF) via ReportLab
2. Complete Study Notes (DOCX) via python-docx
3. Plain Text Notes (TXT)
4. Short Summary (PDF) via ReportLab
5. Quick Revision Sheet (PDF) via ReportLab
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from backend.app.core.config import REPO_ROOT

EXPORTS_DIR = REPO_ROOT / "data" / "lecture_exports"
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)


class LectureNotesExporter:
    """Handles professional document generation for lecture notes."""

    def __init__(self, output_dir: Path = EXPORTS_DIR) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    # -------------------------------------------------------------------------
    # 1. Complete Study Notes PDF
    # -------------------------------------------------------------------------
    def export_full_pdf(self, job_data: Dict[str, Any]) -> str:
        job_id = job_data.get("job_id", "job")
        filepath = self.output_dir / f"study_notes_{job_id}.pdf"

        doc = SimpleDocTemplate(
            str(filepath),
            pagesize=letter,
            rightMargin=45,
            leftMargin=45,
            topMargin=45,
            bottomMargin=45,
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "DocTitle",
            parent=styles["Title"],
            fontSize=22,
            leading=26,
            textColor=colors.HexColor("#0f172a"),
            alignment=0,
            spaceAfter=4,
        )
        subtitle_style = ParagraphStyle(
            "DocSubtitle",
            parent=styles["Normal"],
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#475569"),
            spaceAfter=12,
        )
        h1_style = ParagraphStyle(
            "Heading1_Custom",
            parent=styles["Heading1"],
            fontSize=14,
            leading=18,
            textColor=colors.HexColor("#1e40af"),
            spaceBefore=14,
            spaceAfter=6,
            keepWithNext=True,
        )
        h2_style = ParagraphStyle(
            "Heading2_Custom",
            parent=styles["Heading2"],
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#334155"),
            spaceBefore=8,
            spaceAfter=4,
            keepWithNext=True,
        )
        body_style = ParagraphStyle(
            "Body_Custom",
            parent=styles["Normal"],
            fontSize=9.5,
            leading=13.5,
            textColor=colors.HexColor("#1e293b"),
            spaceAfter=6,
        )
        bullet_style = ParagraphStyle(
            "Bullet_Custom",
            parent=styles["Normal"],
            fontSize=9.5,
            leading=13.5,
            textColor=colors.HexColor("#1e293b"),
            leftIndent=15,
            spaceAfter=4,
        )
        callout_style = ParagraphStyle(
            "Callout",
            parent=styles["Normal"],
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#1e3a8a"),
            backColor=colors.HexColor("#eff6ff"),
            borderColor=colors.HexColor("#bfdbfe"),
            borderWidth=1,
            borderPadding=6,
            spaceAfter=8,
            borderRadius=4,
        )

        notes = job_data.get("notes", {})
        meta = job_data.get("metadata", {})
        story = []

        # Header Title Banner
        story.append(Paragraph(notes.get("lecture_title", "Classroom Lecture Study Notes"), title_style))
        meta_line = f"Subject: <b>{notes.get('subject_and_overview', 'Classroom Lecture')}</b> &nbsp;|&nbsp; Video: {meta.get('filename', 'video')} &nbsp;|&nbsp; Duration: {meta.get('duration_formatted', '—')}"
        story.append(Paragraph(meta_line, subtitle_style))
        story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#2563eb"), spaceAfter=14))

        # Section 2: Subject and Overview
        story.append(Paragraph("1. Subject &amp; Overview", h1_style))
        story.append(Paragraph(notes.get("subject_and_overview", ""), body_style))

        # Section 3: Introduction
        story.append(Paragraph("2. Introduction", h1_style))
        story.append(Paragraph(notes.get("introduction", ""), body_style))

        # Section 4: Main Topics
        story.append(Paragraph("3. Main Topics Covered", h1_style))
        for top in notes.get("main_topics", []):
            story.append(Paragraph(f"• <b>{top}</b>", bullet_style))
        story.append(Spacer(1, 6))

        # Section 5: Detailed Topic Explanations
        story.append(Paragraph("4. Detailed Topic Explanations", h1_style))
        for item in notes.get("detailed_topic_explanations", []):
            story.append(Paragraph(f"<b>{item.get('title', '')}</b>", h2_style))
            story.append(Paragraph(item.get("explanation", ""), body_style))
            if item.get("key_points"):
                for kp in item.get("key_points", []):
                    story.append(Paragraph(f"&nbsp;&nbsp;– {kp}", bullet_style))

        # Section 6: Subtopics
        story.append(Paragraph("5. Subtopics Breakdown", h1_style))
        for st in notes.get("subtopics", []):
            story.append(Paragraph(f"<b>{st.get('name', '')}</b>", h2_style))
            story.append(Paragraph(st.get("details", ""), body_style))

        # Section 7: Important Definitions
        story.append(Paragraph("6. Important Definitions", h1_style))
        defs = notes.get("important_definitions", [])
        if defs:
            table_data = [[Paragraph("<b>Term</b>", body_style), Paragraph("<b>Definition</b>", body_style)]]
            for d in defs:
                table_data.append([
                    Paragraph(f"<b>{d.get('term', '')}</b>", body_style),
                    Paragraph(d.get("definition", ""), body_style),
                ])
            t = Table(table_data, colWidths=[130, 390])
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ]))
            story.append(t)
            story.append(Spacer(1, 8))
        else:
            story.append(Paragraph("No explicit definitions were identified.", body_style))

        # Section 8: Important Concepts
        story.append(Paragraph("7. Important Concepts", h1_style))
        for c in notes.get("important_concepts", []):
            story.append(Paragraph(f"<b>{c.get('concept', '')}</b>: {c.get('description', '')}", bullet_style))

        # Section 9: Examples
        story.append(Paragraph("8. Examples &amp; Case Studies", h1_style))
        for ex in notes.get("examples", []):
            story.append(Paragraph(f"<b>{ex.get('title', 'Example')}</b>: {ex.get('description', '')}", body_style))

        # Section 10: Formulas and Equations
        story.append(Paragraph("9. Formulas &amp; Equations", h1_style))
        forms = notes.get("formulas_and_equations", [])
        if forms:
            for f in forms:
                story.append(Paragraph(f"<b>{f.get('name', 'Formula')}</b>: <code>{f.get('equation', '')}</code><br/><i>{f.get('notes', '')}</i>", callout_style))
        else:
            story.append(Paragraph("No mathematical formulas identified in this session.", body_style))

        # Section 11: Important Points
        story.append(Paragraph("10. Important Points", h1_style))
        for pt in notes.get("important_points", []):
            story.append(Paragraph(f"• {pt}", bullet_style))

        # Section 12: Key Takeaways
        story.append(Paragraph("11. Key Takeaways", h1_style))
        for kt in notes.get("key_takeaways", []):
            story.append(Paragraph(f"✔ <b>{kt}</b>", bullet_style))

        # Section 13: Quick Revision Notes
        story.append(Paragraph("12. Quick Revision Notes", h1_style))
        for qr in notes.get("quick_revision_notes", []):
            story.append(Paragraph(f"⚡ {qr}", bullet_style))

        # Section 14: Questions & Answers
        story.append(Paragraph("13. Important Questions &amp; Answers", h1_style))
        for qa in notes.get("important_qa", []):
            story.append(Paragraph(f"<b>Q: {qa.get('question', '')}</b>", h2_style))
            story.append(Paragraph(f"<b>A:</b> {qa.get('answer', '')}", body_style))
            story.append(Spacer(1, 4))

        # Footer
        story.append(Spacer(1, 14))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#94a3b8"), spaceAfter=8))
        story.append(Paragraph("Generated by ClassVision AI — Multimodal Classroom Intelligence System (Faster-Whisper + EasyOCR + NLP).", subtitle_style))

        doc.build(story)
        return str(filepath)

    # -------------------------------------------------------------------------
    # 2. Complete Study Notes DOCX
    # -------------------------------------------------------------------------
    def export_full_docx(self, job_data: Dict[str, Any]) -> str:
        job_id = job_data.get("job_id", "job")
        filepath = self.output_dir / f"study_notes_{job_id}.docx"

        doc = docx.Document()

        # Page margins
        for section in doc.sections:
            section.top_margin = Inches(0.8)
            section.bottom_margin = Inches(0.8)
            section.left_margin = Inches(0.8)
            section.right_margin = Inches(0.8)

        notes = job_data.get("notes", {})
        meta = job_data.get("metadata", {})

        # Document Title
        p_title = doc.add_paragraph()
        run_title = p_title.add_run(notes.get("lecture_title", "Classroom Lecture Study Notes"))
        run_title.font.size = Pt(20)
        run_title.font.bold = True
        run_title.font.color.rgb = RGBColor(15, 23, 42)

        # Meta line
        p_meta = doc.add_paragraph()
        run_meta = p_meta.add_run(
            f"Subject: {notes.get('subject_and_overview', 'Lecture')} | Video: {meta.get('filename', 'video')} | Duration: {meta.get('duration_formatted', '—')}"
        )
        run_meta.font.size = Pt(9.5)
        run_meta.font.color.rgb = RGBColor(100, 116, 139)

        doc.add_paragraph().paragraph_format.space_after = Pt(8)

        def add_section(heading: str, content: str = ""):
            h = doc.add_heading(heading, level=1)
            h.paragraph_format.space_before = Pt(14)
            h.paragraph_format.space_after = Pt(4)
            if content:
                p = doc.add_paragraph(content)
                p.paragraph_format.space_after = Pt(6)

        add_section("1. Subject & Overview", notes.get("subject_and_overview", ""))
        add_section("2. Introduction", notes.get("introduction", ""))

        add_section("3. Main Topics Covered")
        for top in notes.get("main_topics", []):
            doc.add_paragraph(top, style="List Bullet")

        add_section("4. Detailed Topic Explanations")
        for item in notes.get("detailed_topic_explanations", []):
            h = doc.add_heading(item.get("title", ""), level=2)
            h.paragraph_format.space_before = Pt(8)
            doc.add_paragraph(item.get("explanation", ""))
            for kp in item.get("key_points", []):
                doc.add_paragraph(kp, style="List Bullet")

        add_section("5. Subtopics Breakdown")
        for st in notes.get("subtopics", []):
            st_name = st.get("name", "") if isinstance(st, dict) else str(st)
            st_det = st.get("details", "") if isinstance(st, dict) else ""
            doc.add_heading(st_name, level=2)
            if st_det:
                doc.add_paragraph(st_det)

        add_section("6. Important Definitions")
        defs = notes.get("important_definitions", [])
        if defs:
            table = doc.add_table(rows=1, cols=2)
            table.style = "Table Grid"
            hdr_cells = table.rows[0].cells
            hdr_cells[0].text = "Term"
            hdr_cells[1].text = "Definition"
            for d in defs:
                row_cells = table.add_row().cells
                row_cells[0].text = d.get("term", "")
                row_cells[1].text = d.get("definition", "")
        else:
            doc.add_paragraph("No explicit definitions identified.")

        add_section("7. Important Concepts")
        for c in notes.get("important_concepts", []):
            p = doc.add_paragraph(style="List Bullet")
            r1 = p.add_run(f"{c.get('concept', '')}: ")
            r1.bold = True
            p.add_run(c.get("description", ""))

        add_section("8. Examples & Case Studies")
        for ex in notes.get("examples", []):
            p = doc.add_paragraph()
            r1 = p.add_run(f"{ex.get('title', 'Example')}: ")
            r1.bold = True
            p.add_run(ex.get("description", ""))

        add_section("9. Formulas & Equations")
        forms = notes.get("formulas_and_equations", [])
        if forms:
            for f in forms:
                p = doc.add_paragraph()
                r1 = p.add_run(f"{f.get('name', 'Formula')}: ")
                r1.bold = True
                r2 = p.add_run(f.get("equation", ""))
                r2.font.color.rgb = RGBColor(37, 99, 235)
                p.add_run(f"\nNotes: {f.get('notes', '')}")
        else:
            doc.add_paragraph("No mathematical formulas identified in this session.")

        add_section("10. Important Points")
        for pt in notes.get("important_points", []):
            doc.add_paragraph(pt, style="List Bullet")

        add_section("11. Key Takeaways")
        for kt in notes.get("key_takeaways", []):
            doc.add_paragraph(kt, style="List Bullet")

        add_section("12. Quick Revision Notes")
        for qr in notes.get("quick_revision_notes", []):
            doc.add_paragraph(qr, style="List Bullet")

        add_section("13. Important Questions & Answers")
        for qa in notes.get("important_qa", []):
            p_q = doc.add_paragraph()
            r_q = p_q.add_run(f"Q: {qa.get('question', '')}")
            r_q.bold = True
            p_a = doc.add_paragraph(f"A: {qa.get('answer', '')}")
            p_a.paragraph_format.space_after = Pt(6)

        doc.save(str(filepath))
        return str(filepath)

    # -------------------------------------------------------------------------
    # 3. Plain Text (TXT) Notes
    # -------------------------------------------------------------------------
    def export_txt(self, job_data: Dict[str, Any]) -> str:
        job_id = job_data.get("job_id", "job")
        filepath = self.output_dir / f"study_notes_{job_id}.txt"

        notes = job_data.get("notes", {})
        meta = job_data.get("metadata", {})
        lines = []

        lines.append("=" * 78)
        lines.append(f"CLASSVISION AI — LECTURE STUDY NOTES")
        lines.append(f"Title:    {notes.get('lecture_title', 'Classroom Lecture')}")
        lines.append(f"Subject:  {notes.get('subject_and_overview', 'General')}")
        lines.append(f"Video:    {meta.get('filename', '')} ({meta.get('duration_formatted', '')})")
        lines.append("=" * 78)
        lines.append("")

        def add_block(title: str, body: str = "", items: List[str] = None):
            lines.append(f"--- {title.upper()} ---")
            if body:
                lines.append(body)
            if items:
                for it in items:
                    lines.append(f"  * {it}")
            lines.append("")

        add_block("1. Subject and Overview", notes.get("subject_and_overview", ""))
        add_block("2. Introduction", notes.get("introduction", ""))
        add_block("3. Main Topics", items=notes.get("main_topics", []))

        lines.append("--- 4. DETAILED TOPIC EXPLANATIONS ---")
        for item in notes.get("detailed_topic_explanations", []):
            lines.append(f"Topic: {item.get('title', '')}")
            lines.append(item.get("explanation", ""))
            for kp in item.get("key_points", []):
                lines.append(f"  - {kp}")
            lines.append("")

        lines.append("--- 5. SUBTOPICS ---")
        for st in notes.get("subtopics", []):
            lines.append(f"  * {st.get('name', '')}: {st.get('details', '')}")
        lines.append("")

        lines.append("--- 6. IMPORTANT DEFINITIONS ---")
        for d in notes.get("important_definitions", []):
            lines.append(f"  * {d.get('term', '')}: {d.get('definition', '')}")
        lines.append("")

        lines.append("--- 7. IMPORTANT CONCEPTS ---")
        for c in notes.get("important_concepts", []):
            lines.append(f"  * {c.get('concept', '')}: {c.get('description', '')}")
        lines.append("")

        lines.append("--- 8. EXAMPLES ---")
        for ex in notes.get("examples", []):
            lines.append(f"  * {ex.get('title', '')}: {ex.get('description', '')}")
        lines.append("")

        lines.append("--- 9. FORMULAS & EQUATIONS ---")
        for f in notes.get("formulas_and_equations", []):
            lines.append(f"  * {f.get('name', '')}: {f.get('equation', '')} ({f.get('notes', '')})")
        lines.append("")

        add_block("10. Important Points", items=notes.get("important_points", []))
        add_block("11. Key Takeaways", items=notes.get("key_takeaways", []))
        add_block("12. Quick Revision Notes", items=notes.get("quick_revision_notes", []))

        lines.append("--- 13. IMPORTANT QUESTIONS & ANSWERS ---")
        for idx, qa in enumerate(notes.get("important_qa", []), 1):
            lines.append(f"Q{idx}: {qa.get('question', '')}")
            lines.append(f"A{idx}: {qa.get('answer', '')}")
            lines.append("")

        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        return str(filepath)

    # -------------------------------------------------------------------------
    # 4. Short Summary PDF
    # -------------------------------------------------------------------------
    def export_summary_pdf(self, job_data: Dict[str, Any]) -> str:
        job_id = job_data.get("job_id", "job")
        filepath = self.output_dir / f"summary_{job_id}.pdf"

        doc = SimpleDocTemplate(str(filepath), pagesize=letter, rightMargin=45, leftMargin=45, topMargin=45, bottomMargin=45)
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle("T", parent=styles["Title"], fontSize=20, leading=24, textColor=colors.HexColor("#0f172a"), alignment=0)
        h1 = ParagraphStyle("H", parent=styles["Heading1"], fontSize=13, leading=17, textColor=colors.HexColor("#1e40af"), spaceBefore=12, spaceAfter=4)
        body = ParagraphStyle("B", parent=styles["Normal"], fontSize=10, leading=14, textColor=colors.HexColor("#1e293b"), spaceAfter=6)
        bullet = ParagraphStyle("Bu", parent=styles["Normal"], fontSize=9.5, leading=13.5, textColor=colors.HexColor("#1e293b"), leftIndent=15, spaceAfter=4)

        summaries = job_data.get("summaries", {})
        notes = job_data.get("notes", {})
        story = []

        story.append(Paragraph(f"Lecture Summary: {notes.get('lecture_title', 'Classroom Lecture')}", title_style))
        story.append(Spacer(1, 4))
        story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#2563eb"), spaceAfter=12))

        story.append(Paragraph("Executive Short Summary", h1))
        story.append(Paragraph(summaries.get("short_summary", "Summary not available."), body))

        story.append(Paragraph("Complete Lecture Summary", h1))
        story.append(Paragraph(summaries.get("complete_summary", "Full summary not available."), body))

        story.append(Paragraph("Topic-wise Summary", h1))
        for tw in summaries.get("topic_wise_summary", []):
            story.append(Paragraph(f"<b>{tw.get('topic', '')}</b>: {tw.get('summary', '')}", bullet))

        doc.build(story)
        return str(filepath)

    # -------------------------------------------------------------------------
    # 5. Quick Revision Sheet PDF
    # -------------------------------------------------------------------------
    def export_revision_pdf(self, job_data: Dict[str, Any]) -> str:
        job_id = job_data.get("job_id", "job")
        filepath = self.output_dir / f"revision_sheet_{job_id}.pdf"

        doc = SimpleDocTemplate(str(filepath), pagesize=letter, rightMargin=45, leftMargin=45, topMargin=45, bottomMargin=45)
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle("T", parent=styles["Title"], fontSize=20, leading=24, textColor=colors.HexColor("#0f172a"), alignment=0)
        h1 = ParagraphStyle("H", parent=styles["Heading1"], fontSize=13, leading=17, textColor=colors.HexColor("#1e40af"), spaceBefore=12, spaceAfter=4)
        bullet = ParagraphStyle("Bu", parent=styles["Normal"], fontSize=9.5, leading=13.5, textColor=colors.HexColor("#1e293b"), leftIndent=15, spaceAfter=4)
        body = ParagraphStyle("B", parent=styles["Normal"], fontSize=9.5, leading=13.5, textColor=colors.HexColor("#1e293b"), spaceAfter=4)

        summaries = job_data.get("summaries", {})
        notes = job_data.get("notes", {})
        story = []

        story.append(Paragraph(f"⚡ Quick Revision Sheet: {notes.get('lecture_title', 'Classroom Lecture')}", title_style))
        story.append(Spacer(1, 4))
        story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#f59e0b"), spaceAfter=12))

        story.append(Paragraph("Rapid Revision Points", h1))
        for rev in summaries.get("quick_revision_sheet", []):
            story.append(Paragraph(f"• {rev}", bullet))

        story.append(Paragraph("Key Definitions to Remember", h1))
        for d in notes.get("important_definitions", []):
            story.append(Paragraph(f"<b>{d.get('term', '')}</b>: {d.get('definition', '')}", bullet))

        forms = notes.get("formulas_and_equations", [])
        if forms:
            story.append(Paragraph("Essential Formulas", h1))
            for f in forms:
                story.append(Paragraph(f"<b>{f.get('name', '')}</b>: <code>{f.get('equation', '')}</code>", bullet))

        story.append(Paragraph("High-Yield Exam Questions", h1))
        for idx, qa in enumerate(notes.get("important_qa", [])[:5], 1):
            story.append(Paragraph(f"<b>Q{idx}: {qa.get('question', '')}</b>", h1))
            story.append(Paragraph(f"A: {qa.get('answer', '')}", body))

        doc.build(story)
        return str(filepath)


lecture_exporter = LectureNotesExporter()

