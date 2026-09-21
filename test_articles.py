import os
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

DESKTOP_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(user_agent=DESKTOP_UA, viewport={"width": 1920, "height": 1080})
    context.add_cookies(cookies)
    page = context.new_page()
    
    print("فتح المجموعة (ديسكتوب)...")
    page.goto(group_url, wait_until="load", timeout=30000)
    page.wait_for_timeout(3000)
    for i in range(6):
        page.mouse.wheel(0, 2000)
        page.wait_for_timeout(2000)
    
    articles = page.locator('div[role="article"]')
    n = articles.count()
    print(f"عدد المنشورات المكتشفة: {n}\n")
    
    for i in range(n):
        art = articles.nth(i)
        tl = art.locator('a[href*="/posts/"], a[href*="/permalink/"]').first
        href = tl.get_attribute("href") if tl.count() else None
        time_txt = tl.inner_text().strip() if tl.count() else "؟"
        txt = art.inner_text().replace("\n", " ")[:90]
        imgs = art.locator('img[alt^="قد تكون"]')
        img_n = imgs.count()
        print(f"--- منشور {i} ---")
        print(f"  الوقت: {time_txt}")
        print(f"  الرابط: {href}")
        print(f"  الصور: {img_n}")
        for j in range(img_n):
            alt = imgs.nth(j).get_attribute("alt") or ""
            print(f"    صورة {j+1}: {alt[:70]}")
        print(f"  النص: {txt}")
        print()
    
    browser.close()
