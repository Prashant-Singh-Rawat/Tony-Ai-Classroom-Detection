from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto('http://localhost:5173/login')
    page.wait_for_selector('button[type="submit"]')
    page.fill('input[placeholder="Enter your User ID"]', 'ADMIN-001')
    page.fill('input[placeholder="Enter your password"]', 'Admin@ClassVision2026!')
    
    # Click Sign In button
    page.click('button[type="submit"]')
    page.wait_for_timeout(3000)
    print('URL after submit:', page.url)
    
    # Print console errors if any
    page.on('console', lambda msg: print('PAGE LOG:', msg.text))
    
    # Check if localStorage has token
    token = page.evaluate('() => localStorage.getItem("access_token")')
    print('Access token in localStorage:', bool(token))
    
    user = page.evaluate('() => localStorage.getItem("user_info")')
    print('User info in localStorage:', user)
    
    browser.close()
