import os, time
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()
cookie_str = os.getenv("FB_COOKIE")

POST_URL = "https://www.facebook.com/groups/1373058101309832/permalink/1454913389790969/"

cookies = []
for part in cookie_str.split(";"):
    part = part.strip()
    if "=" in part:
        name, value = part.split("=", 1)
        cookies.append({"name": name.strip(), "value": value.strip(), "domain": ".facebook.com", "path": "/"})

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
        viewport={"width": 1920, "height": 1080}
    )
    context.add_cookies(cookies)
    page = context.new_page()
    
    print("1/4 فتح المنشور (نسخة ديسكتوب)...")
    page.goto(POST_URL, wait_until="load", timeout=30000)
    page.wait_for_timeout(3000)
    
    print("2/4 انتظار 5 ثواني...")
    time.sleep(5)
    
    print("3/4 حفظ البيانات...")
    page.screenshot(path="post_debug2.png", full_page=True)
    snap = page.locator("body").aria_snapshot()
    with open("post_snapshot2.yaml", "w", encoding="utf-8") as f:
        f.write(snap)
    
    print("4/4 عدد الحقول والأزرار:")
    print(f"   textarea: {page.locator('textarea').count()}")
    print(f"   contenteditable: {page.locator('[contenteditable=\"true\"]').count()}")
    print(f"   input: {page.locator('input[type=\"text\"]').count()}")
    
    buttons = page.get_by_role("button").all()
    print(f"\n   كل الأزرار ({len(buttons)}):")
    for i, btn in enumerate(buttons[:20]):
        try:
            label = btn.get_attribute("aria-label") or btn.inner_text()
            label = label.strip()[:60]
            if label:
                print(f"      {i+1}. '{label}'")
        except:
            pass
    
    browser.close()
    print("\n✅ راجع post_debug2.png و post_snapshot2.yaml")
