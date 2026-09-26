import ast, json, os, re, subprocess, sys

ok = True
def report(title, passed, detail=""):
    global ok
    mark = "✅" if passed else "❌"
    print(f"{mark} {title}" + (f" — {detail}" if detail else ""))
    if not passed:
        ok = False

def warn(title, detail=""):
    print(f"⚠️  {title}" + (f" — {detail}" if detail else ""))

print("=" * 60)
print("فحص شامل لملفات KadrX Bot")
print("=" * 60)

if os.path.exists("bot.py"):
    src = open("bot.py", encoding="utf-8").read()
    try:
        ast.parse(src)
        report("bot.py: سليم نحوياً", True)
    except SyntaxError as e:
        report("bot.py: خطأ نحوي", False, str(e))
        src = ""
else:
    report("bot.py موجود", False, "الملف غير موجود")
    src = ""

if os.path.exists("run_bot.sh"):
    r = subprocess.run(["bash", "-n", "run_bot.sh"], capture_output=True, text=True)
    report("run_bot.sh: سليم نحوياً", r.returncode == 0, r.stderr.strip())
else:
    report("run_bot.sh موجود", False)

if os.path.exists("groups.json"):
    try:
        cfg = json.load(open("groups.json", encoding="utf-8"))
        groups = cfg.get("groups", [])
        enabled = [g for g in groups if g.get("enabled", True)]
        report("groups.json: صالح", True, f"{len(groups)} مجموعة، {len(enabled)} مفعّلة")
        for g in groups:
            if not g.get("url", "").startswith("http"):
                warn("رابط مجموعة غير صالح الشكل", g.get("name", "?"))
    except Exception as e:
        report("groups.json: صالح", False, str(e))
else:
    report("groups.json موجود", False)

if os.path.exists(".env"):
    env_text = open(".env", encoding="utf-8").read()
    for key in ["FB_COOKIE", "GROQ_API_KEY"]:
        present = re.search(rf"^{key}=.+$", env_text, re.M) is not None
        report(f".env يحتوي {key}", present)
    for key in ["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"]:
        present = re.search(rf"^{key}=.+$", env_text, re.M) is not None
        if not present:
            warn(f".env لا يحتوي {key}", "تنبيهات تيليجرام لن تعمل")
else:
    report(".env موجود", False)

if src:
    checks = [
        ("فلتر التعليقات يشمل 'إجابة'", "إجابة" in src),
        ("فلتر التعليقات يشمل aria-label", 're.match(r"^(Comment' in src),
        ("تجاهل أي نص يحتوي SIGNATURE", "SIGNATURE in body" in src),
        ("لا يوجد استدعاء متبقٍ لـ yes_posts.json", "yes_posts.json" not in src),
        ("لا يوجد استدعاء متبقٍ لـ is_within_hours", "is_within_hours" not in src),
        ("لا يوجد تصنيف SKIP متبقٍ", '"SKIP"' not in src),
        ("normalize_label ترجع NEUTRAL افتراضياً", 'return "NEUTRAL"' in src),
        ("DRY_RUN مدعوم", "DRY_RUN" in src),
        ("تصفير السجل اليومي عند تغيّر التاريخ", 'log["commented"] = []' in src),
        ("النقر يتعامل مع الأغطية (force click)", "force=True" in src),
    ]
    for title, cond in checks:
        report(title, cond)

    if "initial_replies = art.locator" in src and "final_replies > initial_replies" in src:
        report("التحقق من النشر بنيوي (عدّ التعليقات) لا يعتمد على محتوى النص", True)
    elif 'get_by_text(comment_text' in src:
        warn("التحقق من النشر لا يزال يعتمد على نص التعليق", "أي تغيير بالقوالب قد يكسر التحقق")
    elif "text={SIGNATURE}" in src or "text=SIGNATURE" in src:
        warn("التحقق من النشر لا يزال يعتمد على SIGNATURE", "تأكد أن القوالب تحتوي هذا النص")

    tmpl_match = re.search(r"COMMENT_TEMPLATES = \[(.*?)\]", src, re.S)
    if tmpl_match:
        items = re.findall(r'"([^"]*)"', tmpl_match.group(1))
        print(f"\n📋 عدد القوالب: {len(items)}")
        if len(items) < 5:
            warn("عدد القوالب قليل جداً", "قد يسهّل كشف النمط")
        short_generic = [t for t in items if len(t.strip()) <= 10 and set(t.strip()) <= {"."}]
        if short_generic:
            warn("بعض القوالب نقاط فقط بلا نص",
                 "قد يطابق get_by_text نقاطاً موجودة أصلاً في الصفحة بالخطأ، ويعطي 'نجاح' وهمي، وقد تُرصد كنمط سبام شكلي رغم عدم احتوائها ترويجاً")
        dup = len(items) != len(set(items))
        if dup:
            warn("توجد قوالب مكررة نصياً")

print("\n" + "=" * 60)
print("النتيجة الإجمالية:", "✅ لا أخطاء حرجة" if ok else "❌ يوجد أخطاء يجب حلها قبل التشغيل")
print("=" * 60)
