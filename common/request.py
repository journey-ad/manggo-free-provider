"""请求结构"""

import json
import urllib.parse


def as_list(value):
    if isinstance(value, list):
        return value
    if value is None:
        return []
    return [value]


class Request:
    def __init__(self, method, path, query, body):
        self.method = method
        self.path = path
        self.query = query
        self.body = body

    def params(self):
        """查询参数与请求体合并，表单与 JSON 都接受"""
        merged = dict(self.query)
        if not self.body:
            return merged
        text = self.body.decode("utf-8", "replace")
        try:
            data = json.loads(text)
        except Exception:
            data = None
        if isinstance(data, dict):
            merged.update(data)
        else:
            merged.update(dict(urllib.parse.parse_qsl(text)))
        return merged

    def json(self):
        if not self.body:
            return {}
        try:
            return json.loads(self.body.decode("utf-8"))
        except Exception:
            return {}
