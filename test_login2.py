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
    page.goto(group_url, wait_until="load", timeout=30000)
    page.wait_for_timeout(5000)

    html = page.content()

    print("=== FINAL URL ===")
    print(page.url)
    print("=== HTML LENGTH ===")
    print(len(html))
    print("=== SUSPICIOUS KEYWORDS ===")
    for kw in ["checkpoint", "captcha", "suspicious", "confirm your identity", "temporarily", "restricted", "identity"]:
        print(kw, "->", kw.lower() in html.lower())

    page.screenshot(path="test_login2.png", full_page=True)
    browser.close()
