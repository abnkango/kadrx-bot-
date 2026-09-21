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
    
    page.goto(group_url, wait_until="networkidle", timeout=60000)
    page.wait_for_timeout(5000)
    
    for i in range(6):
        page.mouse.wheel(0, 2000)
        page.wait_for_timeout(2000)
    
    # أخذ screenshot لنشوف شو ظاهر
    page.screenshot(path="debug_page.png", full_page=True)
    print("✅ تم حفظ صورة الصفحة: debug_page.png")
    
    # حساب كل الأزرار
    all_buttons = page.locator('button').count()
    print(f"العدد الكلي للأزرار: {all_buttons}")
    
    # حساب كل الروابط
    all_links = page.locator('a').count()
    print(f"العدد الكلي للروابط: {all_links}")
    
    # حفظ snapshot جديد
    snap = page.locator("body").aria_snapshot()
    with open("debug_snapshot.yaml", "w", encoding="utf-8") as f:
        f.write(snap)
    print("✅ تم حفظ snapshot جديد")
    
    browser.close()
