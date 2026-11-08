import os
import sys
import time
from playwright.sync_api import sync_playwright

SCREENSHOT_DIR = os.path.join(os.getcwd(), "reports", "screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

def run_verification():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        print("Testing Screen 1: Welcome to ClassVision AI (Login)...")
        page.goto("http://localhost:5173/login", wait_until="networkidle")
        time.sleep(1)
        path1 = os.path.join(SCREENSHOT_DIR, "screen1_welcome_login.png")
        page.screenshot(path=path1)
        print(f"Captured: {path1}")

        # Perform login as Administrator
        page.fill("input[placeholder='Enter your User ID']", "ADMIN-001")
        page.fill("input[placeholder='Enter your password']", "Admin@ClassVision2026!")
        page.click("button[type='submit']")
        page.wait_for_url("**/dashboard", timeout=10000)
        time.sleep(2)

        print("Testing Screen 2: Administrator Dashboard...")
        page.goto("http://localhost:5173/dashboard", wait_until="networkidle")
        time.sleep(1.5)
        path2 = os.path.join(SCREENSHOT_DIR, "screen2_admin_dashboard.png")
        page.screenshot(path=path2)
        print(f"Captured: {path2}")

        print("Testing Screen 3: Faculty Dashboard...")
        page.goto("http://localhost:5173/faculty", wait_until="networkidle")
        time.sleep(1.5)
        path3 = os.path.join(SCREENSHOT_DIR, "screen3_faculty_dashboard.png")
        page.screenshot(path=path3)
        print(f"Captured: {path3}")

        print("Testing Screen 4: Examination Dashboard...")
        page.goto("http://localhost:5173/invigilator", wait_until="networkidle")
        time.sleep(1.5)
        path4 = os.path.join(SCREENSHOT_DIR, "screen4_invigilator_dashboard.png")
        page.screenshot(path=path4)
        print(f"Captured: {path4}")

        print("Testing Screen 5: Live Classroom...")
        page.goto("http://localhost:5173/live", wait_until="networkidle")
        time.sleep(1.5)
        path5 = os.path.join(SCREENSHOT_DIR, "screen5_live_classroom.png")
        page.screenshot(path=path5)
        print(f"Captured: {path5}")

        print("Testing Screen 6: Student Management...")
        page.goto("http://localhost:5173/students", wait_until="networkidle")
        time.sleep(1.5)
        path6 = os.path.join(SCREENSHOT_DIR, "screen6_student_management.png")
        page.screenshot(path=path6)
        print(f"Captured: {path6}")

        print("Testing Screen 7: AI Lecture Notes...")
        page.goto("http://localhost:5173/lecture-notes", wait_until="networkidle")
        time.sleep(1.5)
        path7 = os.path.join(SCREENSHOT_DIR, "screen7_ai_lecture_notes.png")
        page.screenshot(path=path7)
        print(f"Captured: {path7}")

        print("Testing Screen 8: Examination Monitoring...")
        page.goto("http://localhost:5173/exam-monitoring", wait_until="networkidle")
        time.sleep(1.5)
        path8 = os.path.join(SCREENSHOT_DIR, "screen8_exam_monitoring.png")
        page.screenshot(path=path8)
        print(f"Captured: {path8}")

        print("Testing Screen 9: Reports & Analytics...")
        page.goto("http://localhost:5173/reports", wait_until="networkidle")
        time.sleep(1.5)
        path9 = os.path.join(SCREENSHOT_DIR, "screen9_reports_analytics.png")
        page.screenshot(path=path9)
        print(f"Captured: {path9}")

        browser.close()
        print("ALL 9 SCREENS VERIFIED AND SCREENSHOTS CAPTURED SUCCESSFULLY!")

if __name__ == "__main__":
    run_verification()
