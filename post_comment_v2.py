import os, time, random
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()
cookie_str = os.getenv("FB_COOKIE")

POST_URL = "https://www.facebook.com/share/p/1J3rg9utDh/"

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
    
    print("1/7 فتح المنشور...")
    page.goto(POST_URL, wait_until="load", timeout=30000)
    page.wait_for_timeout(3000)
    
    w1 = random.uniform(3, 10)
    print(f"2/7 تصفح طبيعي ({w1:.1f} ثانية)...")
    time.sleep(w1)
    
    print("3/7 إيجاد حقل التعليق...")
    field = page.locator('[contenteditable="true"]').first
    if field.count() == 0:
        btn = page.get_by_role("button", name="كتابة تعليق")
        if btn.count() > 0:
            btn.first.click()
            page.wait_for_timeout(2000)
            field = page.locator('[contenteditable="true"]').first
    
    if field.count() == 0:
        print("   X ما لقينا الحقل")
        browser.close()
        exit()
    
    print("4/7 التركيز على الحقل...")
    field.click()
    time.sleep(random.uniform(1, 3))
    
    print("5/7 كتابة التعليق (Shift+Enter للأسطر)...")
    lines = COMMENT.split("\n")
    for i, line in enumerate(lines):
        field.type(line, delay=random.uniform(40, 90))
        if i < len(lines) - 1:
            field.press("Shift+Enter")
            time.sleep(random.uniform(0.3, 0.8))
    
    w2 = random.uniform(1, 30)
    print(f"6/7 مراجعة قبل النشر ({w2:.1f} ثانية)...")
    time.sleep(w2)
    
    print("7/7 النشر (Enter مرة وحدة)...")
    field.press("Enter")
    page.wait_for_timeout(5000)
    
    page.screenshot(path="after_post_v2.png")
    page_text = page.content()
    
    if "0997602953" in page_text and "وتساب فقط حاليا" in page_text:
        print("\n" + "="*50)
        print("✅ التعليق اتنشر كوحدة وحدة!")
        print("="*50)
    else:
        print("\n⚠️ راجع after_post_v2.png")
    
    browser.close()
