import re, json

with open("a11y_scrolled.yaml", "r", encoding="utf-8") as f:
    snap = f.read()

chunks = re.split(r'- button "(?:صورة ملف|قصة لم تتم مشاهدتها من)', snap)
chunks = chunks[1:]

time_prefix = re.compile(r'^[‏\s]*\d+\s*[دسي][‏\s]*(?:[^\w\s]{1,3}[‏\s]*)*')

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
        if not cleaned:
            continue
        if "اكتب تعليقًا" in cleaned or "اكتب إجابة" in cleaned:
            continue
        if cleaned == "•":
            continue
        if re.fullmatch(r'[\d٠-٩]+', cleaned):
            continue
        body_texts.append(cleaned)

    post_text = body_texts[0] if body_texts else None

    image_alts = re.findall(r'img "(قد تكون[^"]+)"', chunk)

    posts.append({
        "author": author,
        "time": post_time,
        "text": post_text,
        "image_count": len(image_alts),
        "image_alts": image_alts,
    })

with open("parsed_posts.json", "w", encoding="utf-8") as f:
    json.dump(posts, f, ensure_ascii=False, indent=2)

print(f"=== إجمالي المنشورات: {len(posts)} ===")
for i, p in enumerate(posts):
    print(f"\n--- منشور {i} ---")
    print("الناشر:", p["author"])
    print("الوقت:", p["time"])
    print("النص:", (p["text"][:120] + "...") if p["text"] and len(p["text"]) > 120 else p["text"])
    print("عدد الصور:", p["image_count"])
