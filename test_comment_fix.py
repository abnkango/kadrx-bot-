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
    
    # محاولة إيجاد زر comment باستخدام get_by_role
    comment_btn = page.get_by_role("button", name="comment").first
    count = page.get_by_role("button", name="comment").count()
    print(f"عدد أزرار comment: {count}")
    
    if count > 0:
        print("✅ وجدنا أزرار التعليق!")
        print("جاري الضغط على أول زر (dry-run)...")
        # comment_btn.click()
        # page.wait_for_timeout(2000)
        print("✅ الاختبار نجح")
    else:
        print("❌ ما لقينا أزرار")
    
    browser.close()
