"""Транспорт: подмена клиента, try_mirrors."""
import json

import pytest

from core.importers import net


@pytest.fixture(autouse=True)
def _reset_http():
    yield
    net.set_http_client(None)


def test_override_http_client():
    calls = []

    def mock(url, body, headers):
        calls.append((url, body, headers))
        return b"ok"

    net.set_http_client(mock)
    assert net.http_get("https://example/x") == b"ok"
    assert len(calls) == 1
    assert calls[0][0] == "https://example/x"
    assert calls[0][1] is None
    assert calls[0][2]["User-Agent"].startswith("IronCoreEditorDS/")


def test_post_form_urlencodes():
    captured = {}

    def mock(url, body, headers):
        captured["body"] = body
        captured["ct"] = headers.get("Content-Type")
        return b"{}"

    net.set_http_client(mock)
    net.http_post_form("https://example/y", {"data": "a=b", "key": "val"})
    assert b"data=a%3Db" in captured["body"]
    assert b"key=val" in captured["body"]
    assert "urlencoded" in captured["ct"]


def test_post_json():
    captured = {}

    def mock(url, body, headers):
        captured["payload"] = json.loads(body)
        captured["ct"] = headers.get("Content-Type")
        return b"{}"

    net.set_http_client(mock)
    net.http_post_json("https://example/z", {"k": [1, 2, 3]})
    assert captured["payload"] == {"k": [1, 2, 3]}
    assert captured["ct"] == "application/json"


def test_try_mirrors_first_success():
    attempts = []

    def fn(url):
        attempts.append(url)
        return f"result:{url}"

    out = net.try_mirrors(("a", "b", "c"), fn)
    assert out == "result:a"
    assert attempts == ["a"]


def test_try_mirrors_fallback():
    attempts = []

    def fn(url):
        attempts.append(url)
        if url == "a":
            raise IOError("mirror a down")
        return f"result:{url}"

    out = net.try_mirrors(("a", "b", "c"), fn)
    assert out == "result:b"
    assert attempts == ["a", "b"]


def test_try_mirrors_all_fail_raises():
    def fn(url):
        raise IOError(f"{url} down")

    with pytest.raises(IOError, match="c down"):
        net.try_mirrors(("a", "b", "c"), fn)
