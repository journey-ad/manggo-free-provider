"""有道网页版翻译接口"""

import hashlib
import json
import time
import urllib.parse
import uuid

from common.http import BROWSER_UA, _request
from common.langs import _lower

SSE_URL = "https://dict-trans.youdao.com/webtranslate/sse"
KEY_URL = "https://dict-trans.youdao.com/translate/key"
KEY_SECRET = "kSy5gtKA4yRUxAVPJPrdYKZ0jBKyd3t1"

_cache = {}


def _md5(value):
    return hashlib.md5(value.encode("utf-8")).hexdigest()


def _language(code, text):
    """规整为有道语种代码"""
    raw = _lower(code).replace("_", "-")
    if not raw or raw == "auto":
        if any("\u3040" <= ch <= "\u30ff" for ch in text):
            return "ja"
        if any("\uac00" <= ch <= "\ud7af" for ch in text):
            return "ko"
        if any("\u4e00" <= ch <= "\u9fff" for ch in text):
            return "zh-CHS"
        return "en"
    mapping = {
        "zh": "zh-CHS",
        "zh-cn": "zh-CHS",
        "zh-chs": "zh-CHS",
        "zh-hans": "zh-CHS",
        "zh-tw": "zh-CHT",
        "zh-cht": "zh-CHT",
        "zh-hant": "zh-CHT",
    }
    return mapping.get(raw, raw)


def _fetch_secret():
    """向 translate/key 要一组会话密钥，服务端只接受 POST"""
    yduuid = uuid.uuid4().hex
    params = {
        "product": "webfanyi",
        "appVersion": "12.0.0",
        "client": "webmain",
        "mid": "1",
        "vendor": "web",
        "screen": "1",
        "model": "1",
        "imei": "1",
        "network": "wifi",
        "keyfrom": "webfanyi.webmain",
        "keyid": "translate-webmain-key-getter",
        "mysticTime": str(int(time.time() * 1000)),
        "yduuid": yduuid,
        "abtest": "0",
        "targetKeyid": "translate-webfanyi-webmain",
        "token": "x",
    }
    keys = sorted(params.keys()) + ["key"]
    signed = "&".join("%s=%s" % (k, params[k]) for k in sorted(params.keys())) + "&key=" + KEY_SECRET
    params["sign"] = _md5(signed)
    params["pointParam"] = ",".join(keys)
    url = KEY_URL + "?" + urllib.parse.urlencode(params)
    raw = _request(url, data=b"", headers={
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://fanyi.youdao.com",
        "Referer": "https://fanyi.youdao.com/",
        "User-Agent": BROWSER_UA,
    }, timeout=20)
    payload = json.loads(raw)
    data = payload.get("data") or {}
    return data.get("secretKey") or "", data.get("token") or "", yduuid


def _credential():
    if not _cache:
        secret, token, yduuid = _fetch_secret()
        if not secret:
            raise RuntimeError("有道密钥获取失败")
        _cache.update(secretKey=secret, token=token or "x", yduuid=yduuid)
    return _cache


def _sign(params, secret):
    clean = {k: v for k, v in params.items() if v not in ("", None)}
    keys = sorted(clean.keys())
    keys.append("key")
    clean["key"] = secret
    raw = "&".join("%s=%s" % (k, clean[k]) for k in keys)
    return _md5(raw), ",".join(keys)


def _translate_once(text, source_lang, target_lang):
    cred = _credential()
    params = {
        "product": "webfanyi",
        "appVersion": "1",
        "client": "webmain",
        "mid": "1",
        "vendor": "web",
        "screen": "1",
        "model": "1",
        "imei": "1",
        "network": "wifi",
        "keyfrom": "webfanyi.webmain",
        "keyid": "translate-webfanyi-webmain",
        "mysticTime": str(int(time.time() * 1000)),
        "yduuid": cred.get("yduuid") or "",
        "modelName": "llmLite",
        "useTerm": "false",
        "i": text,
        "from": _language(source_lang, text),
        "to": _language(target_lang, text),
        "signSecretKey": cred["secretKey"],
        "keyId": "translate-webfanyi-webmain",
        "token": cred.get("token") or "x",
        "source": "webmain",
    }
    params = {k: v for k, v in params.items() if v not in ("", None)}
    sign, point = _sign(params, cred["secretKey"])
    params["sign"] = sign
    params["pointParam"] = point
    body = urllib.parse.urlencode(params).encode("utf-8")
    raw = _request(SSE_URL, data=body, headers={
        "Content-Type": "application/x-www-form-urlencoded",
        "Origin": "https://fanyi.youdao.com",
        "Referer": "https://fanyi.youdao.com/",
        "User-Agent": BROWSER_UA,
    }, timeout=30)
    return _sse_text(raw)


def _sse_text(raw):
    parts = []
    for line in raw.split("\n"):
        line = line.strip()
        if not line.startswith("data:"):
            continue
        try:
            payload = json.loads(line[5:].strip())
        except Exception:
            continue
        if isinstance(payload, dict) and payload.get("transIncre"):
            parts.append(payload["transIncre"])
    result = "".join(parts).strip()
    if not result:
        raise RuntimeError("youdao returned no translation")
    return result


def translate(text, source_lang, target_lang):
    try:
        return _translate_once(text, source_lang, target_lang)
    except RuntimeError:
        _cache.clear()
        return _translate_once(text, source_lang, target_lang)


PREFIX = "/youdao"


def handle(request):
    """有道翻译接口兼容"""
    params = request.params()
    text = params.get("q") or ""
    source_lang = params.get("from") or "auto"
    target_lang = params.get("to") or "zh-CHS"
    print("youdao from=%s to=%s text=%r" % (source_lang, target_lang, text[:60]), flush=True)
    if not text:
        return 200, {"errorCode": "108", "query": "", "translation": []}

    try:
        result = translate(text, source_lang, target_lang)
    except Exception as exc:
        return 200, {"errorCode": "411", "query": text, "translation": [], "message": str(exc)}

    return 200, {
        "errorCode": "0",
        "query": text,
        "translation": [result],
        "l": "%s2%s" % (_lower(source_lang) or "auto", _lower(target_lang)),
        "basic": {},
        "webdict": {},
        "dict": {},
        "speakUrl": "",
        "tSpeakUrl": "",
    }
