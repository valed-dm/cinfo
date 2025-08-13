# browser_manager.py
import random
from loguru import logger
from playwright.async_api import async_playwright

# Predefined realistic mobile UAs with screen sizes
MOBILE_PROFILES = [
    {
        "ua": "Mozilla/5.0 (Linux; Android 12; Pixel 5 Build/SP2A.220505.002) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.5481.153 Mobile Safari/537.36",
        "viewport": {"width": 393, "height": 851}
    },
    {
        "ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 15_5 like Mac OS X) "
              "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.5 Mobile/15E148 Safari/604.1",
        "viewport": {"width": 375, "height": 812}
    },
    {
        "ua": "Mozilla/5.0 (Linux; Android 11; SAMSUNG SM-G973F) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.5359.128 Mobile Safari/537.36",
        "viewport": {"width": 412, "height": 915}
    }
]

async def launch_browser(mobile: bool = True, headless: bool = True, proxy: dict = None):
    """Launch Playwright browser with mobile emulation."""
    profile = random.choice(MOBILE_PROFILES) if mobile else None

    playwright = await async_playwright().start()

    args = []
    if proxy:
        proxy_arg = f"{proxy['server']}"
        args.append(f"--proxy-server={proxy_arg}")

    browser = await playwright.chromium.launch(headless=headless, args=args)

    context_args = {}
    if profile:
        logger.info(f"Using mobile UA: {profile['ua']}")
        context_args.update({
            "user_agent": profile["ua"],
            "viewport": profile["viewport"],
            "device_scale_factor": 3,  # High-DPI mobile screens
            "is_mobile": True,
            "has_touch": True
        })

    context = await browser.new_context(**context_args)
    page = await context.new_page()

    return playwright, browser, context, page

# Example usage
async def main():
    playwright, browser, context, page = await launch_browser(mobile=True, headless=False)
    await page.goto("https://www.whatismybrowser.com/")
    await page.screenshot(path="ua_check.png")
    logger.info("Screenshot saved as ua_check.png")
    await browser.close()
    await playwright.stop()

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
