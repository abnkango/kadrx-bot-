import os, json, random
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))
whatsapp = os.getenv("WHATSAPP_NUMBER")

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
NEUTRAL = unclear / cannot decide
"""

COMMENT_TEMPLATES = [
    f"مرحباً! لاحظنا إنكم بتدوروا على عمال. منصة KadrX بتجمع أصحاب العمل مع العمال بسوريا — تواصلوا مع فريق الدعم عبر واتساب وبنساعدكم توصلوا لعمال مناسبين: {whatsapp}",
    f"أهلين، إذا بتحتاجوا أيدي عاملة، KadrX منصة بتربط أصحاب العمل بالعمال بسوريا. راسلونا على واتساب وفريق الدعم بيرجعلكم: {whatsapp}",
    f"للي بيدوروا على عمال: في منصة اسمها KadrX مختصة بربط أصحاب العمل بالعمال بسوريا. تواصل واتساب مع الدعم: {whatsapp}",
    f"يمكن تفيدكم: KadrX منصة سورية بتساعد أصحاب العمل يلاقوا عمال، وبتساعد العمال يلاقوا شغل. للتواصل مع الدعم واتساب: {whatsapp}",
    f"سلام عليكم، شفنا إنكم محتاجين عمال. فريق دعم KadrX جاهز يساعدكم — راسلونا واتساب: {whatsapp}",
    f"KadrX بتربط أصحاب العمل والعمال ببعض بسوريا. إذا بتحتاجوا عمال تواصلوا مع الدعم عبر واتساب وبنساعدكم: {whatsapp}",
    f"ملاحظة بسيطة: في منصة KadrX بتسهّل عملية إيجاد عمال لأصحاب العمل بسوريا. للتفاصيل واتساب فريق الدعم: {whatsapp}",
    f"إذا التوظيف مستمر، جربوا KadrX — منصة بتربط أصحاب العمل بالعمال. الدعم متوفر عبر واتساب: {whatsapp}",
    f"أهلاً، KadrX منصة سورية لربط أصحاب العمل بالعمال المناسبين. راسلوا فريق الدعم واتساب للمساعدة: {whatsapp}",
    f"بخصوص العمال المطلوبين، منصة KadrX ممكن تفيدكم بإيجادهم. تواصلوا مع الدعم عبر واتساب: {whatsapp}",
]

def normalize_label(raw):
    cleaned = raw.strip().upper()
    for word in ("YES", "NO", "NEUTRAL"):
        if word in cleaned:
            return word
    return "NEUTRAL"

with open("parsed_posts.json", "r", encoding="utf-8") as f:
    posts = json.load(f)

results = []
for p in posts:
    if not p.get("text"):
        p["classification"] = "SKIPPED_NO_TEXT_YET"
        results.append(p)

# حفظ النتائج المصنفة
with open("classified_posts.json", "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
print("✅ تم حفظ التصنيفات في classified_posts.json")
        continue

    resp = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": p["text"]},
        ],
        temperature=0,
        max_completion_tokens=200,
        reasoning_effort="low",
    )
    raw = resp.choices[0].message.content or ""
    label = normalize_label(raw)
    if raw.strip().upper() not in ("YES", "NO", "NEUTRAL"):
        print(f"⚠️  إجابة غير نظيفة من الموديل: '{raw.strip()[:80]}' -> تم تفسيرها كـ {label}")
    p["classification"] = label
    results.append(p)

# حفظ النتائج المصنفة
with open("classified_posts.json", "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
print("✅ تم حفظ التصنيفات في classified_posts.json")

print("\n=== نتائج التصنيف ===")
for p in results:
    print(f"\n[{p['classification']}] {p['author']} ({p['time']})")
    print("النص:", (p['text'][:100] + '...') if p.get('text') and len(p['text']) > 100 else p.get('text'))
    if p["classification"] == "YES":
        comment = random.choice(COMMENT_TEMPLATES)
        print("💬 التعليق المقترح (dry-run، ما تم نشره):")
        print(comment)
