import asyncio
import os
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--use-fake-ui-for-media-stream",
            ]
        )
        context = await browser.new_context(
            permissions=["camera"]
        )
        page = await context.new_page()
        print("Navigating to login page...")
        await page.goto("http://localhost:5173")
        await page.wait_for_timeout(1500)
        
        # Click Sign In button
        sign_in_btn = page.locator("button:has-text('Sign In')")
        if await sign_in_btn.count() > 0:
            print("Clicking Sign In...")
            await sign_in_btn.click()
            await page.wait_for_timeout(2000)
        
        print("Navigating to /monitoring...")
        await page.goto("http://localhost:5173/monitoring")
        await page.wait_for_timeout(2000)
        
        screenshot_path = "C:/Users/prash/.gemini/antigravity/brain/e7cd6bf8-c77c-49e9-a89f-4909ad773aa7/screenshots/playwright_monitoring_authed.png"
        await page.screenshot(path=screenshot_path)
        print("Saved screenshot:", screenshot_path)
        
        # Let's check for "Start Webcam" or "Live Camera" button
        start_btn = page.locator("button:has-text('Start Webcam')")
        if await start_btn.count() > 0:
            print("Clicking Start Webcam...")
            await start_btn.click()
            await page.wait_for_timeout(4000)
            await page.evaluate("window.scrollTo(0, 0)")
            await page.wait_for_timeout(1000)
            full_path = "C:/Users/prash/.gemini/antigravity/brain/e7cd6bf8-c77c-49e9-a89f-4909ad773aa7/screenshots/playwright_monitoring_top_view.png"
            await page.screenshot(path=full_path)
            print("Top view screenshot saved to:", full_path)

        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
