import os, json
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
        cookies.append({"name": name.strip(), "value": value.strip(), "domain": ".facebook.com", "path": "/"})

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(user_agent="Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36")
    context.add_cookies(cookies)
    page = context.new_page()
    
    api_calls = []
    def handle_response(response):
        if "graphql" in response.url or "api" in response.url:
            api_calls.append(response.url)
    page.on("response", handle_response)
    
    page.goto(group_url, wait_until="load", timeout=30000)
    page.wait_for_timeout(3000)
    for i in range(3):
        page.mouse.wheel(0, 1500)
        page.wait_for_timeout(1500)
    
    print(f"تم التقاط {len(api_calls)} طلب API")
    for i, url in enumerate(api_calls[:15]):
        print(f"{i+1}. {url[:200]}")
    
    browser.close()
