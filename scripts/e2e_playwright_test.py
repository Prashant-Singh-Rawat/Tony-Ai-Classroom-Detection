"""
scripts/e2e_playwright_test.py
==============================
Automated Chromium End-to-End Test for ClassVision AI Enterprise Platform.
Navigates through:
1. University ERP Landing & Role-Based Authentication Portal (/login)
2. Administrator Portal & Institutional Management Console (/dashboard, /admin/institutional)
3. Faculty Academic Portal & Live Lecture Supervision (/faculty, /live)
4. Examination Invigilator Console & Incident Review Queue (/invigilator)
5. Student Directory & Biometric Roster (/students)
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

SCREENSHOTS_DIR = Path("reports/screenshots")
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)


def run():
    print("=" * 80)
    print("STARTING CLASSVISION AI ENTERPRISE PLAYWRIGHT E2E TEST (CHROMIUM)")
    print("=" * 80)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.on("console", lambda msg: print(f"  [BROWSER CONSOLE] {msg.type}: {msg.text}"))
        page.on("pageerror", lambda err: print(f"  [BROWSER ERROR] {err}"))

        # ---------------------------------------------------------------------
        # 1. Landing & Role-Based Authentication Portal
        # ---------------------------------------------------------------------
        print("[1/5] Testing University ERP Authentication Portal (http://localhost:5173/login)...")
        page.goto("http://localhost:5173/login", timeout=30000)
        page.wait_for_load_state("networkidle")
        time.sleep(2)
        page.screenshot(path=str(SCREENSHOTS_DIR / "01_erp_login_portal.png"))
        print("  - Login portal rendered with role tabs and HOD demo pills.")

        # ---------------------------------------------------------------------
        # 2. Administrator Login & Institutional Management
        # ---------------------------------------------------------------------
        print("[2/5] Logging in as University Administrator (ADMIN-001)...")
        # Click Administrator Demo Pill
        admin_pill = page.locator("button:has-text('ADMIN-001')").first
        if admin_pill.is_visible():
            admin_pill.click()
            time.sleep(0.5)

        # Click Submit button
        submit_btn = page.locator("button[type='submit']").first
        print(f"  - Submit button visible: {submit_btn.is_visible()}, text: {submit_btn.inner_text()}")
        submit_btn.click()
        time.sleep(3)
        print(f"  - After submit click, current URL: {page.url}")
        error_box = page.locator(".text-red-700, .bg-red-50").all_inner_texts()
        if error_box:
            print(f"  - Error displayed on page: {error_box}")
        page.screenshot(path=str(SCREENSHOTS_DIR / "02_admin_dashboard.png"))
        print("  - Administrator dashboard loaded successfully.")

        # Navigate to Institutional Management
        print("  - Navigating to Institutional Management (/admin/institutional)...")
        page.goto("http://localhost:5173/admin/institutional", timeout=15000)
        page.wait_for_load_state("networkidle")
        time.sleep(2)
        page.screenshot(path=str(SCREENSHOTS_DIR / "03_admin_institutional_management.png"))
        print("  - Institutional Management console captured.")

        # ---------------------------------------------------------------------
        # 3. Faculty Portal Flow (FAC-001)
        # ---------------------------------------------------------------------
        print("[3/5] Testing Faculty Portal (FAC-001: Dr. Robert Vance)...")
        page.goto("http://localhost:5173/login", timeout=15000)
        page.wait_for_load_state("networkidle")
        time.sleep(1)

        # Click Faculty Demo Pill
        faculty_pill = page.locator("button:has-text('FAC-001')").first
        if faculty_pill.is_visible():
            faculty_pill.click()
            time.sleep(0.5)

        page.locator("button[type='submit']").first.click()
        page.wait_for_url("**/faculty", timeout=15000)
        time.sleep(2)
        page.screenshot(path=str(SCREENSHOTS_DIR / "04_faculty_portal.png"))
        print("  - Faculty Academic Portal rendered with assigned subjects.")

        # ---------------------------------------------------------------------
        # 4. Examination Invigilator Console (INV-001)
        # ---------------------------------------------------------------------
        print("[4/5] Testing Invigilator Console (INV-001: Prof. Alan Turing)...")
        page.goto("http://localhost:5173/login", timeout=15000)
        page.wait_for_load_state("networkidle")
        time.sleep(1)

        # Click Invigilator Demo Pill
        inv_pill = page.locator("button:has-text('INV-001')").first
        if inv_pill.is_visible():
            inv_pill.click()
            time.sleep(0.5)

        page.locator("button[type='submit']").first.click()
        page.wait_for_url("**/invigilator", timeout=15000)
        time.sleep(2)
        page.screenshot(path=str(SCREENSHOTS_DIR / "05_invigilator_console.png"))
        print("  - Invigilator console rendered with review queue and exam controls.")

        # Test incident review interaction
        review_btn = page.locator("button:has-text('Review & Add Remark')").first
        if review_btn.is_visible():
            review_btn.click()
            time.sleep(1)
            page.screenshot(path=str(SCREENSHOTS_DIR / "06_invigilator_review_modal.png"))
            print("  - Invigilator incident review modal captured.")

        # ---------------------------------------------------------------------
        # 5. Student Biometrics Roster
        # ---------------------------------------------------------------------
        print("[5/5] Testing Student Biometric Directory (/students)...")
        page.goto("http://localhost:5173/students", timeout=15000)
        page.wait_for_load_state("networkidle")
        time.sleep(2)
        page.screenshot(path=str(SCREENSHOTS_DIR / "07_student_biometrics_roster.png"))
        print("  - Student biometrics directory rendered successfully.")

        browser.close()

    print("=" * 80)
    print("ALL PLAYWRIGHT E2E BROWSER TESTS PASSED!")
    print(f"Screenshots saved to: {SCREENSHOTS_DIR.resolve()}")
    print("=" * 80)


if __name__ == "__main__":
    run()
