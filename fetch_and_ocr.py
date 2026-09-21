import os, re, json, requests
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from PIL import Image
import pytesseract
from io import BytesIO

load_dotenv()
cookie_str = os.getenv("FB_COOKIE")
group_url = os.getenv("GROUP_URL")

cookies = []
for part in cookie_str.split(";"):
    part = part.strip()
    if "=" in part:
        name, value = part.split("=", 1)
        cookies.append({"name": name.strip(), "value": value.strip(), "domain": ".facebook.com", "path": "/"})

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36"
    )
    context.add_cookies(cookies)
    page = context.new_page()
    page.goto(group_url, wait_until="load", timeout=30000)
    page.wait_for_timeout(3000)
    for i in range(6):
        page.mouse.wheel(0, 2000)
        page.wait_for_timeout(2000)
    snap = page.locator("body").aria_snapshot()
    html = page.content()
    browser.close()

with open("a11y_scrolled.yaml", "w", encoding="utf-8") as f:
    f.write(snap)

# بناء خريطة alt-text -> رابط الصورة من HTML
alt_to_src = {}
for m in re.finditer(r'<img src="([^"]+)"[^>]*alt="(قد تكون[^"]+)"', html):
    src, alt = m.group(1), m.group(2)
    src = src.replace("&amp;", "&")
    alt_to_src[alt] = src

print(f"تم استخراج {len(alt_to_src)} رابط صورة")

# تحليل المنشورات (نفس منطق parse_posts3)
chunks = re.split(r'- button "(?:صورة ملف|قصة لم تتم مشاهدتها من)', snap)
chunks = chunks[1:]
time_prefix = re.compile(r'^[‏\s]*\d+\s*[دسي][‏\s]*(?:[^\w\s]{1,3}[‏\s]*)*')

def is_within_24h(time_str):
    if not time_str:
        return False
    match = re.match(r'(\d+)\s*([دسي])', time_str)
    if not match:
        return False
    num, unit = int(match.group(1)), match.group(2)
    if unit == "د":
        return True
    if unit == "س":
        return num < 24
    return False

def ocr_image(url):
    try:
        resp = requests.get(url, timeout=15)
        img = Image.open(BytesIO(resp.content))
        text = pytesseract.image_to_string(img, lang="ara+eng")
        return text.strip()
    except Exception as e:
        return f"[OCR_ERROR: {e}]"

posts = []
for chunk in chunks:
    author_match = re.search(r'link "([^"]+)"', chunk)
    author = author_match.group(1) if author_match else None

    time_match = re.search(r'(\d+)\s*([دسي])', chunk)
    post_time = f"{time_match.group(1)} {time_match.group(2)}" if time_match else None

    text_lines = re.findall(r'- text: "?(.+?)"?$', chunk, re.MULTILINE)
    body_texts = []
    for t in text_lines:
        cleaned = time_prefix.sub('', t).strip()
        if not cleaned or "اكتب تعليقًا" in cleaned or "اكتب إجابة" in cleaned or cleaned == "•":
            continue
        if re.fullmatch(r'[\d٠-٩]+', cleaned):
            continue
        body_texts.append(cleaned)
    post_text = body_texts[0] if body_texts else None

    image_alts = re.findall(r'img "(قد تكون[^"]+)"', chunk)

    ocr_texts = []
    for alt in image_alts:
        src = alt_to_src.get(alt)
        if src:
            ocr_result = ocr_image(src)
            if ocr_result:
                ocr_texts.append(ocr_result)

    combined_text = post_text or ""
    if ocr_texts:
        combined_text = (combined_text + " " + " ".join(ocr_texts)).strip()

    posts.append({
        "author": author,
        "time": post_time,
        "within_24h": is_within_24h(post_time),
        "original_text": post_text,
        "ocr_text": " ".join(ocr_texts) if ocr_texts else None,
        "text": combined_text if combined_text else None,
        "image_count": len(image_alts),
    })

recent_posts = [p for p in posts if p["within_24h"]][:10]

with open("parsed_posts.json", "w", encoding="utf-8") as f:
    json.dump(recent_posts, f, ensure_ascii=False, indent=2)

print(f"\n=== إجمالي: {len(posts)} | ضمن 24 ساعة: {sum(p['within_24h'] for p in posts)} | بعد سقف 10: {len(recent_posts)} ===")
for i, p in enumerate(recent_posts):
    print(f"\n--- {i} | {p['author']} | {p['time']} ---")
    print("نص أصلي:", p['original_text'])
    print("نص OCR:", (p['ocr_text'][:150] + '...') if p['ocr_text'] and len(p['ocr_text']) > 150 else p['ocr_text'])
