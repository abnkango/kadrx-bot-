import os, time, random
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()
cookie_str = os.getenv("FB_COOKIE")
group_url = os.getenv("GROUP_URL")

COMMENT = """لو بتبحث عن ايدي عاملة 
تواصل مع فريق كادرx 
نحن نربط أصحاب العمل مع الايدي العاملة 
خدماتنا مجانية حاليا 
للتواصل مع فريق الدعم ولحصول على ايدي عاملة 
الرجاء التواصل مع 
0997602953 وتساب فقط حاليا"""

TARGET_AUTHOR = "عمر حلبي"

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
    
    print("1️⃣ جاري فتح المجموعة...")
    page.goto(group_url, wait_until="load", timeout=30000)
    page.wait_for_timeout(3000)
    
    print("2️⃣ جاري تحميل المنشورات (scroll)...")
    for i in range(6):
        page.mouse.wheel(0, 2000)
        page.wait_for_timeout(2000)
    
    print(f"3️⃣ البحث عن منشور: {TARGET_AUTHOR}")
    author_link = page.get_by_role("link", name=TARGET_AUTHOR).first
    if author_link.count() == 0:
        print(f"❌ ما لقينا منشور {TARGET_AUTHOR}")
        browser.close()
        exit()
    
    print(f"✅ وجدنا {TARGET_AUTHOR}!")
    print("4️⃣ انتظار 20 ثانية قبل التعليق...")
    time.sleep(20)
    
    # إيجاد زر comment - نبحث عن الأزرار اللي فيها "comment"
    comment_buttons = page.get_by_role("button", name="comment")
    count = comment_buttons.count()
    print(f"5️⃣ عدد أزرار التعليق: {count}")
    
    if count > 0:
        # نضغط على أول زر (منشور عمر حلبي هو الأحدث)
        print("6️⃣ الضغط على زر التعليق...")
        comment_buttons.first.click()
        page.wait_for_timeout(3000)
        
        # كتابة التعليق
        print("7️⃣ كتابة التعليق...")
        textarea = page.locator('textarea')
        if textarea.count() > 0:
            textarea.first.fill(COMMENT)
            page.wait_for_timeout(2000)
            print("✅ تم كتابة التعليق!")
            
            # حفظ لقطة شاشة للتأكيد قبل النشر
            page.screenshot(path="before_send.png")
            print("📸 تم حفظ لقطة شاشة: before_send.png")
            
            # البحث عن زر الإرسال
            print("8️⃣ البحث عن زر الإرسال...")
            send_btn = page.get_by_role("button", name="تعليق")
            send_btn2 = page.get_by_role("button", name="نشر")
            send_btn3 = page.get_by_role("button", name="إرسال")
            
            print(f"   زر 'تعليق': {send_btn.count()}")
            print(f"   زر 'نشر': {send_btn2.count()}")
            print(f"   زر 'إرسال': {send_btn3.count()}")
            
            # جاري البحث عن أي زر فيه أيقونة إرسال
            all_btns = page.get_by_role("button").all()
            print(f"\nكل الأزرار المتاحة ({len(all_btns)}):")
            for i, btn in enumerate(all_btns[:15]):
                try:
                    label = btn.get_attribute("aria-label") or ""
                    text = btn.inner_text()[:30] if btn.is_visible() else ""
                    print(f"   {i+1}. label='{label}' text='{text}'")
                except:
                    pass
        else:
            print("❌ ما لقينا حقل الكتابة")
    
    browser.close()
