"""HTTP 请求与系统代理"""

import json
import os
import re
import subprocess
import sys
import time
import urllib.request

BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"
)

ENV_KEYS = ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy")

_proxy_cache = {"value": None, "at": 0.0}


def _macos_proxy():
    output = subprocess.run(
        ["scutil", "--proxy"], capture_output=True, text=True, timeout=3
    ).stdout
    for name, port_key in (("HTTPSProxy", "HTTPSPort"), ("HTTPProxy", "HTTPPort")):
        host = re.search(r"%s\s*:\s*(\S+)" % name, output)
        port = re.search(r"%s\s*:\s*(\d+)" % port_key, output)
        if host and port:
            return "http://%s:%s" % (host.group(1), port.group(1))
    return ""


def _windows_proxy():
    import winreg

    key = winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
    )
    enabled = winreg.QueryValueEx(key, "ProxyEnable")[0]
    if not enabled:
        return ""
    server = winreg.QueryValueEx(key, "ProxyServer")[0]
    if not server:
        return ""
    return server if "://" in server else "http://" + server


def system_proxy():
    """读取环境变量或系统代理设置，结果缓存 60 秒"""
    now = time.time()
    if _proxy_cache["value"] is not None and now - _proxy_cache["at"] < 60:
        return _proxy_cache["value"]

    value = ""
    for key in ENV_KEYS:
        if os.environ.get(key):
            value = os.environ[key]
            break

    if not value:
        try:
            if sys.platform == "darwin":
                value = _macos_proxy()
            elif os.name == "nt":
                value = _windows_proxy()
        except Exception:
            value = ""

    _proxy_cache.update(value=value, at=now)
    return value


def _request(url, data=None, headers=None, timeout=15):
    request = urllib.request.Request(url, data=data, headers=headers or {})
    proxy = system_proxy()
    if not proxy:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8", "replace")
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": proxy, "https": proxy})
    )
    with opener.open(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


def _post_json(url, payload, headers=None):
    merged = {"Content-Type": "application/json", "User-Agent": BROWSER_UA}
    merged.update(headers or {})
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return _request(url, data=body, headers=merged)
