"""
KadrX Bot - السكريبت الثاني: المعلق البشري (v2 - كتابة كلمة كلمة)
=================================================================
المهمة:
  1. قراءة yes_posts.json (من fetch_classify.py)
  2. تخطي المنشورات المعلق عليها سابقاً + تطبيق السقف اليومي
  3. فتح كل منشور (نسخة ديسكتوب) + تصفح قراءة طبيعي
  4. انتظار عشوائي 1-30 ثانية
  5. كتابة تعليق عشوائي من 10 قوالب (كلمة كلمة بسلوك بشري)
  6. نشر كوحدة وحدة (Shift+Enter للأسطر، Enter مرة وحدة للإرسال)
  7. توثيق النجاح في commented_log.json
  8. (مرحلة متأخرة) إرسال الرابط لبوت Telegram

السلوك البشري:
  • كتابة كلمة كلمة: حروف الكلمة سريعة، وقفة بين الكلمات،
    ووقفات "تفكير" أطول بنسبة 7% (مثل الكتابة الصوتية)
  • فواصل عشوائية 1-30 ثانية بين الخطوات
  • سكرولات قراءة صغيرة قبل التعليق
"""

import os, json, time, random
from datetime import datetime
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

# =====================================================================
# إعدادات
# =====================================================================
YES_POSTS_FILE = "yes_posts.json"
COMMENTED_LOG_FILE = "commented_log.json"
MAX_COMMENTS_PER_RUN = 5
MAX_COMMENTS_PER_DAY = 15

# =====================================================================
# قوالب التعليقات (10 قوالب - اختيار عشوائي)
# =====================================================================
COMMENT_TEMPLATES = [
    "لو بتبحث عن ايدي عاملة\nتواصل مع فريق كادرx\nنحن نربط أصحاب العمل مع الايدي العاملة\nخدماتنا مجانية حاليا\nللتواصل مع فريق الدعم ولحصول على ايدي عاملة\nالرجاء التواصل مع\n0997602953 وتساب فقط حاليا",
    "منصة KadrX بتساعدكم بإيجاد العمال اللي بدكم ياهن\nخدماتنا مجانية تماماً\nللتواصل مع فريق الدعم:\n0997602953 (واتساب فقط)",
    "إذا بتحتاجوا عمال مهرة، KadrX بتربطكم معن\nخدمة مجانية لأصحاب العمل\nللتواصل والدعم:\n0997602953 واتساب",
    "KadrX منصة سورية بتساعد أصحاب العمل بإيجاد عمال\nمجانية بالكامل\nللتواصل:\n0997602953 (واتساب فقط)",
    "بدكم عمال؟ KadrX بتوفرلكم ياهن مجاناً\nللتواصل مع فريق الدعم:\n0997602953 واتساب فقط",
    "منصة KadrX بتربط أصحاب العمل بالعمال المهرة\nخدماتنا مجانية\nللتواصل:\n0997602953 (واتساب)",
    "KadrX بتساعدكم بتوفير عمال لمشاريعكم\nمجاني تماماً\nللتواصل والدعم:\n0997602953 واتساب فقط",
    "إذا بتدوروا على عمال، KadrX بتساعدكم\nخدمة مجانية لأصحاب العمل\nللتواصل:\n0997602953 (واتساب فقط)",
    "KadrX منصة سورية لتوفير العمالة\nخدماتنا مجانية حالياً\nللتواصل:\n0997602953 واتساب فقط",
    "بدكم عمال مهرة؟ KadrX بتربطكم معن مجاناً\nللتواصل مع فريق الدعم:\n0997602953 (واتساب فقط)",
]

# توقيع التحقق من نجاح النشر (موجود بكل القوالب)
SIGNATURE = "0997602953"

# =====================================================================
# تحميل المتغيرات
# =====================================================================
load_dotenv()
cookie_str = os.getenv("FB_COOKIE")

if not cookie_str:
    print("❌ خطأ: FB_COOKIE غير موجود في .env")
    exit(1)

# =====================================================================
# دوال مساعدة
# =====================================================================
def parse_cookies(cookie_str):
    cookies = []
    for part in cookie_str.split(";"):
        part = part.strip()
        if "=" in part:
            name, value = part.split("=", 1)
            cookies.append({
                "name": name.strip(),
                "value": value.strip(),
                "domain": ".facebook.com",
                "path": "/"
            })
    return cookies

def load_commented_log():
    if os.path.exists(COMMENTED_LOG_FILE):
        with open(COMMENTED_LOG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"commented": [], "today_count": 0, "today_date": ""}

def save_commented_log(log):
    with open(COMMENTED_LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)

def is_already_commented(log, post_id):
    return any(e.get("post_id") == post_id for e in log.get("commented", []))

def refresh_daily_counter(log):
    today = datetime.now().strftime("%Y-%m-%d")
    if log.get("today_date") != today:
        log["today_count"] = 0
        log["today_date"] = today
    return log

def add_to_log(log, post_id, url, comment_text):
    log["commented"].append({
        "post_id": post_id,
        "url": url,
        "comment_text": comment_text,
        "timestamp": datetime.now().isoformat()
    })
    log["today_count"] = log.get("today_count", 0) + 1
    return log

def type_word_by_word(field, text):
    """
    كتابة بشرية كلمة كلمة (مثل الكتابة الصوتية):
    - حروف الكلمة الواحدة سريعة (25-60ms)
    - وقفة بين الكلمات (0.10-0.50 ثانية)
    - وقفة "تفكير" أطول بنسبة 7% (0.9-2.2 ثانية)
    - Shift+Enter للأسطر الجديدة
    """
    lines = text.split("\n")
    for li, line in enumerate(lines):
        words = [w for w in line.split(" ") if w]
        for wi, word in enumerate(words):
            field.type(word, delay=random.uniform(25, 60))
            if wi < len(words) - 1:
                field.type(" ", delay=0)
                time.sleep(random.uniform(0.10, 0.50))
                if random.random() < 0.07:
                    time.sleep(random.uniform(0.9, 2.2))
        if li < len(lines) - 1:
            field.press("Shift+Enter")
            time.sleep(random.uniform(0.3, 0.9))

def send_to_telegram(post_url, comment_text):
    """
    📱 مرحلة متأخرة (معطلة حالياً):
    إرسال رابط المنشور المعلق عليه إلى بوت Telegram
    """
    # TODO: تفعيل عند ربط Telegram
    pass

# =====================================================================
# قراءة منشورات YES
# =====================================================================
print("=" * 70)
print("🚀 KadrX Bot - المعلق البشري (v2)")
print("=" * 70)

if not os.path.exists(YES_POSTS_FILE):
    print(f"❌ الملف غير موجود: {YES_POSTS_FILE}")
    print("   شغل fetch_classify.py أولاً")
    exit(1)

with open(YES_POSTS_FILE, "r", encoding="utf-8") as f:
    yes_posts = json.load(f)

if not yes_posts:
    print("⚠️ لا توجد منشورات YES في الملف")
    print("   شغل fetch_classify.py لاستخراج منشورات جديدة")
    exit(0)

print(f"📋 منشورات YES في القائمة: {len(yes_posts)}")
for i, p in enumerate(yes_posts):
    print(f"   {i+1}. [{p['time']}] {p['url'][:70]}")

# =====================================================================
# فحوصات الأمان قبل البدء
# =====================================================================
log = refresh_daily_counter(load_commented_log())

# تخطي المعلق عليها سابقاً
pending = [p for p in yes_posts if not is_already_commented(log, p["post_id"])]
skipped = len(yes_posts) - len(pending)
if skipped:
    print(f"⏭️ تم تخطي {skipped} منشور (معلق عليها سابقاً)")

# السقف اليومي
remaining_today = max(0, MAX_COMMENTS_PER_DAY - log.get("today_count", 0))
if len(pending) > remaining_today:
    print(f"⚠️ السقف اليومي: متبقي {remaining_today} من {MAX_COMMENTS_PER_DAY}")
    pending = pending[:remaining_today]

# سقف التشغيل
if len(pending) > MAX_COMMENTS_PER_RUN:
    print(f"⚠️ سقف التشغيل: سيتم تعليق {MAX_COMMENTS_PER_RUN} فقط")
    pending = pending[:MAX_COMMENTS_PER_RUN]

if not pending:
    print("\n✅ لا يوجد شيء للتعليق عليه الآن")
    exit(0)

print(f"🎯 سيتم التعليق على: {len(pending)} منشور")

# =====================================================================
# حلقة التعليق
# =====================================================================
cookies = parse_cookies(cookie_str)
DESKTOP_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

success_count = 0
fail_count = 0

print("\n" + "=" * 70)
print("💬 بدء التعليق")
print("=" * 70)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        user_agent=DESKTOP_UA,
        viewport={"width": 1920, "height": 1080}
    )
    context.add_cookies(cookies)
    page = context.new_page()
    
    for i, post in enumerate(pending):
        print(f"\n[{i+1}/{len(pending)}] منشور [{post['time']}]")
        print(f"   🔗 {post['url'][:80]}")
        
        try:
            # 1. فتح المنشور
            print("   1/8 فتح المنشور...")
            page.goto(post["url"], wait_until="load", timeout=30000)
            page.wait_for_timeout(3000)
            
            # 2. تصفح قراءة طبيعي (سكرولات صغيرة)
            print("   2/8 قراءة المنشور...")
            for _ in range(random.randint(1, 3)):
                page.mouse.wheel(0, random.uniform(150, 500))
                time.sleep(random.uniform(0.8, 2.5))
            
            # 3. انتظار عشوائي
            wait1 = random.uniform(1, 30)
            print(f"   3/8 انتظار ({wait1:.1f} ثانية)...")
            time.sleep(wait1)
            
            # 4. إيجاد حقل التعليق (مع إعادة محاولة)
            print("   4/8 إيجاد حقل التعليق...")
            field = page.locator('[contenteditable="true"]').first
            
            if field.count() == 0:
                btn = page.get_by_role("button", name="كتابة تعليق")
                if btn.count() > 0:
                    btn.first.click()
                    page.wait_for_timeout(2000)
                    field = page.locator('[contenteditable="true"]').first
            
            if field.count() == 0:
                # إعادة محاولة: سكرول للأسفل وانتظار
                print("      إعادة محاولة...")
                page.mouse.wheel(0, 600)
                page.wait_for_timeout(3000)
                field = page.locator('[contenteditable="true"]').first
            
            if field.count() == 0:
                print("   ❌ ما لقينا حقل التعليق")
                fail_count += 1
                page.screenshot(path=f"fail_{post['post_id']}.png")
                continue
            
            # 5. التركيز على الحقل
            print("   5/8 التركيز على الحقل...")
            field.click()
            time.sleep(random.uniform(1, 3))
            
            # 6. اختيار قالب وكتابته كلمة كلمة
            comment = random.choice(COMMENT_TEMPLATES)
            print("   6/8 كتابة التعليق (كلمة كلمة)...")
            type_word_by_word(field, comment)
            
            # 7. مراجعة قبل النشر
            wait2 = random.uniform(1, 30)
            print(f"   7/8 مراجعة قبل النشر ({wait2:.1f} ثانية)...")
            time.sleep(wait2)
            
            # 8. النشر (Enter مرة وحدة فقط)
            print("   8/8 نشر التعليق...")
            field.press("Enter")
            page.wait_for_timeout(5000)
            
            # التحقق من النجاح
            if SIGNATURE in page.content():
                print("   ✅ تم النشر بنجاح (تعليق واحد متكامل)!")
                success_count += 1
                log = add_to_log(log, post["post_id"], post["url"], comment)
                save_commented_log(log)
                send_to_telegram(post["url"], comment)
            else:
                print("   ⚠️ غير متأكد من النشر")
                fail_count += 1
                page.screenshot(path=f"unsure_{post['post_id']}.png")
            
            # انتظار بين المنشورات
            if i < len(pending) - 1:
                wait3 = random.uniform(45, 90)
                print(f"   ⏳ استراحة {wait3:.1f} ثانية قبل التالي...")
                time.sleep(wait3)
        
        except Exception as e:
            print(f"   ❌ خطأ: {e}")
            fail_count += 1
            try:
                page.screenshot(path=f"error_{post['post_id']}.png")
            except:
                pass
    
    browser.close()

# =====================================================================
# التقرير النهائي
# =====================================================================
print("\n" + "=" * 70)
print("📊 التقرير النهائي")
print("=" * 70)
print(f"✅ نجاح: {success_count}")
print(f"❌ فشل: {fail_count}")
print(f"📝 المعالج: {len(pending)}")
print(f"📅 عداد اليوم: {log.get('today_count', 0)} / {MAX_COMMENTS_PER_DAY}")

if success_count > 0:
    print(f"\n💾 تم تحديث {COMMENTED_LOG_FILE}")

print("=" * 70)
