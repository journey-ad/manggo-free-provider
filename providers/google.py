"""Google 网页版翻译接口"""

import html
import json
import urllib.parse

from common.http import BROWSER_UA, _request
from common.langs import _lower, _zh_like, lang_google
from common.request import as_list

RPC_URL = "https://translate.google.com/_/TranslateWebserverUi/data/batchexecute"
RPC_ID = "MkEWBc"


def _batchexecute(text, source_lang, target_lang):
    """走网页版 batchexecute 接口"""
    params = urllib.parse.urlencode({"rpcids": RPC_ID, "hl": "en", "rt": "c"})
    inner = json.dumps([[text, source_lang, target_lang, True], [None]])
    outer = json.dumps([[[RPC_ID, inner, None, "generic"]]])
    body = urllib.parse.urlencode({"f.req": outer}).encode("utf-8")
    raw = _request(
        RPC_URL + "?" + params,
        data=body,
        headers={
            "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
            "User-Agent": BROWSER_UA,
        },
    )

    for line in raw.split("\n"):
        batch = line.strip()
        if not batch.startswith("[["):
            continue
        reply = next(
            (entry for entry in json.loads(batch) if entry[0] == "wrb.fr" and entry[1] == RPC_ID),
            None,
        )
        if not reply or not isinstance(reply[2], str):
            continue
        result = json.loads(reply[2])[1][0][0]
        segments = result[5]
        if not isinstance(segments, list):
            return (result[0] or "").strip()
        separator = "" if _zh_like(target_lang) or _lower(target_lang) in ("ja", "yue") else " "
        output = ""
        for segment in segments:
            piece = segment[0] if segment else None
            if not piece:
                continue
            if output and not output.endswith(" ") and not piece.startswith(" "):
                output += separator
            output += piece
        return output.strip()
    return ""


def translate(text, source_lang, target_lang):
    result = _batchexecute(text, lang_google(source_lang), lang_google(target_lang))
    if not result:
        raise RuntimeError("google returned no translation")
    return result


PREFIX = "/google"
PROTOCOL_PATH = "/language/translate"


def handle(request):
    """Google Cloud Translation v2 兼容"""
    rest = request.path[len(PREFIX):] or "/"
    if not rest.startswith(PROTOCOL_PATH):
        return 404, {"code": 404, "message": "unsupported google path", "path": request.path}

    params = request.params()
    texts = [str(item) for item in as_list(params.get("q"))]
    source_lang = params.get("source") or params.get("sl") or "auto"
    target_lang = params.get("target") or params.get("tl") or "zh-CN"
    print(
        "google_v2 from=%s to=%s count=%d text=%r"
        % (source_lang, target_lang, len(texts), (texts[0] if texts else "")[:60]),
        flush=True,
    )
    if not texts:
        return 400, {"error": {"code": 400, "message": "empty q"}}

    translations = []
    for text in texts:
        result = translate(text, source_lang, target_lang)
        translations.append(
            {
                "translatedText": html.unescape(result),
                "detectedSourceLanguage": lang_google(source_lang),
            }
        )
    return 200, {"data": {"translations": translations}}
