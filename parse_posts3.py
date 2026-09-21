import re, json

with open("a11y_scrolled.yaml", "r", encoding="utf-8") as f:
    snap = f.read()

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
    if unit == "ي":
        return False
    return False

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

    posts.append({
        "author": author,
        "time": post_time,
        "within_24h": is_within_24h(post_time),
        "text": post_text,
        "image_count": len(image_alts),
    })

recent_posts = [p for p in posts if p["within_24h"]][:10]

with open("parsed_posts.json", "w", encoding="utf-8") as f:
    json.dump(recent_posts, f, ensure_ascii=False, indent=2)

print(f"=== إجمالي المكتشف: {len(posts)} | ضمن 24 ساعة: {sum(p['within_24h'] for p in posts)} | بعد سقف 10: {len(recent_posts)} ===")
for i, p in enumerate(recent_posts):
    print(f"\n--- {i} | {p['author']} | {p['time']} ---")
    print("النص:", (p["text"][:100] + "...") if p["text"] and len(p["text"]) > 100 else p["text"])
    print("صور:", p["image_count"])
