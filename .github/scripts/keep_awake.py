import sys, time
from playwright.sync_api import sync_playwright

APPS = ["https://ml-jobfit.streamlit.app/"]
WAKE = "Yes, get this app back up"


def ready(page):
    return any(f.locator('[data-testid="stApp"]').count() for f in page.frames)


def visit(page, url):
    page.goto(url, wait_until="domcontentloaded", timeout=60_000)
    woke, deadline = False, time.time() + 240
    while time.time() < deadline:
        if ready(page):
            page.wait_for_timeout(10_000)  # stay long enough to count as a visit
            return "woken up" if woke else "already awake"
        button = page.get_by_role("button", name=WAKE)
        if not woke and button.count():
            button.first.click()
            woke = True
        page.wait_for_timeout(1_000)
    raise TimeoutError("the app did not load within 4 minutes")


failed = False
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    for url in APPS:
        page = browser.new_page()
        try:
            print(url, "->", visit(page, url), flush=True)
        except Exception as error:
            failed = True
            print(url, "-> FAILED:", error, flush=True)
        page.close()
    browser.close()
sys.exit(failed)
