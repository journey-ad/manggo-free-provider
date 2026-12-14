#!/usr/bin/env python3
"""本地翻译桥入口

启动：
    python3 main.py

环境变量：
    BRIDGE_PORT    监听端口，默认 1188
    HTTPS_PROXY    代理地址，未设置时读取系统代理
"""

import json
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from providers import BACKENDS, ROUTES, translate_with
from common.request import Request

PORT = int(os.environ.get("BRIDGE_PORT", "1188"))

DEEPLX_PREFIX = "/deeplx"


def handle_deeplx(request):
    """DeepLX 接口兼容"""
    rest = request.path[len(DEEPLX_PREFIX):] or ""
    provider = None
    if rest.startswith("/") and rest not in ("/", "/translate"):
        name, _, remainder = rest.lstrip("/").partition("/")
        if name and name != "translate":
            provider = name
            rest = "/" + remainder

    if rest in ("", "/"):
        return 200, {"ok": True, "service": "manggo-bridge", "provider": provider}
    if not rest.startswith("/translate"):
        return 404, {"code": 404, "message": "not found", "path": rest}

    params = request.params()
    text = params.get("text") or ""
    source_lang = params.get("source_lang") or params.get("source") or "AUTO"
    target_lang = params.get("target_lang") or params.get("target") or "ZH"
    print(
        "deeplx provider=%s from=%s to=%s text=%r"
        % (provider or "auto", source_lang, target_lang, text[:60]),
        flush=True,
    )
    if not text:
        return 400, {"code": 400, "message": "empty text"}

    try:
        result, used = translate_with(provider, text, source_lang, target_lang)
    except Exception as exc:
        return 500, {"code": 500, "message": "translate failed: %s" % exc, "provider": provider}

    return 200, {
        "code": 200,
        "data": result,
        "provider": used,
        "source_lang": source_lang,
        "target_lang": target_lang,
    }


def health_payload():
    return {
        "ok": True,
        "service": "manggo-bridge",
        "providers": sorted(BACKENDS),
        "routes": ["%s/..." % prefix for prefix, _ in ROUTES] + ["%s/..." % DEEPLX_PREFIX],
    }


def dispatch(request):
    if request.path in ("/", "/healthz", "/health"):
        return 200, health_payload()
    if request.path == DEEPLX_PREFIX or request.path.startswith(DEEPLX_PREFIX + "/"):
        return handle_deeplx(request)
    for prefix, handler in ROUTES:
        if request.path == prefix or request.path.startswith(prefix + "/"):
            return handler(request)
    return 404, {"code": 404, "message": "not found", "path": request.path}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read(self):
        parsed = urllib.parse.urlparse(self.path)
        query = dict(urllib.parse.parse_qsl(parsed.query))
        body = b""
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            body = self.rfile.read(length)
        return parsed.path, query, body

    def do_GET(self):
        self._handle()

    def do_POST(self):
        self._handle()

    def _handle(self):
        path, query, body = self._read()
        try:
            status, payload = dispatch(Request(self.command, path, query, body))
        except Exception as exc:
            print("%s failed: %s" % (path, exc), flush=True)
            status, payload = 500, {"code": 500, "message": str(exc), "path": path}
        self._send(status, payload)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def main():
    if sys.stdout is None:
        # pythonw 没有控制台，输出写到安装目录的日志文件
        log = open(Path(__file__).with_name("bridge.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = log
    print("manggo bridge listening on http://127.0.0.1:%d" % PORT, flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
