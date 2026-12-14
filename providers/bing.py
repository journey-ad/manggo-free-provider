"""Bing 网页版翻译接口"""

import json
import urllib.parse

from common.http import BROWSER_UA, _request
from common.langs import lang_bing
from common.request import as_list

ENDPOINT = "https://edge.microsoft.com/translate/translatetext"


def translate(text, source_lang, target_lang):
    query = {"to": lang_bing(target_lang), "isEnterpriseClient": "false"}
    source = lang_bing(source_lang)
    if source != "auto-detect":
        query["from"] = source
    url = ENDPOINT + "?" + urllib.parse.urlencode(query)
    raw = _request(
        url,
        data=json.dumps([text]).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "*/*",
            "User-Agent": BROWSER_UA,
        },
    )
    data = json.loads(raw)
    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError("bing error: %s" % data["error"])
    return data[0]["translations"][0]["text"].strip()


PREFIX = "/bing"
PROTOCOL_PATH = "/translate"


def handle(request):
    """Azure Translator v3 兼容"""
    rest = request.path[len(PREFIX):] or "/"
    if not rest.startswith(PROTOCOL_PATH):
        return 404, {"code": 404, "message": "unsupported bing path", "path": request.path}

    items = request.json()
    if not isinstance(items, list):
        items = as_list(items)

    texts = []
    for item in items:
        if isinstance(item, dict):
            value = str(item.get("Text") or item.get("text") or "")
        elif isinstance(item, str):
            value = item
        else:
            continue
        if value:
            texts.append(value)

    to_lang = request.query.get("to") or "zh-Hans"
    from_lang = request.query.get("from") or "auto-detect"
    print(
        "bing_v3 from=%s to=%s count=%d text=%r"
        % (from_lang, to_lang, len(texts), (texts[0] if texts else "")[:60]),
        flush=True,
    )
    if not texts:
        return 400, {"error": {"code": 400, "message": "empty request"}}

    results = []
    for text in texts:
        translated = translate(text, from_lang, to_lang)
        results.append(
            {
                "detectedLanguage": {"language": lang_bing(from_lang), "score": 1.0},
                "translations": [{"text": translated, "to": to_lang}],
            }
        )
    return 200, results
