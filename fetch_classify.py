"""
KadrX Bot - السكريبت الأول: استخراج وتصنيف (v3)
================================================
الجديد في v3:
  • تحديث الخلاصة: ضغط زر "منشورات جديدة" إذا ظهر
  • دعم وقت "الآن" (منشورات الثواني)
  • حد أقصى 15 منشور الأحدث لكل مجموعة + تمرير ذكي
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
MAX_POSTS_PER_GROUP = 15       # حد أقصى: الأحدث 15 منشور
MAX_COMMENTS_PER_RUN = 5
MAX_COMMENTS_PER_DAY = 15
COMMENTED_LOG_FILE = "commented_log.json"
CLASSIFIED_ALL_FILE = "classified_all.json"
YES_POSTS_FILE = "yes_posts.json"

load_dotenv()
cookie_str = os.getenv("FB_COOKIE")
group_url = os.getenv("GROUP_URL")
groq_key = os.getenv("GROQ_API_KEY")

if not all([cookie_str, group_url, groq_key]):
    print("❌ خطأ: متغيرات ناقصة في .env")
    exit(1)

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

def is_within_24h(time_str):
    """يدعم: الآن / ثواني / دقائق / ساعات (< 24)"""
    t = time_str.strip()
    # منشورات الثواني: "الآن" أو "now"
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
        return num < 24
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
# المرحلة 1: الاستخراج (v3: تحديث + حد 15)
# =====================================================================
print("\n" + "=" * 70)
print("🔍 المرحلة 1: استخراج المنشورات")
print("=" * 70)

cookies = parse_cookies(cookie_str)
DESKTOP_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        user_agent=DESKTOP_UA,
        viewport={"width": 1920, "height": 1080}
    )
    context.add_cookies(cookies)
    page = context.new_page()
    
    print(f"⏱️ فتح المجموعة (تحميل جديد)...")
    page.goto(group_url, wait_until="load", timeout=30000)
    page.wait_for_timeout(3000)
    
    # 🔄 تحديث الخلاصة: زر "منشورات جديدة" إذا ظهر
    try:
        new_btn = page.get_by_role("button", name=re.compile("منشورات جديدة|See new posts|أحدث المنشورات"))
        if new_btn.count() > 0:
            new_btn.first.click()
            print("🔄 تم ضغط زر تحديث الخلاصة")
            page.wait_for_timeout(3000)
    except Exception:
        pass
    
    # 📜 تمرير ذكي: يتوقف عند 15 منشور أو 10 تمريرات
    print(f"📜 تحميل المنشورات (حد أقصى {MAX_POSTS_PER_GROUP})...")
    for i in range(10):
        count = page.locator('div[role="article"]').count()
        if count >= MAX_POSTS_PER_GROUP:
            print(f"   وصلنا للحد ({count} منشور)")
            break
        page.mouse.wheel(0, 2000)
        page.wait_for_timeout(random.uniform(1.5, 2.5))
    
    articles = page.locator('div[role="article"]')
    total_found = articles.count()
    n = min(total_found, MAX_POSTS_PER_GROUP)
    print(f"✅ المكتشف: {total_found} | سيفحص الأحدث: {n}")
    
    posts = []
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
        
        posts.append({
            "index": i,
            "post_id": post_id,
            "time": time_txt,
            "url": clean_url,
            "original_text": original_text,
            "image_count": img_n,
            "image_urls": image_urls,
            "ocr_texts": [],
        })
    
    browser.close()

print(f"\n✅ المنشورات الصالحة: {len(posts)}")

# =====================================================================
# المرحلة 1.5: OCR
# =====================================================================
print("\n🖼️ المرحلة 1.5: OCR للصور...")
for p in posts:
    if p["image_urls"]:
        print(f"   منشور {p['index']} ({p['time']}): {len(p['image_urls'])} صورة")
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

recent = [p for p in posts if is_within_24h(p["time"])]
print(f"✅ ضمن آخر 24 ساعة: {len(recent)} / {len(posts)}")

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
    print(f"\n[{i+1}/{len(valid_posts)}] التصنيف - {p['time']}")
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
print(f"📝 المستخرج (الأحدث): {len(posts)} / حد {MAX_POSTS_PER_GROUP}")
print(f"⏱️ ضمن 24 ساعة: {len(recent)}")
print(f"✅ صالح: {len(valid_posts)}")
print(f"🏷️ YES: {sum(1 for p in valid_posts if p.get('classification') == 'YES')} | NO: {sum(1 for p in valid_posts if p.get('classification') == 'NO')} | NEUTRAL: {sum(1 for p in valid_posts if p.get('classification') == 'NEUTRAL')} | ERROR: {sum(1 for p in valid_posts if p.get('classification') == 'ERROR')}")

if yes_posts:
    print(f"\n📋 منشورات YES ({len(yes_posts)}):")
    for p in yes_posts:
        print(f"  • [{p['time']}] {p['url'][:70]}")
    print(f"\n🚀 جاهز لـ commenter.py")
else:
    print("\n⚠️ لا توجد منشورات YES")

print("=" * 70)
