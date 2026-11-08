# test_lecture_notes_ui.py
import os
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

SCREENSHOT_DIR = Path("screenshots/lecture_notes_verification")
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

def run_test():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        print("[1/7] Navigating to http://localhost:5173 ...")
        page.goto("http://localhost:5173", timeout=30000)
        page.wait_for_load_state("networkidle")

        # Check if login page is shown
        btn = page.locator("button:has-text('Sign In')")
        if btn.is_visible():
            print("Logging in as Administrator...")
            btn.click()
            page.wait_for_load_state("networkidle")
            time.sleep(1)

        print("[2/7] Navigating to Lecture Notes page...")
        page.click("text=Lecture Notes")
        page.wait_for_load_state("networkidle")
        time.sleep(2)

        # Ensure page header is visible
        assert page.locator("text=AI Lecture Notes Generator").first.is_visible(), "Header not found"
        print("  ✓ Header 'AI Lecture Notes Generator' verified.")

        # Take main view screenshot (Screen 7 layout)
        page.screenshot(path=str(SCREENSHOT_DIR / "01_lecture_notes_screen7_overview.png"), full_page=False)
        print("  ✓ Captured 01_lecture_notes_screen7_overview.png")

        # Verify 3-column components
        assert page.locator("text=Generated Output").first.is_visible(), "Generated Output column missing"
        assert page.locator("text=Lecture Details").first.is_visible(), "Lecture Details column missing"
        assert page.locator("text=Download PDF").first.is_visible(), "Download PDF button missing"
        assert page.locator("text=Download DOCX").first.is_visible(), "Download DOCX button missing"
        assert page.locator("text=Edit Notes").first.is_visible(), "Edit Notes button missing"
        print("  ✓ Screen 7 3-column layout & action buttons verified.")

        # Tab 1: Detailed Notes (12 sections)
        print("[3/7] Testing Detailed Notes tab...")
        page.click("text=Detailed Notes (12 Sections)")
        time.sleep(1)
        assert page.locator("text=Section 1: Lecture Information").is_visible(), "Section 1 missing"
        assert page.locator("text=Section 2: Learning Objectives").is_visible(), "Section 2 missing"
        assert page.locator("text=Section 3: Comprehensive Chapters").is_visible(), "Section 3 missing"
        page.screenshot(path=str(SCREENSHOT_DIR / "02_detailed_notes_tab.png"), full_page=False)
        print("  ✓ Detailed Notes verified & captured.")

        # Tab 2: Full Transcript
        print("[4/7] Testing Full Transcript tab...")
        page.click("text=Full Transcript & Video Sync")
        time.sleep(1)
        assert page.locator("text=Synchronized Faster-Whisper Speech Transcript").is_visible(), "Transcript title missing"
        # Test timestamp pill click
        first_pill = page.locator("button:has-text('00:')").first
        if first_pill.is_visible():
            first_pill.click()
            print("  ✓ Clicked timestamp seek pill.")
        page.screenshot(path=str(SCREENSHOT_DIR / "03_full_transcript_tab.png"), full_page=False)
        print("  ✓ Transcript tab verified & captured.")

        # Tab 3: Extracted Board/Slide OCR
        print("[5/7] Testing Extracted Board/Slide OCR tab...")
        page.click("text=Extracted Board/Slide OCR")
        time.sleep(1)
        assert page.locator("text=Extracted Blackboard & Slide OCR Content").is_visible(), "OCR title missing"
        page.screenshot(path=str(SCREENSHOT_DIR / "04_extracted_board_ocr_tab.png"), full_page=False)
        print("  ✓ Extracted Board OCR verified & captured.")

        # Tab 4: Important Formulas
        print("[6/7] Testing Important Formulas & Worked Models tab...")
        page.click("text=Important Formulas & Worked Models")
        time.sleep(1)
        assert page.locator("text=Section 5: Mathematical Formulas & Formalisms").is_visible(), "Formulas title missing"
        page.screenshot(path=str(SCREENSHOT_DIR / "05_important_formulas_tab.png"), full_page=False)
        print("  ✓ Important Formulas verified & captured.")

        # Tab 5: Examination Questions
        print("[7/7] Testing Examination Questions & Quick Revision tabs...")
        page.click("text=Examination Questions & Rubrics")
        time.sleep(1)
        assert page.locator("text=Section 11: Examination Preparation Question Bank").is_visible(), "Questions title missing"
        page.screenshot(path=str(SCREENSHOT_DIR / "06_examination_questions_tab.png"), full_page=False)

        page.click("text=Quick Revision & Mastery Checklist")
        time.sleep(1)
        assert page.locator("text=Section 12: Quick Revision Cheat-Sheet").is_visible(), "Revision title missing"
        page.screenshot(path=str(SCREENSHOT_DIR / "07_quick_revision_tab.png"), full_page=False)

        # Test Edit Notes Modal
        print("Testing Edit Notes modal...")
        page.click("text=Edit Notes")
        time.sleep(1)
        assert page.locator("text=Edit Complete Lecture Notes (Markdown)").is_visible(), "Modal title missing"
        page.screenshot(path=str(SCREENSHOT_DIR / "08_edit_notes_modal.png"), full_page=False)
        page.click("text=Cancel")
        time.sleep(0.5)

        print("\nAll 7 test phases passed with 100% success!")
        browser.close()

if __name__ == "__main__":
    run_test()
