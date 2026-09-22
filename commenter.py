"""
KadrX Bot - السكريبت الثاني: المعلق البشري (v3.1 - Final Production)
======================================================================
التحسينات في v3.1:
  • إغلاق آمن للمتصفح (KeyboardInterrupt + finally)
  • إضافة اسم المجموعة في إشعارات تيليجرام
"""

import os, json, time, random, requests, sys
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

SIGNATURE = "0997602953"

# =====================================================================
# تحميل المتغيرات
# =====================================================================
load_dotenv()
cookie_str = os.getenv("FB_COOKIE")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

if not cookie_str:
    print("❌ خطأ: FB_COOKIE غير موجود في .env")
    sys.exit(1)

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

def send_to_telegram(post_url, comment_text, group_name="غير معروف"):
    """إرسال إشعار لتيليجرام عند نجاح التعليق"""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID or "YOUR_" in str(TELEGRAM_BOT_TOKEN):
        print("   ℹ️ تم تخطي تيليجرام (لا توجد مفاتيح صحيحة في .env)")
        return
    
    try:
        api_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        message = (
            f"✅ *تم التعليق بنجاح!*\n\n"
            f"📂 *المجموعة:* {group_name}\n"
            f"🔗 *الرابط:* [اضغط هنا]({post_url})\n\n"
            f"💬 *التعليق:*\n`{comment_text[:100]}...`"
        )
        
        payload = {
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "parse_mode": "Markdown",
            "disable_web_page_preview": True
        }
        resp = requests.post(api_url, json=payload, timeout=10)
        if resp.status_code == 200:
            print("   📱 تم إرسال الإشعار لتيليجرام")
        else:
            print(f"   ⚠️ فشل إرسال تيليجرام: {resp.text}")
    except Exception as e:
        print(f"   ⚠️ خطأ في تيليجرام: {e}")

# =====================================================================
# قراءة منشورات YES
# =====================================================================
print("=" * 70)
print("🚀 KadrX Bot - المعلق البشري (v3.1 Final)")
print("=" * 70)

if not os.path.exists(YES_POSTS_FILE):
    print(f"❌ الملف غير موجود: {YES_POSTS_FILE}")
    sys.exit(1)

with open(YES_POSTS_FILE, "r", encoding="utf-8") as f:
    yes_posts = json.load(f)

if not yes_posts:
    print("⚠️ لا توجد منشورات YES في الملف")
    sys.exit(0)

print(f"📋 منشورات YES في القائمة: {len(yes_posts)}")

# =====================================================================
# فحوصات الأمان قبل البدء
# =====================================================================
log = refresh_daily_counter(load_commented_log())

pending = [p for p in yes_posts if not is_already_commented(log, p["post_id"])]
skipped = len(yes_posts) - len(pending)
if skipped:
    print(f"⏭️ تم تخطي {skipped} منشور (معلق عليها سابقاً)")

remaining_today = max(0, MAX_COMMENTS_PER_DAY - log.get("today_count", 0))
if len(pending) > remaining_today:
    print(f"⚠️ السقف اليومي: متبقي {remaining_today} من {MAX_COMMENTS_PER_DAY}")
    pending = pending[:remaining_today]

if len(pending) > MAX_COMMENTS_PER_RUN:
    print(f"⚠️ سقف التشغيل: سيتم تعليق {MAX_COMMENTS_PER_RUN} فقط")
    pending = pending[:MAX_COMMENTS_PER_RUN]

if not pending:
    print("\n✅ لا يوجد شيء للتعليق عليه الآن")
    sys.exit(0)

print(f"🎯 سيتم التعليق على: {len(pending)} منشور")

# =====================================================================
# حلقة التعليق (مع حماية الإغلاق الآمن)
# =====================================================================
cookies = parse_cookies(cookie_str)
DESKTOP_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

success_count = 0
fail_count = 0
browser = None

print("\n" + "=" * 70)
print("💬 بدء التعليق")
print("=" * 70)

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=DESKTOP_UA,
            viewport={"width": 1920, "height": 1080}
        )
        context.add_cookies(cookies)
        page = context.new_page()

        for i, post in enumerate(pending):
            group_name = post.get("group_name", "غير معروف")
            print(f"\n[{i+1}/{len(pending)}] منشور [{post['time']}] من [{group_name}]")
            print(f"   🔗 {post['url'][:80]}")

            try:
                print("   1/8 فتح المنشور...")
                page.goto(post["url"], wait_until="load", timeout=30000)
                page.wait_for_timeout(3000)

                print("   2/8 قراءة المنشور...")
                for _ in range(random.randint(1, 3)):
                    page.mouse.wheel(0, random.uniform(150, 500))
                    time.sleep(random.uniform(0.8, 2.5))

                wait1 = random.uniform(1, 30)
                print(f"   3/8 انتظار ({wait1:.1f} ثانية)...")
                time.sleep(wait1)

                print("   4/8 إيجاد حقل التعليق...")
                field = page.locator('[contenteditable="true"]').first

                if field.count() == 0:
                    btn = page.get_by_role("button", name="كتابة تعليق")
                    if btn.count() > 0:
                        btn.first.click()
                        page.wait_for_timeout(2000)
                        field = page.locator('[contenteditable="true"]').first

                if field.count() == 0:
                    print("      إعادة محاولة...")
                    page.mouse.wheel(0, 600)
                    page.wait_for_timeout(3000)
                    field = page.locator('[contenteditable="true"]').first

                if field.count() == 0:
                    print("   ❌ ما لقينا حقل التعليق")
                    fail_count += 1
                    page.screenshot(path=f"fail_{post['post_id']}.png")
                    continue

                print("   5/8 التركيز على الحقل...")
                field.click()
                time.sleep(random.uniform(1, 3))

                comment = random.choice(COMMENT_TEMPLATES)
                print("   6/8 كتابة التعليق (كلمة كلمة)...")
                type_word_by_word(field, comment)                         
                wait2 = random.uniform(1, 30)
                print(f"   7/8 مراجعة قبل النشر ({wait2:.1f} ثانية)...")
                time.sleep(wait2)

                print("   8/8 نشر التعليق...")
                field.press("Enter")
                page.wait_for_timeout(5000)

                if SIGNATURE in page.content():
                    print("   ✅ تم النشر بنجاح (تعليق واحد متكامل)!")
                    success_count += 1
                    log = add_to_log(log, post["post_id"], post["url"], comment)
                    save_commented_log(log)
                    send_to_telegram(post["url"], comment, group_name)
                else:
                    print("   ⚠️ غير متأكد من النشر")
                    fail_count += 1
                    page.screenshot(path=f"unsure_{post['post_id']}.png")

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

except KeyboardInterrupt:
    print("\n\n🛑 تم إيقاف البوت بواسطة المستخدم (Ctrl+C)")
except Exception as e:
    print(f"\n❌ خطأ فادح في الحلقة الرئيسية: {e}")
finally:
    if browser:
        print("🔒 جاري إغلاق المتصفح بشكل آمن...")
        try: browser.close()
        except: pass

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
