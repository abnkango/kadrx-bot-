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
    
    page.goto(group_url, wait_until="load", timeout=30000)
    page.wait_for_timeout(3000)
    
    for i in range(6):
        page.mouse.wheel(0, 2000)
        page.wait_for_timeout(2000)
    
    # إيجاد زر comment والضغط عليه
    comment_btn = page.get_by_role("button", name="comment").first
    print("جاري الضغط على زر التعليق...")
    comment_btn.click()
    page.wait_for_timeout(3000)
    
    # أخذ snapshot بعد الضغط
    snap = page.locator("body").aria_snapshot()
    with open("after_click_snapshot.yaml", "w", encoding="utf-8") as f:
        f.write(snap)
    print("✅ تم حفظ snapshot بعد الضغط")
    
    # البحث عن حقل الكتابة
    input_count = page.locator('textarea').count()
    input_count2 = page.locator('[contenteditable="true"]').count()
    print(f"عدد حقول textarea: {input_count}")
    print(f"عدد حقول contenteditable: {input_count2}")
    
    browser.close()
