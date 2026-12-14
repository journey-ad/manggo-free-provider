"""翻译后端与协议路由"""

from . import bing, google, volcengine, youdao

BACKENDS = {
    "google": google.translate,
    "bing": bing.translate,
    "volcengine": volcengine.translate,
    "youdao": youdao.translate,
}

FALLBACK_ORDER = ["google", "bing", "volcengine"]

ROUTES = [
    (google.PREFIX, google.handle),
    (bing.PREFIX, bing.handle),
    (youdao.PREFIX, youdao.handle),
    (volcengine.PREFIX, volcengine.handle),
]


def translate_with(provider, text, source_lang, target_lang):
    """指定后端时只调用该后端，未指定时按顺序尝试"""
    if provider:
        if provider not in BACKENDS:
            raise ValueError("unknown provider: %s" % provider)
        return BACKENDS[provider](text, source_lang, target_lang), provider

    last_error = None
    for name in FALLBACK_ORDER:
        try:
            return BACKENDS[name](text, source_lang, target_lang), name
        except Exception as exc:
            last_error = exc
            print("%s failed: %s" % (name, exc), flush=True)
    raise last_error or RuntimeError("no provider available")
