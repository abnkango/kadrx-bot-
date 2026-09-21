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
        cookies.append({"name": name.strip(), "value": value.strip(), "domain": ".facebook.com", "path": "/"})

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(user_agent="Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36")
    context.add_cookies(cookies)
    page = context.new_page()
    
    all_requests = []
    def handle_request(request):
        url = request.url
        if "fbcdn" not in url and ".css" not in url and ".js" not in url and ".png" not in url and ".jpg" not in url and ".woff" not in url:
            all_requests.append(f"{request.method} {url}")
    page.on("request", handle_request)
    
    page.goto(group_url, wait_until="load", timeout=30000)
    page.wait_for_timeout(3000)
    for i in range(3):
        page.mouse.wheel(0, 1500)
        page.wait_for_timeout(1500)
    
    print(f"تم التقاط {len(all_requests)} طلب:")
    for r in all_requests[:30]:
        print(r[:250])
    
    browser.close()
