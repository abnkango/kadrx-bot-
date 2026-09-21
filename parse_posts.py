import os, re, json
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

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
    browser.close()

# نقسم النص على فاصل بداية كل منشور
chunks = re.split(r'- button "(?:صورة ملف|قصة لم تتم مشاهدتها من)', snap)
chunks = chunks[1:]  # أول قطعة قبل أول منشور، نتجاهلها

posts = []
for chunk in chunks:
    author_match = re.search(r'link "([^"]+)"', chunk)
    author = author_match.group(1) if author_match else None

    time_match = re.search(r'text: [‏]*‏(\d+ [دسي])[‏]*', chunk)
    post_time = time_match.group(1) if time_match else None

    # النص الفعلي للمنشور: أول سطر "text:" بعد سطر الوقت وقبل أي "button" تفاعل
    text_lines = re.findall(r'- text: (.+)', chunk)
    # نستبعد الأسطر اللي هي مجرد وقت أو "•" أو "اكتب تعليقا"
    body_texts = [
        t for t in text_lines
        if not re.match(r'^[‏]*‏\d+ [دسي][‏]*', t)
        and "اكتب تعليقًا" not in t
        and "اكتب إجابة" not in t
        and t.strip() != "•"
    ]
    post_text = body_texts[0] if body_texts else None

    image_alts = re.findall(r'img "(قد تكون[^"]+)"', chunk)
    has_generic_images = len(re.findall(r'^\s*- img\s*$', chunk, re.MULTILINE))

    posts.append({
        "author": author,
        "time": post_time,
        "text": post_text,
        "image_count": len(image_alts),
        "image_alts": image_alts,
    })

with open("parsed_posts.json", "w", encoding="utf-8") as f:
    json.dump(posts, f, ensure_ascii=False, indent=2)

print(f"=== إجمالي المنشورات المكتشفة: {len(posts)} ===")
for i, p in enumerate(posts):
    print(f"\n--- منشور {i} ---")
    print("الناشر:", p["author"])
    print("الوقت:", p["time"])
    print("النص:", (p["text"][:100] + "...") if p["text"] and len(p["text"]) > 100 else p["text"])
    print("عدد الصور (بها alt-text):", p["image_count"])
