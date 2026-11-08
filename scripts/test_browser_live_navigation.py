import asyncio
import os
import sys
import json
from playwright.async_api import async_playwright

SCREENSHOT_DIR = os.path.abspath("reports/screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

PAGES_TO_TEST = [
    {"name": "Overview", "url": "http://localhost:5173/", "expected_text": "Overview"},
    {"name": "Live Classroom", "url": "http://localhost:5173/monitoring", "expected_text": "Live Classroom"},
    {"name": "Students & Attendance", "url": "http://localhost:5173/students", "expected_text": "Students & Attendance"},
    {"name": "Exam Monitoring", "url": "http://localhost:5173/exams", "expected_text": "Exam Monitoring"},
    {"name": "Lecture Notes", "url": "http://localhost:5173/lecture-notes", "expected_text": "Lecture Notes"},
    {"name": "Reports", "url": "http://localhost:5173/reports", "expected_text": "Reports"},
    {"name": "Settings", "url": "http://localhost:5173/settings", "expected_text": "Settings"},
]

results = []

async def run_navigation_test():
    async with async_playwright() as p:
        # Launch Chromium headless or with fake media stream for camera testing
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
                "--disable-web-security",
            ]
        )
        context = await browser.new_context(
            viewport={"width": 1440, "height": 900},
            permissions=["camera", "microphone"],
        )
        page = await context.new_page()

        console_errors = []
        network_errors = []

        page.on("console", lambda msg: console_errors.append(f"[{msg.type}] {msg.text}") if msg.type in ["error", "warning"] else None)
        page.on("pageerror", lambda err: console_errors.append(f"[pageerror] {err}"))
        page.on("requestfailed", lambda req: network_errors.append(f"FAILED {req.url} ({req.failure})"))
        page.on("response", lambda res: network_errors.append(f"HTTP {res.status} {res.url}") if res.status >= 400 else None)

        print("=== PHASE 2: UI NAVIGATION & LIVE RENDERING AUDIT ===")

        for page_info in PAGES_TO_TEST:
            name = page_info["name"]
            url = page_info["url"]
            print(f"\nTesting page: {name} ({url})")

            page_console_before = len(console_errors)
            page_network_before = len(network_errors)

            try:
                response = await page.goto(url, wait_until="networkidle", timeout=15000)
                status = response.status if response else "Unknown"

                # Wait short buffer for React rendering
                await asyncio.sleep(1)

                content = await page.content()
                is_blank = len(content.strip()) < 200 or "Something went wrong" in content

                # Check if expected text exists
                has_expected = page_info["expected_text"].lower() in content.lower()

                # Save screenshot
                safe_name = name.lower().replace(" ", "_").replace("&", "and")
                screenshot_path = os.path.join(SCREENSHOT_DIR, f"{safe_name}.png")
                await page.screenshot(path=screenshot_path, full_page=True)

                page_errors = console_errors[page_console_before:]
                page_net = network_errors[page_network_before:]

                res = {
                    "page": name,
                    "url": url,
                    "http_status": status,
                    "is_blank": is_blank,
                    "has_expected_text": has_expected,
                    "screenshot": screenshot_path,
                    "console_errors": page_errors,
                    "network_errors": page_net,
                    "status": "PASS" if (not is_blank and has_expected and not any("[pageerror]" in e for e in page_errors)) else "FAIL"
                }
                results.append(res)
                print(f"  Result: {res['status']} | HTTP: {status} | Screenshot: {screenshot_path}")
                if page_errors:
                    print(f"  Console issues ({len(page_errors)}): {page_errors[:3]}")
                if page_net:
                    print(f"  Network errors ({len(page_net)}): {page_net[:3]}")

            except Exception as e:
                print(f"  Exception navigating to {name}: {e}")
                results.append({
                    "page": name,
                    "url": url,
                    "status": "FAIL",
                    "error": str(e),
                    "console_errors": console_errors[page_console_before:],
                    "network_errors": network_errors[page_network_before:]
                })

        await browser.close()

    report_path = "reports/navigation_audit_result.json"
    with open(report_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nNavigation test completed. Results written to {report_path}")

if __name__ == "__main__":
    asyncio.run(run_navigation_test())

