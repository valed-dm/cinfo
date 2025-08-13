import asyncio
import os
import random
from typing import List, Dict, Any
from urllib.parse import quote_plus

from loguru import logger
from playwright.async_api import async_playwright
from curl_cffi.requests import AsyncSession
from bs4 import BeautifulSoup

# --------------- CONFIG ---------------
PROXY_HOST = os.getenv("PROXY_HOST", "eu.lunaproxy.com")
PROXY_PORT = os.getenv("PROXY_PORT", "12233")
PROXY_USER = os.getenv("PROXY_USER", "user-taranata_O4qcP-region-ch")
PROXY_PASS = os.getenv("PROXY_PASS", "Karabata1")

if not PROXY_USER or not PROXY_PASS:
    logger.error("Proxy credentials not found. Please set PROXY_USER and PROXY_PASS environment variables.")
    exit(1)

PROXIES = {
    "http": f"http://{PROXY_USER}:{PROXY_PASS}@{PROXY_HOST}:{PROXY_PORT}",
    "https": f"http://{PROXY_USER}:{PROXY_PASS}@{PROXY_HOST}:{PROXY_PORT}",
}

MOBILE_PROFILE = {
    "ua": "Mozilla/5.0 (Linux; Android 12; Pixel 5 Build/SP2A.220505.002) "
          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Mobile Safari/537.36",
    "viewport": {"width": 393, "height": 851},
    "locale": "ru-RU",
    "timezone": "Europe/Moscow",
    "geo": {"latitude": 55.7558, "longitude": 37.6173},
}

SEARCH_QUERIES = [
    "Купить елки Казань",
    "Аварийный комиссар Самара",
    "Клининг Нижний Новгород"
]

WARMUP_SECONDS = 6
REQUEST_TIMEOUT = 30
IMPERSONATE_TARGET = "chrome116"

# --------------- HELPERS ---------------
async def human_sleep(a: float = 0.6, b: float = 1.6) -> None:
    """Asynchronously waits for a random duration."""
    t = random.uniform(a, b)
    logger.debug(f"human_sleep: {t:.2f}s")
    await asyncio.sleep(t)

def build_cookie_header(cookies: List[Dict[str, Any]]) -> str:
    """Constructs a cookie header string from a list of Playwright cookies."""
    return "; ".join(f"{c['name']}={c['value']}" for c in cookies)

# --------------- STEP 1: Warm up Playwright session ---------------
async def warmup_session_and_extract_state() -> Dict[str, Any]:
    """
    Launches a browser to warm up a session and extracts only the
    necessary state (cookies) for replay.
    """
    logger.info("Starting Playwright warm-up session...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            proxy={"server": f"http://{PROXY_HOST}:{PROXY_PORT}",
                   "username": PROXY_USER, "password": PROXY_PASS}
        )
        context = await browser.new_context(
            user_agent=MOBILE_PROFILE["ua"], # This MUST match the impersonate target
            locale=MOBILE_PROFILE["locale"],
            timezone_id=MOBILE_PROFILE["timezone"],
            geolocation=MOBILE_PROFILE["geo"],
            permissions=["geolocation"]
        )
        page = await context.new_page()

        await page.goto("https://www.google.com/", wait_until="domcontentloaded")
        logger.info("Opened google.com for warm-up.")

        try:
            consent_button = page.get_by_role("button", name="Accept all")
            await consent_button.click(timeout=3000)
            logger.info("Cookie consent detected and accepted.")
            await human_sleep(1.0, 1.5)
        except Exception:
            logger.debug("Cookie consent button not found or timed out, continuing.")

        try:
            search_input = page.locator("input[name='q'], textarea[name='q']")
            await search_input.wait_for(state="visible", timeout=5000)
            await search_input.fill("test query")
            await human_sleep(0.5, 1.0)
            await search_input.fill("")
        except Exception as e:
            logger.warning(f"A warm-up interaction failed: {e}")

        await asyncio.sleep(WARMUP_SECONDS)
        cookies = await context.cookies()
        await browser.close()

        if not cookies:
            logger.error("Failed to collect any cookies during warm-up.")
            return {}

        cookie_header = build_cookie_header(cookies)
        logger.info(f"Collected {len(cookies)} cookies. Playwright session closed.")
        # REFACTOR: Return only the cookie header. Headers will be handled by impersonate.
        return {"cookie_header": cookie_header}

# --------------- STEP 2: Reuse state with curl_cffi to perform queries ---------------
async def replay_search_with_state(
    session: AsyncSession,
    query: str,
    state: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Uses an async curl_cffi session to GET the search page, relying on
    impersonation for fingerprinting and using only the warmed-up cookies.
    """
    q_encoded = quote_plus(query)
    url = f"https://www.google.com/search?q={q_encoded}&hl=ru"

    headers = {
        "Cookie": state["cookie_header"],
        "Referer": "https://www.google.com/"
    }

    await human_sleep(0.7, 1.8)
    logger.info(f"HTTP replay -> GET {url}")

    try:
        resp = await session.get(
            url,
            headers=headers,
            timeout=REQUEST_TIMEOUT,
            impersonate=IMPERSONATE_TARGET
        )
        logger.info(f"HTTP status: {resp.status_code}")
        html = resp.text

        # Use the message you received as a key indicator of a block.
        if "If you're having trouble accessing Google Search" in html or "unusual traffic" in html:
            logger.warning(f"Soft-block/detection page received for query: '{query}'")
        else:
            logger.success("Likely a normal SERP response.")

        safe_name = f"google_{query.replace(' ', '_')}.html"
        with open(safe_name, "w", encoding="utf-8") as f:
            f.write(html)
        logger.info(f"Saved HTML to {safe_name}")

        soup = BeautifulSoup(html, "html.parser")
        results = []
        for result_block in soup.select("div.g"):
            link_tag = result_block.select_one("a[href]")
            h3_tag = result_block.select_one("h3")
            if link_tag and h3_tag and (href := link_tag.get("href")) and href.startswith("http"):
                results.append({"title": h3_tag.get_text(strip=True), "url": href})
            if len(results) >= 10:
                break

        logger.info(f"Parsed top {len(results)} results (best-effort).")
        return {"status": resp.status_code, "html_file": safe_name, "results": results}

    except Exception as e:
        logger.error(f"Request for query '{query}' failed: {e}")
        return {"status": "error", "html_file": None, "results": [], "error": str(e)}

# --------------- ORCHESTRATION ---------------
async def run_hybrid_session():
    """Main orchestration function."""
    state = await warmup_session_and_extract_state()
    if not state:
        logger.error("Warm-up failed. Aborting further steps.")
        return []

    outputs = []
    # Use a single async session to reuse connections and proxy auth
    async with AsyncSession(proxies=PROXIES, verify=False) as session:
        for q in SEARCH_QUERIES:
            out = await replay_search_with_state(session, q, state)
            outputs.append(out)
            await human_sleep(4.5, 10.5)
    return outputs

# --------------- ENTRYPOINT ---------------
if __name__ == "__main__":
    logger.remove()
    logger.add(lambda msg: print(msg, end=""), format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | {message}")

    try:
        results_summary = asyncio.run(run_hybrid_session())
        logger.info("\n--- SUMMARY ---")
        for i, o in enumerate(results_summary, start=1):
            logger.info(f"Query #{i}: status={o.get('status')}, results_parsed={len(o.get('results', []))}, file={o.get('html_file')}")
    except Exception as e:
        logger.error(f"An unexpected error occurred during the session: {e}")
