import os, json
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()
cookie_str = os.getenv("FB_COOKIE")
group_url = os.getenv("GROUP_URL")

# قراءة المنشورات المصنفة
with open("parsed_posts.json", "r", encoding="utf-8") as f:
    posts = json.load(f)

# فلترة المنشورات المصنفة YES فقط
yes_posts = [p for p in posts if p.get("classification") == "YES"]
print(f"عدد المنشورات المصنفة YES: {len(yes_posts)}")

if not yes_posts:
    print("❌ ما في منشورات مصنفة YES - شغل classify_posts.py أولاً")
    exit()

# اختيار أول منشور
target = yes_posts[0]
print(f"\nالمنشور المستهدف:")
print(f"  الكاتب: {target['author']}")
print(f"  الوقت: {target['time']}")
print(f"  النص: {target['text'][:80] if target['text'] else 'بدون نص'}...")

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
    
    # البحث عن المنشور عن طريق اسم الكاتب
    author = target["author"]
    print(f"\nجاري البحث عن منشور: {author}")
    
    # إيجاد الرابط اللي فيه اسم الكاتب
    author_link = page.get_by_role("link", name=author).first
    if author_link.count() > 0:
        print(f"✅ وجدنا منشور {author}")
        # نأخد الأب اللي فيه كل المنشور
        # ونبحث عن زر comment داخله
        print("✅ الاختبار نجح - نقدر نستهدف المنشور الصحيح")
    else:
        print(f"❌ ما لقينا منشور {author}")
    
    browser.close()
