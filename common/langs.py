"""语言码转换"""

def _upper(code):
    return str(code or "").strip().upper()


def _lower(code):
    return str(code or "").strip().lower()


def _zh_like(code):
    return _lower(code) in ("zh", "zh-cn", "zh-tw", "zh-hans", "zh-hant", "chs", "cht")


def _split_lang(code):
    """拆出主语言与变体"""
    raw = _lower(code)
    if not raw:
        return "", ""
    for sep in ("-", "_"):
        if sep in raw:
            head, _, tail = raw.partition(sep)
            return head, tail
    return raw, ""


def lang_google(code):
    head, tail = _split_lang(code)
    table = {
        "auto": "auto",
        "zh": "zh-CN",
        "chs": "zh-CN",
        "cht": "zh-TW",
        "en": "en",
        "ja": "ja",
        "ko": "ko",
        "fr": "fr",
        "de": "de",
        "es": "es",
        "ru": "ru",
        "it": "it",
        "pt": "pt",
        "vi": "vi",
        "th": "th",
        "ar": "ar",
    }
    if head == "zh" and tail in ("cht", "hant", "tw"):
        return "zh-TW"
    return table.get(head, head or "auto")


def lang_bing(code):
    head, tail = _split_lang(code)
    table = {
        "auto": "auto-detect",
        "detect": "auto-detect",
        "zh": "zh-Hans",
        "chs": "zh-Hans",
        "cht": "zh-Hant",
        "en": "en",
        "ja": "ja",
        "ko": "ko",
    }
    if head == "zh" and tail in ("cht", "hant", "tw"):
        return "zh-Hant"
    return table.get(head, head or "auto-detect")


def lang_volcengine(code):
    head, tail = _split_lang(code)
    table = {
        "auto": "detect",
        "detect": "detect",
        "zh": "zh",
        "chs": "zh",
        "cht": "zh-Hant",
        "en": "en",
        "ja": "ja",
        "ko": "ko",
    }
    if head == "zh" and tail in ("cht", "hant", "tw"):
        return "zh-Hant"
    return table.get(head, head or "detect")
