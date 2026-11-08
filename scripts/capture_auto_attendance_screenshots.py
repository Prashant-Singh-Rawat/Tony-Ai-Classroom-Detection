import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

ARTIFACT_DIR = Path(r"C:\Users\prash\.gemini\antigravity\brain\e7cd6bf8-c77c-49e9-a89f-4909ad773aa7")
SCREENSHOTS_DIR = ARTIFACT_DIR / "screenshots"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

async def capture_rescan_modal():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1440, "height": 900})
        page = await context.new_page()

        # 1. Sign In
        print("Logging in...")
        await page.goto("http://localhost:5174/login")
        await page.wait_for_timeout(1000)
        sign_in_btn = page.locator("button:has-text('Sign In')")
        if await sign_in_btn.count() > 0:
            await sign_in_btn.click()
            await page.wait_for_timeout(2000)

        # 2. Go to Students page
        print("Navigating to /students ...")
        await page.goto("http://localhost:5174/students")
        await page.wait_for_timeout(2500)

        # 3. Click Rescan/Update Face button on sidecard
        print("Clicking Rescan/Update Face...")
        rescan_btn = page.locator("button:has-text('Rescan/Update Face')")
        if await rescan_btn.count() > 0:
            await rescan_btn.click()
            await page.wait_for_timeout(2000)
            shot = SCREENSHOTS_DIR / "rescan_photos_modal.png"
            await page.screenshot(path=str(shot), full_page=False)
            print(f"Captured: {shot}")

        await browser.close()
        print("Rescan modal screenshot captured!")

if __name__ == "__main__":
    asyncio.run(capture_rescan_modal())
