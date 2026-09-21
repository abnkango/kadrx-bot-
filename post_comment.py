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
    context = browser.new_context(user_agent="Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36")
    context.add_cookies(cookies)
    page = context.new_page()
    
    print("1/5 فتح المنشور...")
    page.goto(POST_URL, wait_until="load", timeout=30000)
    page.wait_for_timeout(3000)
    
    print("2/5 انتظار 20 ثانية (سلوك طبيعي)...")
    time.sleep(20)
    
    print("3/5 البحث عن حقل التعليق...")
    # فيسبوك الخفيف عادة بيعرض حقل التعليق مباشرة
    textarea = page.locator('textarea')
    
    if textarea.count() == 0:
        # ممكن يكون فيه زر يفتح الحقل
        print("   محاولة إيجاد زر التعليق...")
        comment_btn = page.get_by_role("button", name="comment")
        if comment_btn.count() > 0:
            comment_btn.first.click()
            page.wait_for_timeout(3000)
    
    # محاولة 2 للحقل
    textarea = page.locator('textarea')
    contenteditable = page.locator('[contenteditable="true"]')
    
    if textarea.count() > 0:
        print(f"   V وجدنا textarea: {textarea.count()}")
        field = textarea.first
    elif contenteditable.count() > 0:
        print(f"   V وجدنا contenteditable: {contenteditable.count()}")
        field = contenteditable.first
    else:
        print("   X ما لقينا حقل التعليق")
        page.screenshot(path="debug_post.png")
        browser.close()
        exit()
    
    print("4/5 كتابة التعليق...")
    try:
        field.fill(COMMENT)
    except:
        field.click()
        field.type(COMMENT, delay=50)
    page.wait_for_timeout(2000)
    
    print("5/5 نشر التعليق...")
    sent = False
    
    # محاولة 1: زر "تعليق" أو "نشر" أو "إرسال"
    for btn_name in ["تعليق", "نشر", "إرسال", "Comment", "Post", "Send"]:
        btn = page.get_by_role("button", name=btn_name)
        if btn.count() > 0:
            for i in range(btn.count()):
                b = btn.nth(i)
                if b.is_visible():
                    b.click()
                    sent = True
                    print(f"   V تم النشر عبر زر: {btn_name}")
                    break
            if sent:
                break
    
    # محاولة 2: Enter
    if not sent:
        field.press("Enter")
        sent = True
        print("   V تم النشر عبر Enter")
    
    page.wait_for_timeout(5000)
    page.screenshot(path="after_post.png")
    print("\nV تم حفظ لقطة: after_post.png")
    
    # التحقق
    page_text = page.content()
    if "0997602953" in page_text and "كادرx" in page_text:
        print("\n========================================")
        print("✅✅✅ التعليق اتنشر بنجاح! ✅✅✅")
        print("========================================")
    else:
        print("\n⚠️ راجع after_post.png للتأكد")
    
    browser.close()
