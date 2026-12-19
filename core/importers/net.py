"""HTTP-транспорт. Честные URL-константы, подменяемый клиент для тестов.

Для тестов:
    from core.importers import net
    net.set_http_client(my_mock)
    ...
    net.set_http_client(None)
"""
import json
import urllib.parse
import urllib.request
from typing import Callable, Optional

# Реальные URL — не обфусцировать.
OVERPASS_MIRRORS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
)
OPENTOPO_SRTM90_URL = "https://api.opentopodata.org/v1/srtm90m"
OPEN_ELEVATION_URL = "https://api.open-elevation.com/api/v1/lookup"

DEFAULT_USER_AGENT = "IronCoreEditorDS/1.0"
DEFAULT_TIMEOUT_SEC = 30.0

HttpCallable = Callable[[str, Optional[bytes], dict], bytes]


def _default_http(url: str, body: Optional[bytes], headers: dict) -> bytes:
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=DEFAULT_TIMEOUT_SEC) as resp:
        return resp.read()


_http_client: HttpCallable = _default_http


def set_http_client(client: Optional[HttpCallable]) -> None:
    """Подменяет транспорт. None — восстановить дефолтный (urllib)."""
    global _http_client
    _http_client = client or _default_http


def http_get(url: str) -> bytes:
    return _http_client(
        url, None, {"User-Agent": DEFAULT_USER_AGENT, "Accept": "*/*"}
    )


def http_post_form(url: str, form_data: dict) -> bytes:
    body = urllib.parse.urlencode(form_data).encode("utf-8")
    return _http_client(
        url, body,
        {
            "User-Agent": DEFAULT_USER_AGENT,
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )


def http_post_json(url: str, payload: dict) -> bytes:
    body = json.dumps(payload).encode("utf-8")
    return _http_client(
        url, body,
        {
            "User-Agent": DEFAULT_USER_AGENT,
            "Content-Type": "application/json",
        },
    )


def try_mirrors(mirrors, fn, logger=None):
    """Пробует mirrors по очереди. fn(url) -> result."""
    last_err: Optional[Exception] = None
    for m in mirrors:
        try:
            return fn(m)
        except Exception as e:
            if logger is not None:
                logger(f"[net] mirror failed: {m}: {e}")
            last_err = e
    raise last_err if last_err is not None else RuntimeError("all mirrors failed")
