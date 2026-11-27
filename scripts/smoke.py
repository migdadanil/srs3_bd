import json
import sys
import time
from urllib.request import (
    Request, build_opener, HTTPRedirectHandler
)
from urllib.error import HTTPError, URLError

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

base_url = (
    sys.argv[1] if len(sys.argv) > 1
    else "https://srs3-bd.onrender.com"
).rstrip("/")

opener = build_opener(NoRedirect())

def request(path):
    started = time.perf_counter()

    req = Request(
        base_url + path,
        headers={"User-Agent": "MAI-Smoke-Test"}
    )

    try:
        with opener.open(req, timeout=60) as response:
            status = response.status
            body = response.read()
    except HTTPError as exc:
        status = exc.code
        body = exc.read()

    elapsed = round((time.perf_counter() - started) * 1000)
    return status, body, elapsed

checks = [
    (
        "Django", "/healthz/", 200,
        lambda body: json.loads(body)["status"] == "ok"
    ),
    (
        "PostgreSQL", "/readyz/", 200,
        lambda body: json.loads(body)["database"] == "connected"
    ),
    (
        "Мониторинг", "/status/", 200,
        lambda body: b"OPERATIONAL" in body
    ),
    (
        "Авторизация", "/accounts/login/", 200,
        lambda body: bool(body)
    ),
    (
        "JavaScript", "/static/appeals/app.js", 200,
        lambda body: b"apiRequest" in body
    ),
    (
        "Защита API", "/api/tickets/", 403,
        lambda body: True
    ),
]

print("Проверка MAI Appeals Center")
print(base_url)
print("-" * 60)

passed = 0

for name, path, expected, validate in checks:
    try:
        status, body, elapsed = request(path)
        ok = status == expected and validate(body)

        result = "OK" if ok else "FAIL"
        print(f"{result:4} | {name:15} | HTTP {status} | {elapsed} ms")
        passed += int(ok)

    except (URLError, TimeoutError, ValueError, KeyError) as exc:
        print(f"FAIL | {name} | {type(exc).__name__}")

print("-" * 60)
print(f"Пройдено проверок: {passed}/{len(checks)}")

sys.exit(0 if passed == len(checks) else 1)
