import os, re
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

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
    page.wait_for_timeout(5000)
    html = page.content()
    browser.close()

soup = BeautifulSoup(html, "html.parser")
text = soup.get_text(separator=" ", strip=True)

print("=== VISIBLE TEXT LENGTH ===")
print(len(text))
print("=== FIRST 800 CHARS ===")
print(text[:800])
print("=== KEYWORD CHECKS ===")
for kw in ["أعضاء", "members", "منشور", "post", "انضم", "join"]:
    print(kw, "->", kw.lower() in text.lower())
