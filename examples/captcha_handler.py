import aiohttp
import asyncio
from loguru import logger
from urllib.parse import urlparse, parse_qs

API_KEY = "2CAPTCHA_API_KEY"
CAPTCHA_SOLVE_TIMEOUT = 120  # seconds

async def send_to_2captcha(sitekey: str, page_url: str) -> str:
    """Send CAPTCHA request to 2Captcha and return the captcha ID."""
    async with aiohttp.ClientSession() as session:
        payload = {
            "key": API_KEY,
            "method": "userrecaptcha",
            "googlekey": sitekey,
            "pageurl": page_url,
            "json": 1
        }
        async with session.post("http://2captcha.com/in.php", data=payload) as resp:
            data = await resp.json()
            if data.get("status") != 1:
                raise RuntimeError(f"2Captcha error: {data}")
            return data["request"]

async def poll_for_solution(captcha_id: str) -> str:
    """Poll 2Captcha until solution is ready or timeout."""
    async with aiohttp.ClientSession() as session:
        for _ in range(int(CAPTCHA_SOLVE_TIMEOUT / 5)):
            await asyncio.sleep(5)
            params = {"key": API_KEY, "action": "get", "id": captcha_id, "json": 1}
            async with session.get("http://2captcha.com/res.php", params=params) as resp:
                data = await resp.json()
                if data.get("status") == 1:
                    return data["request"]
        raise TimeoutError("2Captcha solution timeout")

async def handle_captcha_if_present(page):
    logger.info("Checking for CAPTCHA...")
    # Try to find reCAPTCHA iframe
    iframe_el = page.frame_locator('iframe[src*="recaptcha"]')

    try:
        if await iframe_el.locator("#recaptcha-anchor").is_visible(timeout=2000):
            logger.warning("CAPTCHA detected! Attempting to solve.")

            # Extract sitekey from iframe src or data-sitekey attr
            frames = page.frames
            sitekey = None
            for f in frames:
                if "recaptcha" in f.url:
                    parsed = urlparse(f.url)
                    qs = parse_qs(parsed.query)
                    if "k" in qs:  # Google sitekey param
                        sitekey = qs["k"][0]
                        break

            if not sitekey:
                # Try from HTML
                sitekey = await page.get_attribute('[data-sitekey]', 'data-sitekey')

            if not sitekey:
                raise RuntimeError("Sitekey not found for CAPTCHA")

            page_url = page.url

            # Send to 2Captcha
            captcha_id = await send_to_2captcha(sitekey, page_url)
            logger.info(f"Sent to 2Captcha: ID={captcha_id}")

            # Wait for solution
            solution_token = await poll_for_solution(captcha_id)
            logger.info("Got CAPTCHA solution token.")

            # Inject token into g-recaptcha-response textarea
            await page.evaluate(f"""
                document.getElementById('g-recaptcha-response').style.display = 'block';
                document.getElementById('g-recaptcha-response').value = '{solution_token}';
            """)

            # Submit the form
            await page.click("form button[type=submit]")
            logger.info("CAPTCHA solution submitted.")
            await page.wait_for_load_state("domcontentloaded")
        else:
            logger.info("No CAPTCHA detected.")
    except Exception as e:
        logger.exception(f"Error in captcha handler: {e}")
