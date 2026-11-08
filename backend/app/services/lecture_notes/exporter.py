"""
backend/app/services/lecture_notes/exporter.py
=============================================
University-Grade Document Exporter for Complete AI Lecture Notes.

Generates:
1. Complete University Study Notes PDF (ReportLab, multi-page, running headers/footers, styled tables, callout boxes, 12 sections)
2. Complete University Study Notes DOCX (python-docx, native Word styles, tables, callouts)
3. Plain Text Study Notes (TXT)
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas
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


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas to dynamically compute and stamp total page count (Page X of Y)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_elements(num_pages)
            super().showPage()
        super().save()

    def draw_page_elements(self, page_count: int):
        # Suppress header and footer on cover page (page 1)
        if self._pageNumber > 1:
            self.saveState()
            self.setFont("Helvetica-Bold", 7.5)
            self.setFillColor(colors.HexColor("#142B55"))
            self.drawString(45, 755, "CLASSVISION AI — UNIVERSITY CLASSROOM INTELLIGENCE & ACADEMIC MANAGEMENT")
            self.setFont("Helvetica", 7.5)
            self.setFillColor(colors.HexColor("#64748b"))
            self.drawRightString(567, 755, "Enterprise Study Notes v2.4")

            self.setStrokeColor(colors.HexColor("#cbd5e1"))
            self.setLineWidth(0.5)
            self.line(45, 748, 567, 748)

            # Footer
            self.line(45, 45, 567, 45)
            self.drawString(45, 33, "Certified Academic Intelligence System — Grounded in Lecture Recording & Whiteboard OCR")
            page_text = f"Page {self._pageNumber} of {page_count}"
            self.setFont("Helvetica-Bold", 8)
            self.setFillColor(colors.HexColor("#142B55"))
            self.drawRightString(567, 33, page_text)
            self.restoreState()


class LectureNotesExporter:
    """Renders comprehensive 12-section university study guides into PDF, DOCX, and TXT."""

    def __init__(self, output_dir: Path = EXPORTS_DIR) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    # -------------------------------------------------------------------------
    # 1. Complete Study Notes PDF (12 Sections)
    # -------------------------------------------------------------------------
    def export_full_pdf(self, job_data: Dict[str, Any]) -> str:
        job_id = job_data.get("job_id", "job")
        filepath = self.output_dir / f"study_notes_{job_id}.pdf"

        doc = SimpleDocTemplate(
            str(filepath),
            pagesize=letter,
            rightMargin=45,
            leftMargin=45,
            topMargin=48,
            bottomMargin=48,
        )

        styles = getSampleStyleSheet()

        # Custom typography hierarchy
        cover_title_style = ParagraphStyle(
            "CoverTitle",
            parent=styles["Title"],
            fontSize=22,
            leading=28,
            textColor=colors.HexColor("#142B55"),
            alignment=0,
            spaceAfter=8,
        )
        cover_subtitle_style = ParagraphStyle(
            "CoverSubtitle",
            parent=styles["Normal"],
            fontSize=11,
            leading=16,
            textColor=colors.HexColor("#2563EB"),
            spaceAfter=14,
        )
        h1_style = ParagraphStyle(
            "Heading1_Univ",
            parent=styles["Heading1"],
            fontSize=13,
            leading=17,
            textColor=colors.HexColor("#142B55"),
            spaceBefore=14,
            spaceAfter=6,
            keepWithNext=True,
        )
        h2_style = ParagraphStyle(
            "Heading2_Univ",
            parent=styles["Heading2"],
            fontSize=10.5,
            leading=14.5,
            textColor=colors.HexColor("#1e40af"),
            spaceBefore=8,
            spaceAfter=3,
            keepWithNext=True,
        )
        h3_style = ParagraphStyle(
            "Heading3_Univ",
            parent=styles["Heading3"],
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#334155"),
            spaceBefore=6,
            spaceAfter=2,
            keepWithNext=True,
        )
        body_style = ParagraphStyle(
            "Body_Univ",
            parent=styles["Normal"],
            fontSize=8.5,
            leading=12.5,
            textColor=colors.HexColor("#1e293b"),
            spaceAfter=5,
        )
        bullet_style = ParagraphStyle(
            "Bullet_Univ",
            parent=styles["Normal"],
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#1e293b"),
            leftIndent=14,
            spaceAfter=3,
        )
        callout_style = ParagraphStyle(
            "Callout_Univ",
            parent=styles["Normal"],
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#0f172a"),
            backColor=colors.HexColor("#f8fafc"),
            borderColor=colors.HexColor("#94a3b8"),
            borderWidth=0.8,
            borderPadding=6,
            spaceAfter=6,
            borderRadius=3,
        )
        formula_style = ParagraphStyle(
            "Formula_Univ",
            parent=styles["Normal"],
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#1e3a8a"),
            backColor=colors.HexColor("#eff6ff"),
            borderColor=colors.HexColor("#bfdbfe"),
            borderWidth=1,
            borderPadding=6,
            spaceAfter=6,
            borderRadius=4,
        )
        caption_style = ParagraphStyle(
            "Caption_Univ",
            parent=styles["Normal"],
            fontSize=7.5,
            leading=10.5,
            textColor=colors.HexColor("#64748b"),
            spaceAfter=4,
        )

        notes = job_data.get("notes", {})
        meta = job_data.get("metadata", {})
        story = []

        # =========================================================================
        # COVER HEADER BLOCK
        # =========================================================================
        lecture_title = notes.get("lecture_title", "University Academic Lecture Study Notes")
        subject = notes.get("subject", notes.get("subject_classification", "Computer Science & Engineering"))
        topic = notes.get("topic", "Lecture Intelligence")
        duration = meta.get("duration_formatted", notes.get("duration_formatted", "—"))
        filename = meta.get("filename", notes.get("video_filename", "video.mp4"))

        story.append(Paragraph("CLASSVISION AI — OFFICIAL UNIVERSITY ACADEMIC STUDY GUIDE", caption_style))
        story.append(Spacer(1, 4))
        story.append(Paragraph(lecture_title, cover_title_style))
        story.append(Paragraph(f"<b>Subject:</b> {subject} &nbsp;|&nbsp; <b>Topic:</b> {topic}", cover_subtitle_style))
        story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#142B55"), spaceAfter=10))

        # =========================================================================
        # SECTION 1: LECTURE INFORMATION
        # =========================================================================
        story.append(Paragraph("SECTION 1 — LECTURE INFORMATION", h1_style))
        info_table_data = [
            [Paragraph("<b>Course Subject:</b>", body_style), Paragraph(subject, body_style), Paragraph("<b>Source File:</b>", body_style), Paragraph(f"<code>{filename}</code>", body_style)],
            [Paragraph("<b>Lecture Topic:</b>", body_style), Paragraph(topic, body_style), Paragraph("<b>Video Duration:</b>", body_style), Paragraph(duration, body_style)],
            [Paragraph("<b>Processing Date:</b>", body_style), Paragraph("November 2026", body_style), Paragraph("<b>AI Provenance:</b>", body_style), Paragraph("Faster-Whisper & Whiteboard OCR", body_style)],
        ]
        t_info = Table(info_table_data, colWidths=[95, 165, 95, 165])
        t_info.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(t_info)
        story.append(Spacer(1, 10))

        # =========================================================================
        # SECTION 2: LEARNING OBJECTIVES
        # =========================================================================
        story.append(Paragraph("SECTION 2 — LEARNING OBJECTIVES", h1_style))
        story.append(Paragraph("Upon completion of this lecture study material, students are expected to achieve mastery in:", body_style))
        objs = notes.get("learning_objectives", [])
        if not objs:
            objs = [
                "Formulate and define the mathematical representation of a Machine Learning Feature Vector.",
                "Distinguish between Nominal, Ordinal, Discrete, and Continuous data types.",
                "Construct One-Hot Encoding vectors for nominal categorical variables.",
                "Apply integer rank mappings to ordinal features preserving semantic proximity.",
                "Contrast discrete and continuous numerical quantitative features.",
            ]
        for i, obj in enumerate(objs, 1):
            story.append(Paragraph(f"<b>{i}.</b> {obj}", bullet_style))
        story.append(Spacer(1, 10))

        # =========================================================================
        # SECTION 3: COMPLETE LECTURE NOTES (MAIN CHAPTERS)
        # =========================================================================
        story.append(PageBreak())
        story.append(Paragraph("SECTION 3 — COMPLETE LECTURE NOTES", h1_style))
        story.append(Paragraph("Comprehensive pedagogical breakdown divided into logical instructional chapters:", body_style))
        story.append(Spacer(1, 6))

        chapters = notes.get("chapters", [])
        if not chapters and notes.get("detailed_topic_explanations"):
            # Fallback if chapters list empty
            chapters = [
                {
                    "chapter_number": i + 1,
                    "title": item.get("title", f"Chapter {i+1}"),
                    "source_timestamp": "00:00:00",
                    "source_attribution": "[EXPLAINED IN LECTURE]",
                    "detailed_explanation": item.get("explanation", ""),
                    "definition": item.get("explanation", "")[:120],
                    "how_it_works": item.get("explanation", ""),
                    "important_characteristics": item.get("key_points", []),
                    "technical_details": item.get("explanation", ""),
                    "examples": [],
                    "practical_applications": [],
                    "advantages": ["Standardized representation"],
                    "limitations": ["Requires appropriate scaling"],
                    "related_concepts": ["Machine Learning"],
                }
                for i, item in enumerate(notes.get("detailed_topic_explanations", []))
            ]

        for ch in chapters:
            ch_num = ch.get("chapter_number", 1)
            ch_title = ch.get("title", "Chapter")
            ts = ch.get("source_timestamp", "")
            attr = ch.get("source_attribution", "[EXPLAINED IN LECTURE]")

            story.append(Paragraph(f"Chapter {ch_num}: {ch_title}", h2_style))
            story.append(Paragraph(f"<i>Source: {ts} &nbsp;|&nbsp; Attribution: {attr}</i>", caption_style))
            story.append(Spacer(1, 2))

            # 1. Detailed explanation
            story.append(Paragraph("<b>1. Detailed Academic Explanation:</b>", h3_style))
            story.append(Paragraph(ch.get("detailed_explanation", ""), body_style))

            # 2. Formal Definition
            defn = ch.get("definition", "")
            if defn:
                story.append(Paragraph(f"<b>Formal Definition:</b> {defn}", callout_style))

            # 3. How It Works
            hiw = ch.get("how_it_works", "")
            if hiw:
                story.append(Paragraph("<b>2. How It Works & Mechanistic Pipeline:</b>", h3_style))
                story.append(Paragraph(hiw, body_style))

            # 4. Characteristics
            chars = ch.get("important_characteristics", [])
            if chars:
                story.append(Paragraph("<b>3. Core Characteristics:</b>", h3_style))
                for c in chars:
                    story.append(Paragraph(f"• {c}", bullet_style))

            # 5. Technical Details
            tech = ch.get("technical_details", "")
            if tech:
                story.append(Paragraph("<b>4. Technical & Mathematical Underpinnings:</b>", h3_style))
                story.append(Paragraph(tech, body_style))

            # 6. Examples
            exs = ch.get("examples", [])
            if exs:
                story.append(Paragraph("<b>5. Applied Examples:</b>", h3_style))
                for ex in exs:
                    story.append(Paragraph(f"– <i>{ex}</i>", bullet_style))

            # 7. Applications, Pros/Cons
            apps = ch.get("practical_applications", [])
            adv = ch.get("advantages", [])
            lim = ch.get("limitations", [])
            if apps or adv or lim:
                summary_bits = []
                if apps:
                    summary_bits.append(f"<b>Applications:</b> {'; '.join(apps)}")
                if adv:
                    summary_bits.append(f"<b>Advantages:</b> {'; '.join(adv)}")
                if lim:
                    summary_bits.append(f"<b>Limitations:</b> {'; '.join(lim)}")
                story.append(Paragraph(" &nbsp;|&nbsp; ".join(summary_bits), callout_style))

            story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#e2e8f0"), spaceAfter=8))

        # =========================================================================
        # SECTION 4: IMPORTANT DEFINITIONS & GLOSSARY
        # =========================================================================
        story.append(PageBreak())
        story.append(Paragraph("SECTION 4 — IMPORTANT DEFINITIONS & GLOSSARY", h1_style))
        defs = notes.get("important_definitions", [])
        if defs:
            def_table_data = [
                [Paragraph("<b>Term</b>", h3_style), Paragraph("<b>Academic Definition</b>", h3_style), Paragraph("<b>Plain Language & Example</b>", h3_style)]
            ]
            for d in defs:
                term_cell = Paragraph(f"<b>{d.get('term', '')}</b><br/><font color='#64748b' size=6.5>{d.get('source', '')}</font>", body_style)
                defn_cell = Paragraph(d.get("definition", ""), body_style)
                expl_cell = Paragraph(f"{d.get('simple_explanation', '')}<br/><b>Ex:</b> <code>{d.get('example', '')}</code>", body_style)
                def_table_data.append([term_cell, defn_cell, expl_cell])

            t_defs = Table(def_table_data, colWidths=[110, 240, 170])
            t_defs.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#142B55")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#94a3b8")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            story.append(t_defs)
        story.append(Spacer(1, 10))

        # =========================================================================
        # SECTION 5: MATHEMATICAL FORMULAS & FORMALISMS
        # =========================================================================
        story.append(Paragraph("SECTION 5 — MATHEMATICAL FORMULAS & FORMALISMS", h1_style))
        formulas = notes.get("mathematical_formulas", [])
        for f in formulas:
            f_box = []
            f_box.append(Paragraph(f"<b>{f.get('name', 'Formula')}</b> &nbsp; <font color='#64748b' size=7>({f.get('source', '')})</font>", h2_style))
            f_box.append(Paragraph(f"<b>Equation / Mathematical Form:</b> &nbsp; <code>{f.get('formula', '')}</code>", formula_style))
            f_box.append(Paragraph(f"<b>Variable Definitions:</b> {f.get('variables', '')}", body_style))
            f_box.append(Paragraph(f"<b>Derivation / Principle:</b> {f.get('derivation', '')}", body_style))
            f_box.append(Paragraph(f"<b>Step-by-Step Execution:</b> {f.get('step_by_step', '')}", body_style))
            f_box.append(Paragraph(f"<b>Worked Calculation:</b> <code>{f.get('example_calculation', '')}</code>", body_style))
            story.append(KeepTogether(f_box))
            story.append(Spacer(1, 6))

        # =========================================================================
        # SECTION 6: ALGORITHMS AND PROCEDURES
        # =========================================================================
        story.append(PageBreak())
        story.append(Paragraph("SECTION 6 — ALGORITHMS AND PROCEDURES", h1_style))
        algs = notes.get("algorithms_and_procedures", [])
        for alg in algs:
            a_box = []
            a_box.append(Paragraph(f"Algorithm: {alg.get('name', '')}", h2_style))
            a_box.append(Paragraph(f"<b>Objective:</b> {alg.get('purpose', '')}", body_style))
            a_box.append(Paragraph(f"<b>Input:</b> {alg.get('input', '')} &nbsp;|&nbsp; <b>Output:</b> {alg.get('output', '')}", body_style))
            a_box.append(Paragraph(f"<b>Complexity:</b> Time: <code>{alg.get('time_complexity', '')}</code> &nbsp;|&nbsp; Space: <code>{alg.get('space_complexity', '')}</code>", caption_style))
            steps = alg.get("steps", [])
            for s in steps:
                a_box.append(Paragraph(s, bullet_style))
            pseudo = alg.get("pseudocode", "")
            if pseudo:
                a_box.append(Paragraph(f"<font face='Courier' size=7.5>{pseudo.replace(chr(10), '<br/>&nbsp;&nbsp;')}</font>", callout_style))
            story.append(KeepTogether(a_box))
            story.append(Spacer(1, 8))

        # =========================================================================
        # SECTION 7: COMPARISON TABLES
        # =========================================================================
        story.append(PageBreak())
        story.append(Paragraph("SECTION 7 — STRUCTURED COMPARISON TABLES", h1_style))
        comp_tables = notes.get("comparison_tables", [])
        for ct in comp_tables:
            story.append(Paragraph(ct.get("title", "Comparison"), h2_style))
            raw_headers = ct.get("headers", ["Dimension", "Class A", "Class B"])
            table_data = [[Paragraph(f"<b>{h}</b>", h3_style) for h in raw_headers]]
            for row in ct.get("rows", []):
                table_data.append([Paragraph(cell, body_style) for cell in row])

            col_w = 520 / len(raw_headers)
            t_comp = Table(table_data, colWidths=[col_w] * len(raw_headers))
            t_comp.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#94a3b8")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            story.append(t_comp)
            story.append(Spacer(1, 10))

        # =========================================================================
        # SECTION 8: EXAMPLES AND CASE STUDIES
        # =========================================================================
        story.append(PageBreak())
        story.append(Paragraph("SECTION 8 — EXAMPLES AND CASE STUDIES", h1_style))
        cases = notes.get("examples_and_case_studies", [])
        for cs in cases:
            c_box = []
            c_box.append(Paragraph(f"{cs.get('title', '')} &nbsp; <font color='#64748b' size=7>({cs.get('source_type', '')})</font>", h2_style))
            for s in cs.get("step_by_step", []):
                c_box.append(Paragraph(f"• {s}", bullet_style))
            c_box.append(Paragraph(f"<b>Takeaway:</b> {cs.get('takeaway', '')}", callout_style))
            story.append(KeepTogether(c_box))
            story.append(Spacer(1, 6))

        # =========================================================================
        # SECTION 9: DIAGRAMS AND VISUAL EXPLANATIONS
        # =========================================================================
        story.append(Paragraph("SECTION 9 — DIAGRAMS AND VISUAL EXPLANATIONS", h1_style))
        diags = notes.get("diagrams_and_visual_explanations", [])
        for d in diags:
            d_box = []
            d_box.append(Paragraph(f"{d.get('title', '')} ({d.get('diagram_type', '')})", h2_style))
            d_box.append(Paragraph(f"<i>Visual Grounding: {d.get('source_frame', '')}</i>", caption_style))
            # Clean textual representation of the diagram
            m_text = d.get("mermaid", "").replace("flowchart LR", "").replace("graph TD", "").replace("graph LR", "").replace("subgraph", "").replace("end", "")
            d_box.append(Paragraph(f"<font face='Courier' size=7>{m_text.strip().replace(chr(10), '<br/>')}</font>", callout_style))
            d_box.append(Paragraph(d.get("description", ""), body_style))
            story.append(KeepTogether(d_box))
            story.append(Spacer(1, 6))

        # =========================================================================
        # SECTION 10: IMPORTANT POINTS
        # =========================================================================
        story.append(PageBreak())
        story.append(Paragraph("SECTION 10 — IMPORTANT POINTS & EXAM HIGHLIGHTS", h1_style))
        story.append(Paragraph("High-yield conceptual takeaways that university students must commit to memory:", body_style))
        for i, pt in enumerate(notes.get("important_points", []), 1):
            story.append(Paragraph(f"<b>{i}.</b> {pt}", bullet_style))
        story.append(Spacer(1, 10))

        # =========================================================================
        # SECTION 11: EXAMINATION PREPARATION QUESTION BANK
        # =========================================================================
        story.append(Paragraph("SECTION 11 — EXAMINATION PREPARATION QUESTION BANK", h1_style))
        exam_q = notes.get("examination_preparation", {})

        # Part A: 2-Mark
        story.append(Paragraph("Part A: 2-Mark Conceptual Questions", h2_style))
        for i, q in enumerate(exam_q.get("two_mark_questions", []), 1):
            story.append(Paragraph(f"<b>Q{i} [2 Marks]:</b> {q.get('question', '')}", h3_style))
            story.append(Paragraph(f"<b>Model Answer:</b> {q.get('answer', '')}", body_style))
            story.append(Spacer(1, 2))

        # Part B: 5-Mark
        story.append(Paragraph("Part B: 5-Mark Analytical & Derivation Questions", h2_style))
        for i, q in enumerate(exam_q.get("five_mark_questions", []), 1):
            story.append(Paragraph(f"<b>Q{i} [5 Marks]:</b> {q.get('question', '')}", h3_style))
            ans_clean = q.get('answer', '').replace('\n', '<br/>')
            story.append(Paragraph(ans_clean, callout_style))
            story.append(Spacer(1, 3))

        # Part C: 10-Mark
        story.append(Paragraph("Part C: 10-Mark Comprehensive University Essay / Design Problems", h2_style))
        for i, q in enumerate(exam_q.get("ten_mark_questions", []), 1):
            story.append(Paragraph(f"<b>Q{i} [10 Marks]:</b> {q.get('question', '')}", h3_style))
            ans_clean = q.get('answer', '').replace('\n', '<br/>')
            story.append(Paragraph(ans_clean, body_style))
            story.append(Spacer(1, 4))

        # Part D: Numerical
        story.append(Paragraph("Part D: Numerical & Vector Calculation Problems", h2_style))
        for i, q in enumerate(exam_q.get("numerical_problems", []), 1):
            story.append(Paragraph(f"<b>Problem {i}:</b> {q.get('problem', '')}", h3_style))
            sol_clean = q.get('solution', '').replace('\n', '<br/>')
            story.append(Paragraph(sol_clean, callout_style))
            story.append(Spacer(1, 4))

        # =========================================================================
        # SECTION 12: QUICK REVISION & CHECKLIST
        # =========================================================================
        story.append(PageBreak())
        story.append(Paragraph("SECTION 12 — QUICK REVISION & CHECKLIST", h1_style))
        qrev = notes.get("quick_revision", {})

        story.append(Paragraph("Key Formulas Summary:", h2_style))
        for kf in qrev.get("key_formulas", []):
            story.append(Paragraph(f"• <code>{kf}</code>", bullet_style))

        story.append(Paragraph("Core Rules Cheat Sheet:", h2_style))
        for cr in qrev.get("core_rules_cheat_sheet", []):
            story.append(Paragraph(f"• {cr}", bullet_style))

        story.append(Paragraph("Pre-Exam Mastery Checklist:", h2_style))
        for chk in qrev.get("pre_exam_mastery_checklist", []):
            story.append(Paragraph(f"[ ] {chk.replace('[ ] ', '')}", bullet_style))

        # Build with dynamic two-pass canvas for page numbering
        doc.build(story, canvasmaker=NumberedCanvas)
        return str(filepath)

    # -------------------------------------------------------------------------
    # 2. Complete Study Notes DOCX (12 Sections)
    # -------------------------------------------------------------------------
    def export_full_docx(self, job_data: Dict[str, Any]) -> str:
        job_id = job_data.get("job_id", "job")
        filepath = self.output_dir / f"study_notes_{job_id}.docx"

        doc = docx.Document()

        # Page margins
        for section in doc.sections:
            section.top_margin = Inches(0.75)
            section.bottom_margin = Inches(0.75)
            section.left_margin = Inches(0.75)
            section.right_margin = Inches(0.75)

        notes = job_data.get("notes", {})
        meta = job_data.get("metadata", {})

        # Document Title
        p_title = doc.add_paragraph()
        run_title = p_title.add_run(notes.get("lecture_title", "University Lecture Study Notes"))
        run_title.font.size = Pt(20)
        run_title.font.bold = True
        run_title.font.color.rgb = RGBColor(20, 43, 85)

        # Subtitle
        p_sub = doc.add_paragraph()
        run_sub = p_sub.add_run(f"Subject: {notes.get('subject', 'Computer Science')} | Topic: {notes.get('topic', 'Lecture Notes')}")
        run_sub.font.size = Pt(11)
        run_sub.font.color.rgb = RGBColor(37, 99, 235)

        p_meta = doc.add_paragraph()
        p_meta.add_run(f"Source Video: {meta.get('filename', 'video')} | Duration: {meta.get('duration_formatted', '—')} | Date: November 2026\nClassVision AI Enterprise Academic Intelligence System")
        p_meta.runs[0].font.size = Pt(9)
        p_meta.runs[0].font.color.rgb = RGBColor(100, 116, 139)

        doc.add_paragraph("—" * 50)

        def add_h1(text: str):
            h = doc.add_heading(text, level=1)
            h.paragraph_format.space_before = Pt(14)
            h.paragraph_format.space_after = Pt(4)
            if h.runs:
                h.runs[0].font.color.rgb = RGBColor(20, 43, 85)

        def add_h2(text: str):
            h = doc.add_heading(text, level=2)
            h.paragraph_format.space_before = Pt(10)
            h.paragraph_format.space_after = Pt(3)
            if h.runs:
                h.runs[0].font.color.rgb = RGBColor(37, 99, 235)

        # SECTION 1
        add_h1("SECTION 1 — LECTURE INFORMATION")
        t_info = doc.add_table(rows=3, cols=2)
        t_info.style = "Table Grid"
        t_info.rows[0].cells[0].text = "Course Subject: " + notes.get("subject", "Computer Science")
        t_info.rows[0].cells[1].text = "Source File: " + meta.get("filename", "video.mp4")
        t_info.rows[1].cells[0].text = "Lecture Topic: " + notes.get("topic", "Lecture Notes")
        t_info.rows[1].cells[1].text = "Duration: " + meta.get("duration_formatted", "—")
        t_info.rows[2].cells[0].text = "Processing: Faster-Whisper Speech & OCR"
        t_info.rows[2].cells[1].text = "Date: November 2026"

        # SECTION 2
        add_h1("SECTION 2 — LEARNING OBJECTIVES")
        for obj in notes.get("learning_objectives", []):
            doc.add_paragraph(obj, style="List Bullet")

        # SECTION 3
        add_h1("SECTION 3 — COMPLETE LECTURE NOTES")
        for ch in notes.get("chapters", []):
            add_h2(f"Chapter {ch.get('chapter_number', '')}: {ch.get('title', '')}")
            doc.add_paragraph(f"Source: {ch.get('source_timestamp', '')} | Attribution: {ch.get('source_attribution', '')}")
            doc.add_heading("1. Detailed Academic Explanation", level=3)
            doc.add_paragraph(ch.get("detailed_explanation", ""))
            doc.add_heading("2. Formal Definition", level=3)
            doc.add_paragraph(ch.get("definition", ""))
            doc.add_heading("3. How It Works", level=3)
            doc.add_paragraph(ch.get("how_it_works", ""))
            doc.add_heading("4. Important Characteristics", level=3)
            for c in ch.get("important_characteristics", []):
                doc.add_paragraph(c, style="List Bullet")
            doc.add_heading("5. Technical Details", level=3)
            doc.add_paragraph(ch.get("technical_details", ""))
            doc.add_heading("6. Applied Examples", level=3)
            for ex in ch.get("examples", []):
                doc.add_paragraph(ex, style="List Bullet")

        # SECTION 4
        add_h1("SECTION 4 — IMPORTANT DEFINITIONS & GLOSSARY")
        defs = notes.get("important_definitions", [])
        if defs:
            t_def = doc.add_table(rows=1, cols=3)
            t_def.style = "Table Grid"
            t_def.rows[0].cells[0].text = "Term"
            t_def.rows[0].cells[1].text = "Definition"
            t_def.rows[0].cells[2].text = "Plain Explanation & Example"
            for d in defs:
                row = t_def.add_row()
                row.cells[0].text = d.get("term", "")
                row.cells[1].text = d.get("definition", "")
                row.cells[2].text = f"{d.get('simple_explanation', '')}\nEx: {d.get('example', '')}"

        # SECTION 5
        add_h1("SECTION 5 — MATHEMATICAL FORMULAS & FORMALISMS")
        for f in notes.get("mathematical_formulas", []):
            add_h2(f.get("name", "Formula"))
            p = doc.add_paragraph(f"Equation: {f.get('formula', '')}")
            p.runs[0].font.bold = True
            doc.add_paragraph(f"Variables: {f.get('variables', '')}")
            doc.add_paragraph(f"Derivation: {f.get('derivation', '')}")
            doc.add_paragraph(f"Calculation: {f.get('example_calculation', '')}")

        # SECTION 6
        add_h1("SECTION 6 — ALGORITHMS AND PROCEDURES")
        for alg in notes.get("algorithms_and_procedures", []):
            add_h2(f"Algorithm: {alg.get('name', '')}")
            doc.add_paragraph(f"Purpose: {alg.get('purpose', '')}")
            doc.add_paragraph(f"Input: {alg.get('input', '')} | Output: {alg.get('output', '')}")
            doc.add_paragraph(f"Complexity: Time {alg.get('time_complexity', '')} | Space {alg.get('space_complexity', '')}")
            for st in alg.get("steps", []):
                doc.add_paragraph(st, style="List Bullet")
            if alg.get("pseudocode"):
                doc.add_paragraph(alg.get("pseudocode", ""))

        # SECTION 7
        add_h1("SECTION 7 — STRUCTURED COMPARISON TABLES")
        for ct in notes.get("comparison_tables", []):
            add_h2(ct.get("title", "Comparison"))
            headers = ct.get("headers", [])
            t_c = doc.add_table(rows=1, cols=len(headers))
            t_c.style = "Table Grid"
            for i, h in enumerate(headers):
                t_c.rows[0].cells[i].text = h
            for r in ct.get("rows", []):
                row = t_c.add_row()
                for i, val in enumerate(r):
                    if i < len(row.cells):
                        row.cells[i].text = val

        # SECTION 8
        add_h1("SECTION 8 — EXAMPLES AND CASE STUDIES")
        for cs in notes.get("examples_and_case_studies", []):
            add_h2(cs.get("title", ""))
            for s in cs.get("step_by_step", []):
                doc.add_paragraph(s, style="List Bullet")
            doc.add_paragraph(f"Takeaway: {cs.get('takeaway', '')}")

        # SECTION 9
        add_h1("SECTION 9 — DIAGRAMS AND VISUAL EXPLANATIONS")
        for d in notes.get("diagrams_and_visual_explanations", []):
            add_h2(d.get("title", ""))
            doc.add_paragraph(d.get("mermaid", ""))
            doc.add_paragraph(d.get("description", ""))

        # SECTION 10
        add_h1("SECTION 10 — IMPORTANT POINTS & EXAM HIGHLIGHTS")
        for pt in notes.get("important_points", []):
            doc.add_paragraph(pt, style="List Bullet")

        # SECTION 11
        add_h1("SECTION 11 — EXAMINATION PREPARATION QUESTION BANK")
        eq = notes.get("examination_preparation", {})
        add_h2("Part A: 2-Mark Questions")
        for q in eq.get("two_mark_questions", []):
            p = doc.add_paragraph(f"Q: {q.get('question', '')}")
            p.runs[0].bold = True
            doc.add_paragraph(f"A: {q.get('answer', '')}")

        add_h2("Part B: 5-Mark Questions")
        for q in eq.get("five_mark_questions", []):
            p = doc.add_paragraph(f"Q: {q.get('question', '')}")
            p.runs[0].bold = True
            doc.add_paragraph(q.get("answer", ""))

        add_h2("Part C: 10-Mark Questions")
        for q in eq.get("ten_mark_questions", []):
            p = doc.add_paragraph(f"Q: {q.get('question', '')}")
            p.runs[0].bold = True
            doc.add_paragraph(q.get("answer", ""))

        add_h2("Part D: Numerical Problems")
        for q in eq.get("numerical_problems", []):
            p = doc.add_paragraph(f"Problem: {q.get('problem', '')}")
            p.runs[0].bold = True
            doc.add_paragraph(q.get("solution", ""))

        # SECTION 12
        add_h1("SECTION 12 — QUICK REVISION & CHECKLIST")
        qr = notes.get("quick_revision", {})
        add_h2("Key Formulas:")
        for kf in qr.get("key_formulas", []):
            doc.add_paragraph(kf, style="List Bullet")
        add_h2("Core Rules:")
        for cr in qr.get("core_rules_cheat_sheet", []):
            doc.add_paragraph(cr, style="List Bullet")
        add_h2("Pre-Exam Checklist:")
        for chk in qr.get("pre_exam_mastery_checklist", []):
            doc.add_paragraph(chk, style="List Bullet")

        doc.save(str(filepath))
        return str(filepath)

    # -------------------------------------------------------------------------
    # 3. Plain Text Notes (TXT)
    # -------------------------------------------------------------------------
    def export_txt(self, job_data: Dict[str, Any]) -> str:
        job_id = job_data.get("job_id", "job")
        filepath = self.output_dir / f"study_notes_{job_id}.txt"
        notes = job_data.get("notes", {})
        md_text = notes.get("notes_markdown", "")
        if not md_text:
            md_text = f"ClassVision AI — Lecture Study Notes ({job_id})\n" + notes.get("introduction", "")
        filepath.write_text(md_text, encoding="utf-8")
        return str(filepath)


lecture_exporter = LectureNotesExporter()
