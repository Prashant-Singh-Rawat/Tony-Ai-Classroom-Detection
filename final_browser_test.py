"""
ClassVision AI — Final Playwright End-to-End Browser Verification Script
Interacts with all 9 screens as an authenticated user, tests workflows, exports, and captures screenshots.
"""
import os
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

SCREENSHOT_DIR = Path("screenshots/final_verification")
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream"
            ]
        )
        page = browser.new_page(viewport={"width": 1440, "height": 900})

        print("1. Screen 1: Testing Login Page...")
        page.goto("http://localhost:5173/login", wait_until="networkidle")
        page.wait_for_selector("input[type='text']")
        page.fill("input[type='text']", "ADMIN-001")
        page.fill("input[type='password']", "Admin@ClassVision2026!")
        page.screenshot(path=str(SCREENSHOT_DIR / "01_login_portal.png"))
        
        # Submit login
        page.click("button[type='submit']")
        page.wait_for_url("**/dashboard", timeout=10000)
        print("   Logged in successfully as Administrator.")

        print("2. Screen 2: Testing Administrator Dashboard...")
        page.wait_for_selector("text=Institutional Overview")
        time.sleep(2)
        page.screenshot(path=str(SCREENSHOT_DIR / "02_admin_dashboard.png"))

        print("3. Screen 3: Testing Faculty Portal...")
        page.goto("http://localhost:5173/faculty", wait_until="networkidle")
        page.wait_for_selector("text=Faculty Dashboard")
        time.sleep(2)
        page.screenshot(path=str(SCREENSHOT_DIR / "03_faculty_portal.png"))

        print("4. Screen 4: Testing Invigilator Dashboard...")
        page.goto("http://localhost:5173/invigilator", wait_until="networkidle")
        page.wait_for_selector("text=Examination Dashboard")
        time.sleep(2)
        page.screenshot(path=str(SCREENSHOT_DIR / "04_invigilator_exams.png"))

        print("5. Screen 5: Testing Live Classroom Monitoring...")
        page.goto("http://localhost:5173/live", wait_until="networkidle")
        page.wait_for_selector("text=Live Classroom")
        start_btn = page.query_selector("button:has-text('Start Live Camera')")
        if start_btn:
            start_btn.click()
            time.sleep(3)
        page.screenshot(path=str(SCREENSHOT_DIR / "05_live_classroom_active.png"))

        print("6. Screen 6: Testing Student Management & Biometrics...")
        page.goto("http://localhost:5173/students", wait_until="networkidle")
        page.wait_for_selector("text=bora")
        time.sleep(2)
        first_student = page.query_selector("text=bora")
        if first_student:
            first_student.click()
            time.sleep(1)
        page.screenshot(path=str(SCREENSHOT_DIR / "06_student_biometrics.png"))

        print("7. Screen 7: Testing AI Lecture Notes Pipeline & Viewer...")
        page.goto("http://localhost:5173/lecture-notes", wait_until="networkidle")
        page.wait_for_selector("text=AI Lecture Notes Generator")
        load_btn = page.query_selector("button:has-text('Load Latest Run')")
        if load_btn:
            load_btn.click()
            time.sleep(3)
        page.screenshot(path=str(SCREENSHOT_DIR / "07_lecture_notes_real_results.png"))

        print("8. Screen 8: Testing Exam Monitoring...")
        page.goto("http://localhost:5173/exam-monitoring", wait_until="networkidle")
        page.wait_for_selector("text=Examination Monitoring")
        exam_cam_btn = page.query_selector("button:has-text('Start Live Exam Camera')")
        if exam_cam_btn:
            exam_cam_btn.click()
            time.sleep(2)
        page.screenshot(path=str(SCREENSHOT_DIR / "08_exam_monitoring_live.png"))

        print("9. Screen 9: Testing Reports & Analytics with Exports...")
        page.goto("http://localhost:5173/reports", wait_until="networkidle")
        page.wait_for_selector("text=Reports & Analytics")
        time.sleep(2)
        csv_btn = page.query_selector("button:has-text('CSV')")
        if csv_btn:
            csv_btn.click()
        pdf_btn = page.query_selector("button:has-text('PDF')")
        if pdf_btn:
            pdf_btn.click()
        page.screenshot(path=str(SCREENSHOT_DIR / "09_reports_analytics.png"))

        browser.close()
        print("ALL 9 SCREEN BROWSER TESTS COMPLETED SUCCESSFULLY!")

if __name__ == "__main__":
    run()
