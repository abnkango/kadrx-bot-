"""
KadrX Bot - نسخة موحّدة (v6): جمع + تصنيف + تعليق في نفس الجلسة
DRY_RUN=1 python bot.py  -> يطبع فقط، لا ينشر شيئاً
"""

import os, re, json, time, random, hashlib, requests, sys
from datetime import datetime, timedelta
from io import BytesIO
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from groq import Groq
from PIL import Image
import pytesseract

GROUPS_FILE = "groups.json"
COMMENTED_LOG_FILE = "commented_log.json"
MAX_COMMENTS_PER_RUN = 150
MAX_COMMENTS_PER_DAY = 150
MAX_SCROLLS = 40
STAGNANT_LIMIT = 4
DESKTOP_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
DRY_RUN = os.getenv("DRY_RUN") == "1"

COMMENT_TEMPLATES = [
    "مرحبا، إذا لسا عم تدور تواصل معي عالواتساب وبنشوف شو ممكن نساعدك\n0997602953",
    "شفت منشورك، عنا ناس بتدور على نفس الشي. ابعتلي واتساب وقلي تفاصيل اكتر\n0997602953",
    "احنا منربط الناس يلي بتدور على شغل مع اصحاب العمل من دون اي مقابل، اذا حابب تواصل\n0997602953",
    "ممكن اساعدك تلاقي حل اسرع، ارسل واتساب وقلي شو بتحتاج بالضبط\n0997602953",
    "اذا الموضوع لسا قائم راسلني عالواتساب وبنحاول نرتب شي\n0997602953",
    "عنا خبرة بهيك طلبات، تواصل معنا وبنشوف نقدر نساعد ولا لا\n0997602953",
    "تقدر تواصل معي عالخاص او واتساب، بعطيك تفاصيل اكتر\n0997602953",
    "منساعد اللي بيدور على شغل واللي بيدور على عمال، خدمة مجانية\n0997602953",
    "شكله موضوع مهم، ارسللي واتساب ونحكي بالتفصيل\n0997602953",
    "جرب تواصل معنا، يمكن نلاقيلك حل ولا يضرك تجرب\n0997602953",
]
SIGNATURE = "0997602953"

SYSTEM_PROMPT = """You are a classifier for posts from Syrian Facebook job-related groups (Syrian/Aleppo dialect Arabic), for KadrX, a platform connecting employers with workers in Syria.

Task: decide if this post is related to employment — either an EMPLOYER looking to hire, OR a PERSON looking for a job.

Classify as YES if:
- An employer/business is looking for workers/employees ("يلزمنا", "مطلوب عمال", "بدنا موظفين", "فرصة عمل" offered by employer)
- A person is looking for a job for themselves or a family member ("بدي شغل", "عم دور على عمل", "محتاجة وظيفة", "ابحث عن فرصة عمل")

Classify as NO if:
- Post is completely unrelated to employment (sale ads, general services, WhatsApp channel invites, social posts)

Classify as NEUTRAL if:
- Post seems employment-related but intent is unclear

Respond with EXACTLY ONE WORD, in English, nothing else, no punctuation, no explanation:
YES
NO
NEUTRAL

YES = employer seeking workers OR person seeking a job
NO = not employment-related at all
NEUTRAL = employment-related but unclear intent"""

EXTRACT_ONE = """
(el) => {
  const msg = el.querySelector('div[data-ad-preview="message"], div[data-ad-comet-preview="message"]');
  let body = msg ? msg.innerText : "";
  if (!body) {
    for (const d of el.querySelectorAll('div[dir="auto"]')) {
      const t = d.innerText || "";
      if (t.length > body.length) body = t;
    }
  }
  const imgs = [...el.querySelectorAll('img[src*="scontent"]')]
    .filter(i => i.naturalWidth >= 200 && !i.src.includes("emoji"))
    .map(i => i.src);
  const aria = el.getAttribute('aria-label') || '';
  const nested = !!(el.parentElement && el.parentElement.closest('div[role="article"]'));
  return {body, imgs, aria, nested};
}
"""

CLICK_SEE_MORE = """
() => {
  document.querySelectorAll('div[role="button"], span[role="button"]').forEach(el => {
    const t = (el.innerText || '').trim();
    if (t === 'See more' || t === 'عرض المزيد') el.click();
  });
}
"""

load_dotenv()
cookie_str = os.getenv("FB_COOKIE")
groq_key = os.getenv("GROQ_API_KEY")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

if not all([cookie_str, groq_key]):
    print("❌ خطأ: متغيرات ناقصة في .env")
    sys.exit(1)

if not os.path.exists(GROUPS_FILE):
    print(f"❌ الملف غير موجود: {GROUPS_FILE}")
    sys.exit(1)

with open(GROUPS_FILE, "r", encoding="utf-8") as f:
    groups_config = json.load(f)

enabled_groups = [g for g in groups_config.get("groups", []) if g.get("enabled", True)]
settings = groups_config.get("settings", {})
MAX_POSTS_PER_GROUP = settings.get("max_posts_per_group", 30)

if not enabled_groups:
    print("⚠️ لا توجد مجموعات مفعلة في groups.json")
    sys.exit(0)

groq = Groq(api_key=groq_key)


def parse_cookies(cookie_str):
    cookies = []
    for part in cookie_str.split(";"):
        part = part.strip()
        if "=" in part:
            name, value = part.split("=", 1)
            cookies.append({"name": name.strip(), "value": value.strip(),
                             "domain": ".facebook.com", "path": "/"})
    return cookies


def make_post_id(body, imgs):
    norm = re.sub(r"\s+", " ", body).strip()[:120]
    if not norm and imgs:
        norm = "img:" + imgs[0].split("?")[0]
    return "h_" + hashlib.sha1(norm.encode("utf-8")).hexdigest()[:16]


def logged_out(page):
    for sel in ('input[name="email"]', 'input[name="pass"]', 'button[name="login"]'):
        if page.locator(sel).count() > 0:
            return True
    return False


def normalize_label(raw):
    cleaned = (raw or "").strip().upper()
    words = re.findall(r"[A-Z]+", cleaned)
    for word in ("YES", "NO", "NEUTRAL"):
        if word in words:
            return word
    return "NEUTRAL"


def ocr_image(url):
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0"}
        resp = requests.get(url, headers=headers, timeout=15)
        img = Image.open(BytesIO(resp.content))
        text = pytesseract.image_to_string(img, lang="ara+eng")
        return text.strip()
    except Exception as e:
        return f"[OCR_ERROR: {e}]"


def load_commented_log():
    if os.path.exists(COMMENTED_LOG_FILE):
        with open(COMMENTED_LOG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"commented": [], "today_count": 0, "today_date": ""}


def save_commented_log(log):
    with open(COMMENTED_LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)


def refresh_daily_counter(log):
    today = datetime.now().strftime("%Y-%m-%d")
    if log.get("today_date") != today:
        log["today_count"] = 0
        log["today_date"] = today
        log["commented"] = []
    return log


def add_to_log(log, post_id, comment_text, group_name):
    log["commented"].append({
        "post_id": post_id, "group_name": group_name,
        "comment_text": comment_text, "timestamp": datetime.now().isoformat()
    })
    log["today_count"] = log.get("today_count", 0) + 1
    return log


def send_login_alert_telegram():
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID or "YOUR_" in str(TELEGRAM_BOT_TOKEN):
        return
    try:
        api_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        message = ("🚨 *تنبيه عاجل من KadrX Bot*\n\n⚠️ *كوكيز فيسبوك انتهت صلاحيتها!*\n\n"
                    "البوت توقف عن العمل. يرجى تحديث الكوكيز في ملف `.env` وإعادة التشغيل.")
        requests.post(api_url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "Markdown"}, timeout=10)
    except Exception as e:
        print(f"⚠️ فشل إرسال تنبيه الكوكيز: {e}")


def send_group_summary_telegram(group_name, count, texts):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID or "YOUR_" in str(TELEGRAM_BOT_TOKEN):
        return
    try:
        api_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        message = f"✅ انتهت الدورة على *{group_name}*\nعدد التعليقات: {count}"
        if texts:
            message += "\n\n📋 عينات من المنشورات:\n"
            for t in texts[:10]:
                message += f"• {t[:60]}\n"
        requests.post(api_url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "Markdown"}, timeout=10)
    except Exception as e:
        print(f"⚠️ خطأ في تيليجرام: {e}")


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


def classify(text):
    try:
        resp = groq.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": text}],
            temperature=0, max_completion_tokens=200, reasoning_effort="low",
        )
        raw = resp.choices[0].message.content or ""
        return normalize_label(raw), raw.strip()
    except Exception as e:
        return "NEUTRAL", f"[GROQ_ERROR: {e}]"


def comment_on_article(page, art, comment_text):
    """يكتب وينشر داخل حقل التعليق التابع للمنشور art تحديداً، ويتحقق من النشر عبر عدّ عناصر التعليقات فعلياً (بلا اعتماد على محتوى النص)."""
    art.scroll_into_view_if_needed()
    page.wait_for_timeout(random.uniform(2500, 6000))

    initial_replies = art.locator('div[role="article"]').count()

    field = art.locator('[contenteditable="true"]').first
    if field.count() == 0:
        btn = art.get_by_role("button", name=re.compile("كتابة تعليق|Comment"))
        if btn.count() > 0:
            btn.first.click()
            page.wait_for_timeout(1500)
            field = art.locator('[contenteditable="true"]').first
    if field.count() == 0:
        return False, "لم يُوجد حقل التعليق داخل هذا المنشور"

    page.keyboard.press("Escape")
    page.wait_for_timeout(500)
    try:
        field.click(timeout=8000)
    except Exception:
        print("      ⚠️ نقر عادي فشل (غطاء يعترض)، نجرب نقراً قسرياً")
        field.click(force=True, timeout=8000)
    time.sleep(random.uniform(1, 2))

    if DRY_RUN:
        print(f"   🧪 DRY_RUN — كان سيُكتب: {comment_text[:50]}...")
        return True, "dry_run"

    type_word_by_word(field, comment_text)
    time.sleep(random.uniform(1, 4))
    field.press("Enter")
    page.wait_for_timeout(4000)

    final_replies = art.locator('div[role="article"]').count()
    posted = final_replies > initial_replies
    return posted, (f"تم التحقق (عدد التعليقات: {initial_replies} → {final_replies})"
                     if posted else "لم يزد عدد التعليقات داخل المنشور")


def process_group(page, group, log):
    url = group["url"]
    url += ("&" if "?" in url else "?") + "sorting_setting=CHRONOLOGICAL"
    page.goto(url, wait_until="load", timeout=30000)
    page.wait_for_timeout(4000)
    if logged_out(page):
        raise RuntimeError("LOGIN_EXPIRED")
    page.mouse.move(960, 600)

    already = {e["post_id"] for e in log.get("commented", [])}
    handled = set()
    group_success = 0
    sample_texts = []
    prev, stagnant = -1, 0

    for scroll_i in range(MAX_SCROLLS):
        page.evaluate(CLICK_SEE_MORE)
        page.wait_for_timeout(500)

        remaining_today = MAX_COMMENTS_PER_DAY - log.get("today_count", 0)
        if remaining_today <= 0 or group_success >= MAX_COMMENTS_PER_RUN:
            print("   🛡️ وصلنا للسقف، توقف")
            break

        articles = page.locator('div[role="article"]')
        count = articles.count()
        new_count = 0
        for i in range(count):
            art = articles.nth(i)
            try:
                data = art.evaluate(EXTRACT_ONE)
            except Exception:
                continue
            if data["nested"]:
                continue
            if re.match(r"^(Comment|Reply|Answer|تعليق|رد|إجابة)", data["aria"] or "", re.I):
                continue
            body = (data["body"] or "").strip()
            imgs = data["imgs"] or []
            if not body and not imgs:
                continue
            if SIGNATURE in body:
                continue

            pid = make_post_id(body, imgs)
            if pid in handled:
                continue
            handled.add(pid)
            new_count += 1

            if pid in already:
                continue

            ocr_texts = []
            for img_url in imgs[:3]:
                t = ocr_image(img_url)
                if t and len(t) > 5 and not t.startswith("[OCR_ERROR"):
                    ocr_texts.append(t)

            combined = " ".join([body] + ocr_texts).strip()
            if len(combined) <= 15:
                continue

            label, raw = classify(combined)
            preview = combined[:70].replace("\n", " ")
            print(f"   [{pid[:10]}] {label:8s} | {preview}")

            if label not in ("YES", "NEUTRAL"):
                time.sleep(random.uniform(2, 4))
                continue

            comment_text = random.choice(COMMENT_TEMPLATES)
            ok, reason = comment_on_article(page, art, comment_text)
            if ok:
                print(f"      ✅ {reason}")
                if not DRY_RUN:
                    log = add_to_log(log, pid, comment_text, group["name"])
                    save_commented_log(log)
                group_success += 1
                sample_texts.append(body)
            else:
                print(f"      ❌ {reason}")

            time.sleep(random.uniform(45, 90))

            remaining_today = MAX_COMMENTS_PER_DAY - log.get("today_count", 0)
            if remaining_today <= 0 or group_success >= MAX_COMMENTS_PER_RUN:
                break

        print(f"   تمريرة {scroll_i + 1}: منشورات فُحصت هذه الدورة = {len(handled)}")
        if len(handled) >= MAX_POSTS_PER_GROUP:
            break
        stagnant = stagnant + 1 if new_count == 0 else 0
        if stagnant >= STAGNANT_LIMIT:
            print("   لا جديد، توقف التمرير")
            break
        page.mouse.wheel(0, random.randint(900, 2200))
        page.wait_for_timeout(random.uniform(2500, 4000))

    return group_success, sample_texts, log


if __name__ == "__main__":
    print("=" * 70)
    print(f"🚀 KadrX Bot v6 موحّد {'(DRY_RUN)' if DRY_RUN else ''}")
    print("=" * 70)

    log = refresh_daily_counter(load_commented_log())

    cookies = parse_cookies(cookie_str)
    total_success = 0

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(user_agent=DESKTOP_UA, viewport={"width": 1920, "height": 1080})
        context.add_cookies(cookies)
        page = context.new_page()

        for group in enabled_groups:
            print(f"\n📂 المجموعة: {group['name']}")
            try:
                count, samples, log = process_group(page, group, log)
                total_success += count
                print(f"✅ {group['name']}: {count} تعليق")
                send_group_summary_telegram(group["name"], count, samples)
            except RuntimeError as e:
                if str(e) == "LOGIN_EXPIRED":
                    print("❌ الكوكيز غير صالحة")
                    send_login_alert_telegram()
                    break
            except Exception as e:
                print(f"❌ خطأ في المجموعة {group['name']}: {e}")
                continue

        browser.close()

    print("\n" + "=" * 70)
    print(f"📊 إجمالي التعليقات هذه الدورة: {total_success}")
    print(f"📅 عداد اليوم: {log.get('today_count', 0)} / {MAX_COMMENTS_PER_DAY}")
    print("=" * 70)
