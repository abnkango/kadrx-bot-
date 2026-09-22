"""
KadrX Bot - السكريبت الأول: استخراج وتصنيف (v4 - Multi-Group)
==============================================================
الجديد في v4:
  • دعم عدة مجموعات من groups.json
  • إجبار تحديث الخلاصة (Cache Busting)
  • معالجة الأخطاء لكل مجموعة على حدة
  • دمج النتائج من كل المجموعات
"""

import os, re, json, time, random, requests
from datetime import datetime, timedelta
from io import BytesIO
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from groq import Groq
from PIL import Image
import pytesseract

# =====================================================================
# إعدادات
# =====================================================================
GROUPS_FILE = "groups.json"
MAX_COMMENTS_PER_RUN = 5
MAX_COMMENTS_PER_DAY = 15
COMMENTED_LOG_FILE = "commented_log.json"
CLASSIFIED_ALL_FILE = "classified_all.json"
YES_POSTS_FILE = "yes_posts.json"

load_dotenv()
cookie_str = os.getenv("FB_COOKIE")
groq_key = os.getenv("GROQ_API_KEY")

if not all([cookie_str, groq_key]):
    print("❌ خطأ: متغيرات ناقصة في .env")
    exit(1)

# تحميل المجموعات
if not os.path.exists(GROUPS_FILE):
    print(f"❌ الملف غير موجود: {GROUPS_FILE}")
    exit(1)

with open(GROUPS_FILE, "r", encoding="utf-8") as f:
    groups_config = json.load(f)

enabled_groups = [g for g in groups_config.get("groups", []) if g.get("enabled", True)]
settings = groups_config.get("settings", {})
MAX_POSTS_PER_GROUP = settings.get("max_posts_per_group", 15)
MAX_AGE_HOURS = settings.get("max_age_hours", 24)

if not enabled_groups:
    print("⚠️ لا توجد مجموعات مفعلة في groups.json")
    exit(0)

print(f"📋 المجموعات المفعلة: {len(enabled_groups)}")
for g in enabled_groups:
    print(f"   • {g['name']}")

groq = Groq(api_key=groq_key)

SYSTEM_PROMPT = """You are a classifier for posts from Syrian Facebook job-related groups (Syrian/Aleppo dialect Arabic), for KadrX, a platform connecting employers with workers in Syria.

Task: decide if this post is an EMPLOYER looking to hire workers/employees.
Target ONLY employer posts seeking workers. Common Syrian dialect phrases indicating this:
- "يلزمنا" / "لازمنا" / "مطلوب" / "بدنا عمال" / "محتاجين عمال"
- "فرصة عمل" or "فرصة توظيف" when posted BY an employer offering a job to others
- Mentions of salary/hours/work address aimed at applicants

Do NOT classify as YES in these cases (exclude them):
- A person looking for a job for themselves or a family member ("بدي شغل", "عم دور على شغل", "محتاجة عمل لزوجي")
- Posts unrelated to hiring at all (sale ads, WhatsApp channel invites, generic services like massage/decor with no hiring request)

Respond with EXACTLY ONE WORD, in English, nothing else, no punctuation, no explanation:
YES
NO
NEUTRAL

YES = clear employer post seeking workers
NO = clearly not an employer-seeking-workers post
NEUTRAL = unclear / cannot decide"""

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

def ocr_image(url):
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0"}
        resp = requests.get(url, headers=headers, timeout=15)
        img = Image.open(BytesIO(resp.content))
        text = pytesseract.image_to_string(img, lang="ara+eng")
        return text.strip()
    except Exception as e:
        return f"[OCR_ERROR: {e}]"

def is_within_hours(time_str, max_hours):
    """يدعم: الآن / ثواني / دقائق / ساعات (< max_hours)"""
    t = time_str.strip()
    if "الآن" in t or "now" in t.lower():
        return True
    arabic_to_en = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
    t = t.translate(arabic_to_en)
    m = re.search(r'(\d+)\s*([دسي]|min|hour|sec|دقيقة|ساعة|ثانية)', t)
    if not m:
        return False
    num, unit = int(m.group(1)), m.group(2)
    if unit in ("د", "دقيقة", "min"):
        return True
    if unit in ("س", "ساعة", "hour"):
        return num < max_hours
    if unit in ("ي", "sec", "ثانية"):
        return True
    return False

def load_commented_log():
    if os.path.exists(COMMENTED_LOG_FILE):
        with open(COMMENTED_LOG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"commented": [], "today_count": 0, "today_date": ""}

def save_commented_log(log):
    with open(COMMENTED_LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)

def normalize_url(url):
    if "?" in url:
        url = url.split("?")[0]
    return url

def extract_post_id(url):
    m = re.search(r'/(\d+)/?$', url)
    if m:
        return m.group(1)
    m = re.search(r'/(\d+)/', url)
    return m.group(1) if m else url

def normalize_label(raw):
    cleaned = raw.strip().upper()
    for word in ("YES", "NO", "NEUTRAL"):
        if word in cleaned:
            return word
    return "NEUTRAL"


def check_login_status(page):
    """التحقق من صلاحية الكوكيز"""
    try:
        # البحث عن عناصر تشير إلى صفحة تسجيل الدخول
        login_indicators = [
            'input[name="email"]',
            'input[name="pass"]',
            'button[name="login"]',
        ]
        for selector in login_indicators:
            if page.locator(selector).count() > 0:
                print("❌ الكوكيز غير صالحة (ظهرت صفحة تسجيل الدخول)")
                send_login_alert_telegram()
                return False
        return True
    except Exception as e:
        print(f"⚠️ خطأ في التحقق من الكوكيز: {e}")
        return True

def send_login_alert_telegram():
    """إرسال إشعار تيليجرام عند فشل الكوكيز"""
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
    
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID or "YOUR_" in str(TELEGRAM_BOT_TOKEN):
        return
    
    try:
        api_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        message = (
            "🚨 *تنبيه عاجل من KadrX Bot*\n\n"
            "⚠️ *كوكيز فيسبوك انتهت صلاحيتها!*\n\n"
            "البوت توقف عن العمل. يرجى تحديث الكوكيز في ملف `.env` وإعادة التشغيل."
        )
        payload = {
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "parse_mode": "Markdown"
        }
        requests.post(api_url, json=payload, timeout=10)
        print("📱 تم إرسال تنبيه الكوكيز لتيليجرام")
    except Exception as e:
        print(f"⚠️ فشل إرسال تنبيه الكوكيز: {e}")

def bust_cache_url(url):
    """إضافة معاملات لمنع الكاش"""
    separator = "&" if "?" in url else "?"
    return url + separator + "_rdc=1&_rdr"

# =====================================================================
# اختبار صحة النموذج
# =====================================================================
print("=" * 70)
print("🧪 اختبار صحة النموذج")
print("=" * 70)

test_post = "يلزمنا عمال و عاملات بنات امبلاج خياطة في حي الشعار سد الوز لتفصيل عبر الرقم 0953367680"
try:
    test_resp = groq.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": test_post},
        ],
        temperature=0,
        max_completion_tokens=200,
        reasoning_effort="low",
    )
    test_raw = (test_resp.choices[0].message.content or "").strip()
    test_label = normalize_label(test_raw)
    print(f"✅ النموذج شغال | رد: '{test_raw}' | تصنيف: {test_label}")
    if test_label != "YES":
        print("⚠️ تنبيه: نص واضح أعطى نتيجة غير YES")
except Exception as e:
    print(f"❌ خطأ في النموذج: {e}")
    exit(1)

# =====================================================================
# المرحلة 1: الاستخراج (v4: Multi-Group + Cache Busting)
# =====================================================================
print("\n" + "=" * 70)
print("🔍 المرحلة 1: استخراج المنشورات")
print("=" * 70)

cookies = parse_cookies(cookie_str)
DESKTOP_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

all_posts = []

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        user_agent=DESKTOP_UA,
        viewport={"width": 1920, "height": 1080}
    )
    context.add_cookies(cookies)
    page = context.new_page()

    for group in enabled_groups:
        group_name = group.get("name", "مجموعة")
        group_url = group.get("url", "")
        
        print(f"\n{'='*70}")
        print(f"📂 المجموعة: {group_name}")
        print(f"{'='*70}")
        
        try:
            # 🚀 Cache Busting: إضافة معاملات لمنع الكاش
            fresh_url = bust_cache_url(group_url)
            print(f"⏱️ فتح المجموعة (تحميل جديد + Cache Busting)...")
            page.goto(fresh_url, wait_until="load", timeout=30000)
            page.wait_for_timeout(4000)

            # 🔄 تحديث الخلاصة: زر "منشورات جديدة" إذا ظهر
            try:
                new_btn = page.get_by_role("button", name=re.compile("منشورات جديدة|See new posts|أحدث المنشورات"))
                if new_btn.count() > 0:
                    new_btn.first.click()
                    print("🔄 تم ضغط زر تحديث الخلاصة")
                    page.wait_for_timeout(3000)
                else:
                    print("ℹ️ زر التحديث غير ظاهر (الخلاصة جديدة بالفعل)")
            except Exception:
                pass

            # 📜 تمرير ذكي: يتوقف عند الحد الأقصى أو 10 تمريرات
            print(f"📜 تحميل المنشورات (حد أقصى {MAX_POSTS_PER_GROUP})...")
            for i in range(10):
                count = page.locator('div[role="article"]').count()
                if count >= MAX_POSTS_PER_GROUP:
                    print(f"   وصلنا للحد ({count} منشور)")
                    break
                page.mouse.wheel(0, 2000)
                page.wait_for_timeout(random.uniform(2500, 3500))

            articles = page.locator('div[role="article"]')
            total_found = articles.count()
            n = min(total_found, MAX_POSTS_PER_GROUP)
            print(f"✅ المكتشف: {total_found} | سيفحص الأحدث: {n}")

            group_posts = []
            for i in range(n):
                art = articles.nth(i)

                tl = art.locator('a[href*="/posts/"], a[href*="/permalink/"]').first
                if tl.count() == 0:
                    continue

                href = tl.get_attribute("href") or ""
                time_txt = tl.inner_text().strip() or "؟"
                clean_url = normalize_url(href)
                post_id = extract_post_id(clean_url)

                original_text = art.inner_text().replace("\n", " ").strip()

                imgs = art.locator('img[src*="scontent"]')
                img_n = imgs.count()
                image_urls = []
                for j in range(img_n):
                    src = imgs.nth(j).get_attribute("src") or ""
                    if src and "scontent" in src and "emoji" not in src:
                        image_urls.append(src)

                group_posts.append({
                    "index": i,
                    "post_id": post_id,
                    "time": time_txt,
                    "url": clean_url,
                    "original_text": original_text,
                    "image_count": img_n,
                    "image_urls": image_urls,
                    "ocr_texts": [],
                    "group_name": group_name,
                })

            all_posts.extend(group_posts)
            print(f"✅ استخرجنا {len(group_posts)} منشور من {group_name}")

        except Exception as e:
            print(f"❌ خطأ في المجموعة {group_name}: {e}")
            try:
                page.screenshot(path=f"error_group_{group_name}.png")
            except:
                pass
            continue

    browser.close()

print(f"\n{'='*70}")
print(f"✅ إجمالي المنشورات المستخرجة: {len(all_posts)}")
print(f"{'='*70}")

# =====================================================================
# المرحلة 1.5: OCR
# =====================================================================
print("\n🖼️ المرحلة 1.5: OCR للصور...")
for p in all_posts:
    if p["image_urls"]:
        print(f"   منشور {p['index']} من {p['group_name']} ({p['time']}): {len(p['image_urls'])} صورة")
        for url in p["image_urls"]:
            ocr = ocr_image(url)
            if ocr and len(ocr) > 5 and not ocr.startswith("[OCR_ERROR"):
                p["ocr_texts"].append(ocr)
                print(f"      ✅ OCR: {len(ocr)} حرف")
            time.sleep(random.uniform(0.5, 1.5))

# =====================================================================
# المرحلة 2: الفلترة
# =====================================================================
print("\n" + "=" * 70)
print("⏱️ المرحلة 2: الفلترة")
print("=" * 70)

recent = [p for p in all_posts if is_within_hours(p["time"], MAX_AGE_HOURS)]
print(f"✅ ضمن آخر {MAX_AGE_HOURS} ساعة: {len(recent)} / {len(all_posts)}")

log = load_commented_log()
today = datetime.now().strftime("%Y-%m-%d")
if log.get("today_date") != today:
    log["today_count"] = 0
    log["today_date"] = today

cutoff = (datetime.now() - timedelta(days=7)).isoformat()
log["commented"] = [e for e in log.get("commented", []) if e.get("timestamp", "") > cutoff]

already_commented = {e["post_id"] for e in log.get("commented", [])}
not_commented = [p for p in recent if p["post_id"] not in already_commented]
print(f"✅ لم يُعلق عليها: {len(not_commented)} / {len(recent)}")

for p in not_commented:
    parts = [p["original_text"]]
    if p["ocr_texts"]:
        parts.extend(p["ocr_texts"])
    p["combined_text"] = " ".join(parts).strip()

valid_posts = [p for p in not_commented if len(p["combined_text"]) > 15]
print(f"✅ نصوص صالحة: {len(valid_posts)} / {len(not_commented)}")

# =====================================================================
# المرحلة 3: التصنيف
# =====================================================================
print("\n" + "=" * 70)
print("🤖 المرحلة 3: التصنيف")
print("=" * 70)

yes_posts = []
for i, p in enumerate(valid_posts):
    text_preview = p["combined_text"][:100].replace("\n", " ")
    print(f"\n[{i+1}/{len(valid_posts)}] التصنيف - {p['group_name']} ({p['time']})")
    print(f"   النص: {text_preview}...")
    if p["image_count"] > 0:
        print(f"   📷 صور: {p['image_count']} | OCR: {len(p['ocr_texts'])}")

    try:
        resp = groq.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": p["combined_text"]},
            ],
            temperature=0,
            max_completion_tokens=200,
            reasoning_effort="low",
        )
        raw = resp.choices[0].message.content or ""
        label = normalize_label(raw)

        print(f"   📨 الرد الخام: '{raw.strip()[:80]}'")
        print(f"   🏷️ التصنيف: {label}")

        p["classification"] = label
        p["raw_response"] = raw.strip()

        if label == "YES":
            yes_posts.append(p)
            print(f"   ✅ أضيف لـ YES")

        wait = random.uniform(3, 7)
        print(f"   ⏳ انتظار {wait:.1f} ثانية...")
        time.sleep(wait)

    except Exception as e:
        print(f"   ❌ خطأ: {e}")
        p["classification"] = "ERROR"

# =====================================================================
# المرحلة 4: سقف الأمان
# =====================================================================
print("\n" + "=" * 70)
print("🛡️ المرحلة 4: سقف الأمان")
print("=" * 70)

if len(yes_posts) > MAX_COMMENTS_PER_RUN:
    print(f"⚠️ تقليص: {len(yes_posts)} → {MAX_COMMENTS_PER_RUN}")
    yes_posts = yes_posts[:MAX_COMMENTS_PER_RUN]

remaining_today = max(0, MAX_COMMENTS_PER_DAY - log["today_count"])
if len(yes_posts) > remaining_today:
    print(f"⚠️ السقف اليومي: {remaining_today}")
    yes_posts = yes_posts[:remaining_today]

print(f"✅ YES النهائي: {len(yes_posts)}")

# =====================================================================
# المرحلة 5: الحفظ
# =====================================================================
print("\n" + "=" * 70)
print("💾 المرحلة 5: الحفظ")
print("=" * 70)

posts_to_save = [{k: v for k, v in p.items() if k != "image_urls"} for p in valid_posts]
yes_to_save = [{k: v for k, v in p.items() if k != "image_urls"} for p in yes_posts]

with open(CLASSIFIED_ALL_FILE, "w", encoding="utf-8") as f:
    json.dump(posts_to_save, f, ensure_ascii=False, indent=2)
with open(YES_POSTS_FILE, "w", encoding="utf-8") as f:
    json.dump(yes_to_save, f, ensure_ascii=False, indent=2)

print(f"✅ {CLASSIFIED_ALL_FILE}: {len(posts_to_save)} منشور")
print(f"✅ {YES_POSTS_FILE}: {len(yes_to_save)} منشور YES")

# =====================================================================
# التقرير النهائي
# =====================================================================
print("\n" + "=" * 70)
print("📊 التقرير النهائي")
print("=" * 70)
print(f"📝 المستخرج (الأحدث): {len(all_posts)}")
print(f"⏱️ ضمن {MAX_AGE_HOURS} ساعة: {len(recent)}")
print(f"✅ صالح: {len(valid_posts)}")
print(f"🏷️ YES: {sum(1 for p in valid_posts if p.get('classification') == 'YES')} | NO: {sum(1 for p in valid_posts if p.get('classification') == 'NO')} | NEUTRAL: {sum(1 for p in valid_posts if p.get('classification') == 'NEUTRAL')} | ERROR: {sum(1 for p in valid_posts if p.get('classification') == 'ERROR')}")

if yes_posts:
    print(f"\n📋 منشورات YES ({len(yes_posts)}):")
    for p in yes_posts:
        print(f"  • [{p['group_name']}] [{p['time']}] {p['url'][:70]}")
    print(f"\n🚀 جاهز لـ commenter.py")
else:
    print("\n⚠️ لا توجد منشورات YES")

print("=" * 70)
