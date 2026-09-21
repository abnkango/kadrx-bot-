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
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36",
        permissions=["clipboard-read", "clipboard-write"]
    )
    context.add_cookies(cookies)
    page = context.new_page()
    
    print("جاري فتح صفحة المجموعة...")
    page.goto(group_url, wait_until="load", timeout=30000)
    page.wait_for_timeout(3000)
    
    # Scroll بسيط
    page.mouse.wheel(0, 1000)
    page.wait_for_timeout(1500)
    
    # إيجاد زر "خيارات إضافية" الأول
    options_btn = page.locator('button[aria-label*="خيارات إضافية"]').first
    print(f"هل وجدنا زر الخيارات؟ {options_btn.count() > 0}")
    
    if options_btn.count() > 0:
        print("جاري الضغط على زر الخيارات...")
        options_btn.click()
        page.wait_for_timeout(2000)
        
        # التقاط القائمة المنسدلة
        snap = page.locator("body").aria_snapshot()
        with open("menu_snapshot.yaml", "w", encoding="utf-8") as f:
            f.write(snap)
        print("✅ تم حفظ القائمة في menu_snapshot.yaml")
    
    browser.close()
