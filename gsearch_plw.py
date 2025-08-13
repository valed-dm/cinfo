import asyncio
import random
from loguru import logger
from playwright.async_api import async_playwright

# ------------------------
# CONFIG
# ------------------------
MOBILE_PROFILES = [
    {
        "ua": "Mozilla/5.0 (Linux; Android 12; Pixel 5 Build/SP2A.220505.002) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.5481.153 Mobile Safari/537.36",
        "viewport": {"width": 393, "height": 851},
        "locale": "en-US",
        "timezone": "America/New_York",
        "geo": {"latitude": 40.7128, "longitude": -74.0060},  # NYC
    },
    {
        "ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 15_5 like Mac OS X) "
              "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.5 Mobile/15E148 Safari/604.1",
        "viewport": {"width": 375, "height": 812},
        "locale": "fr-FR",
        "timezone": "Europe/Paris",
        "geo": {"latitude": 48.8566, "longitude": 2.3522},  # Paris
    },
    {
        "ua": "Mozilla/5.0 (Linux; Android 11; SAMSUNG SM-G973F) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.5359.128 Mobile Safari/537.36",
        "viewport": {"width": 412, "height": 915},
        "locale": "ru-RU",
        "timezone": "Europe/Moscow",
        "geo": {"latitude": 55.7558, "longitude": 37.6173},  # Moscow
    }
]

PROXY_HOST = "eu.lunaproxy.com"
PROXY_PORT = "12233"
PROXY_USER = "user-taranata_O4qcP-region-ch"
PROXY_PASS = "Karabata1"

SEARCH_QUERIES = [
    "Купить елки Казань",
    "Аварийный комиссар Самара",
    "Клининг Нижний Новгород"
]

# ------------------------
# UTILS
# ------------------------
async def human_pause(min_s=4, max_s=12):
    delay = round(random.uniform(min_s, max_s), 2)
    logger.info(f"Sleeping for {delay}s like a human...")
    await asyncio.sleep(delay)


async def handle_captcha_if_present(page):
    logger.info("Checking for CAPTCHA...")
    if "recaptcha" in await page.content():
        logger.warning("CAPTCHA detected! (solver not implemented)")
        # TODO: integrate captcha solver here
        await asyncio.sleep(3)
    else:
        logger.info("No CAPTCHA detected.")


# ------------------------
# CORE SEARCH
# ------------------------
async def search_google(query):
    profile = random.choice(MOBILE_PROFILES)
    logger.info(f"[{profile['locale']}] Searching for: {query}")

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            proxy={
                "server": f"http://{PROXY_HOST}:{PROXY_PORT}",
                "username": PROXY_USER,
                "password": PROXY_PASS
            }
        )

        context = await browser.new_context(
            user_agent=profile["ua"],
            viewport=profile["viewport"],
            locale=profile["locale"],
            timezone_id=profile["timezone"],
            geolocation=profile["geo"],
            permissions=["geolocation"]
        )

        page = await context.new_page()

        await page.goto("https://www.google.com", wait_until="domcontentloaded")

        # Handle consent / cookie wall
        try:
            if await page.locator("button:has-text('Accept all')").is_visible(timeout=5000):
                logger.info("Cookie wall detected — accepting cookies.")
                await page.locator("button:has-text('Accept all')").click()
                await page.wait_for_timeout(1500)
        except:
            pass

        # Wait for search box (be tolerant of regional domains)
        try:
            search_box = page.locator("input[name='q']")
            await search_box.wait_for(timeout=10000)
            await search_box.fill("")  # clear if prefilled
        except:
            logger.warning("Search box not found — trying direct search URL.")
            await page.goto(f"https://www.google.com/search?q={query}", wait_until="domcontentloaded")
            html = await page.content()
            filename = f"google_{query.replace(' ', '_')}.html"
            with open(filename, "w", encoding="utf-8") as f:
                f.write(html)
            logger.success(f"Saved HTML to {filename}")
            return

        await browser.close()


# ------------------------
# MAIN
# ------------------------
async def main():
    for query in SEARCH_QUERIES:
        await search_google(query)
        await human_pause()


if __name__ == "__main__":
    logger.remove()
    logger.add(lambda msg: print(msg, end=""), format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | {message}")
    asyncio.run(main())
