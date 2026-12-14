"""火山引擎网页版翻译接口"""

import json

from common.http import _post_json
from common.langs import lang_volcengine

ENDPOINT = "https://translate.volcengine.com/crx/translate/v1/"


def translate(text, source_lang, target_lang):
    payload = {
        "source_language": lang_volcengine(source_lang),
        "target_language": lang_volcengine(target_lang),
        "text": text,
    }
    raw = _post_json(
        ENDPOINT,
        payload,
        headers={"Accept": "application/json", "Origin": "https://translate.volcengine.com"},
    )
    data = json.loads(raw)
    translation = data.get("translation")
    if isinstance(translation, list) and translation:
        first = translation[0]
        if isinstance(first, str):
            return first.strip()
        if isinstance(first, dict) and isinstance(first.get("text"), str):
            return first["text"].strip()
    if isinstance(translation, str) and translation.strip():
        return translation.strip()
    raise RuntimeError("volcengine returned no translation")


PREFIX = "/volcengine"

METADATA = {
    "RequestId": "bridge",
    "Action": "TranslateText",
    "Version": "2020-06-01",
    "Service": "translate",
    "Region": "cn-north-1",
}


def _error(code, message):
    metadata = dict(METADATA)
    metadata["Error"] = {"Code": code, "Message": message}
    return 200, {"ResponseMetadata": metadata}


def handle(request):
    """火山引擎翻译接口兼容"""
    body = request.json()
    texts = body.get("TextList") or []
    source_lang = body.get("SourceLanguage") or "detect"
    target_lang = body.get("TargetLanguage") or "zh"
    print(
        "volcengine from=%s to=%s count=%d text=%r"
        % (source_lang, target_lang, len(texts), (texts[0] if texts else "")[:60]),
        flush=True,
    )
    if not texts:
        return _error("MissingParameter", "TextList is required")

    translation_list = []
    for text in texts:
        try:
            result = translate(str(text), source_lang, target_lang)
        except Exception as exc:
            return _error("TranslateFailed", str(exc))
        translation_list.append(
            {
                "Translation": result,
                "DetectedLanguage": lang_volcengine(source_lang),
                "DetectedLanguageName": lang_volcengine(source_lang),
            }
        )

    return 200, {
        "ResponseMetadata": dict(METADATA),
        "Result": {"TranslationList": translation_list},
    }
