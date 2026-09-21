import os, time
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()
cookie_str = os.getenv("FB_COOKIE")

POST_URL = "https://www.facebook.com/groups/1373058101309832/permalink/1454913389790969/"

COMMENT = """لو بتبحث عن ايدي عاملة 
تواصل مع فريق كادرx 
نحن نربط أصحاب العمل مع الايدي العاملة 
خدماتنا مجانية حاليا 
للتواصل مع فريق الدعم ولحصول على ايدي عاملة 
الرجاء التواصل مع 
0997602953 وتساب فقط حاليا"""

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
    
    print("1/6 فتح المنشور...")
    page.goto(POST_URL, wait_until="load", timeout=30000)
    page.wait_for_timeout(3000)
    
    print("2/6 انتظار 5 ثواني...")
    time.sleep(5)
    
    print("3/6 إيجاد حقل التعليق...")
    field = page.locator('[contenteditable="true"]').first
    
    if field.count() == 0:
        print("   محاولة عبر زر كتابة تعليق...")
        btn = page.get_by_role("button", name="كتابة تعليق")
        if btn.count() > 0:
            btn.first.click()
            page.wait_for_timeout(2000)
            field = page.locator('[contenteditable="true"]').first
    
    if field.count() == 0:
        print("   X ما لقينا الحقل")
        page.screenshot(path="fail.png")
        browser.close()
        exit()
    
    print("4/6 كتابة التعليق...")
    field.click()
    page.wait_for_timeout(1000)
    field.type(COMMENT, delay=30)
    page.wait_for_timeout(2000)
    
    print("5/6 نشر التعليق (Enter)...")
    field.press("Enter")
    page.wait_for_timeout(5000)
    
    print("6/6 التحقق...")
    page.screenshot(path="after_post.png")
    page_text = page.content()
    
    if "0997602953" in page_text:
        print("\n" + "="*50)
        print("✅✅✅ التعليق اتنشر بنجاح! ✅✅✅")
        print("="*50)
    else:
        print("\n⚠️ راجع after_post.png للتأكد")
    
    browser.close()
