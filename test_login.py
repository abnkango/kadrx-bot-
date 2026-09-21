import os
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()

cookie_str = os.getenv("FB_COOKIE")
group_url = os.getenv("GROUP_URL")

cookies = []
for part in cookie_str.split(";"):
    part = part.strip()
    if "=" in part:
        name, value = part.split("=", 1)
        cookies.append({
            "name": name.strip(),
            "value": value.strip(),
            "domain": ".facebook.com",
            "path": "/",
        })

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36"
    )
    context.add_cookies(cookies)
    page = context.new_page()
    page.goto(group_url, wait_until="networkidle", timeout=30000)

    title = page.title()
    body_text = page.inner_text("body")
    logged_in = ("تسجيل الدخول" not in body_text) and ("Log In" not in body_text) and ("log in" not in body_text.lower())

    print("=== PAGE TITLE ===")
    print(title)
    print("=== LOGGED IN? ===")
    print(logged_in)
    print("=== FIRST 500 CHARS OF PAGE TEXT ===")
    print(body_text[:500])

    page.screenshot(path="test_login.png")
    browser.close()
