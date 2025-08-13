from curl_cffi import requests

proxy_host = "eu.lunaproxy.com"
proxy_port = "12233"
proxy_user = "user-taranata_O4qcP-region-ch"
proxy_pass = "Karabata1"

proxies = {
    "http": f"http://{proxy_user}:{proxy_pass}@{proxy_host}:{proxy_port}",
    "https": f"http://{proxy_user}:{proxy_pass}@{proxy_host}:{proxy_port}",
}

url = "https://www.google.com"
r = requests.get(url, proxies=proxies, timeout=30, verify=False)
print(r.status_code, r.text[:200])
