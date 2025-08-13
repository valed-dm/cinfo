import random
import time
from curl_cffi import requests
from loguru import logger

proxy_host = "eu.lunaproxy.com"
proxy_port = "12233"
proxy_user = "user-taranata_O4qcP-region-ch"
proxy_pass = "Karabata1"

proxies = {
    "http": f"http://{proxy_user}:{proxy_pass}@{proxy_host}:{proxy_port}",
    "https": f"http://{proxy_user}:{proxy_pass}@{proxy_host}:{proxy_port}",
}

# Mobile browser/device profiles
MOBILE_PROFILES = [
    {
        "ua": "Mozilla/5.0 (Linux; Android 12; Pixel 5 Build/SP2A.220505.002) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.5481.153 Mobile Safari/537.36",
        "viewport": {"width": 393, "height": 851},
        "locale": "en-US",
        "timezone": "America/New_York",
        "geo": {"latitude": 40.7128, "longitude": -74.0060},
    },
    {
        "ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 15_5 like Mac OS X) "
              "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.5 Mobile/15E148 Safari/604.1",
        "viewport": {"width": 375, "height": 812},
        "locale": "fr-FR",
        "timezone": "Europe/Paris",
        "geo": {"latitude": 48.8566, "longitude": 2.3522},
    },
    {
        "ua": "Mozilla/5.0 (Linux; Android 11; SAMSUNG SM-G973F) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.5359.128 Mobile Safari/537.36",
        "viewport": {"width": 412, "height": 915},
        "locale": "ru-RU",
        "timezone": "Europe/Moscow",
        "geo": {"latitude": 55.7558, "longitude": 37.6173},
    }
]

QUERIES = [
    "Купить елки Казань",
    "Аварийный комиссар Самара",
    "Клининг Нижний Новгород"
]

def human_pause(min_s=1.0, max_s=3.0):
    t = random.uniform(min_s, max_s)
    logger.info(f"Sleeping for {t:.2f}s like a human...")
    time.sleep(t)

def search_google(query):
    # Pick a random mobile profile for each request
    profile = random.choice(MOBILE_PROFILES)
    headers = {
        "User-Agent": profile["ua"],
        "Accept-Language": profile["locale"] + ",q=0.9"
    }

    # URL encode query
    q = requests.utils.quote(query)
    url = f"https://www.google.com/search?q={q}&hl={profile['locale'].split('-')[0]}"

    logger.info(f"[{profile['locale']}] Searching for: {query}")
    resp = requests.get(
        url,
        headers=headers,
        proxies=proxies,
        impersonate="chrome101",
        timeout=30
    )

    if resp.status_code == 200:
        logger.success(f"Got results for: {query}")
        filename = f"google_{query.replace(' ', '_')}.html"
        with open(filename, "w", encoding="utf-8") as f:
            f.write(resp.text)
        logger.info(f"Saved HTML to {filename}")
    else:
        logger.error(f"Failed {query}: status {resp.status_code}")

if __name__ == "__main__":
    for q in QUERIES:
        search_google(q)
        human_pause(5, 12)  # Pause between searches
