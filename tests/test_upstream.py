"""上游接口测试

按 Manggo 的请求格式调用各接口，请求真实上游，检查返回中文译文
"""

import re
import unittest

import main
from common.request import Request

CHINESE = re.compile(r"[一-鿿]")


class UpstreamTest(unittest.TestCase):
    def dispatch(self, method, path, query, body):
        status, payload = main.dispatch(Request(method, path, query, body))
        self.assertEqual(status, 200, payload)
        return payload

    def assert_chinese(self, text, payload):
        self.assertRegex(text or "", CHINESE, payload)

    def test_google(self):
        payload = self.dispatch(
            "POST", "/google/language/translate/v2",
            {"q": ["Hello"], "source": "en", "target": "zh-CN"}, b"",
        )
        self.assert_chinese(payload["data"]["translations"][0]["translatedText"], payload)

    def test_bing(self):
        payload = self.dispatch(
            "POST", "/bing/translate",
            {"api-version": "3.0", "from": "en", "to": "zh-Hans"}, b'[{"Text": "Hello"}]',
        )
        self.assert_chinese(payload[0]["translations"][0]["text"], payload)

    def test_youdao(self):
        payload = self.dispatch("POST", "/youdao", {}, b"q=Hello&from=en&to=zh-CHS")
        self.assertEqual(payload["errorCode"], "0", payload)
        self.assert_chinese(payload["translation"][0], payload)

    def test_volcengine(self):
        payload = self.dispatch(
            "POST", "/volcengine", {},
            b'{"TextList": ["Hello"], "SourceLanguage": "en", "TargetLanguage": "zh"}',
        )
        self.assert_chinese(payload["Result"]["TranslationList"][0]["Translation"], payload)

    def test_deeplx(self):
        payload = self.dispatch(
            "POST", "/deeplx/translate", {},
            b'{"text": "Hello", "source_lang": "EN", "target_lang": "ZH"}',
        )
        self.assert_chinese(payload["data"], payload)


if __name__ == "__main__":
    unittest.main()
