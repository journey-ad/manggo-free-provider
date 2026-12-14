"""状态展示与后端测试"""

import json
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from installer import ui
from installer.paths import configured_port, target_dir
from installer.service import service_state

TEST_TIMEOUT = 20


def test_provider(port, name):
    body = json.dumps({"text": "hello", "source_lang": "EN", "target_lang": "ZH"}).encode()
    request = urllib.request.Request(
        "http://127.0.0.1:%d/deeplx/%s/translate" % (port, name),
        data=body,
        headers={"Content-Type": "application/json"},
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=TEST_TIMEOUT) as response:
            payload = json.loads(response.read().decode("utf-8"))
        passed = payload.get("code") == 200
        detail = "" if passed else payload.get("message", "请求失败")
    except urllib.error.HTTPError as exc:
        # 服务返回 500 时错误原因在响应体里
        try:
            detail = json.loads(exc.read().decode("utf-8")).get("message", str(exc))
        except ValueError:
            detail = str(exc)
        passed = False
    except Exception as exc:
        detail = str(exc)
        passed = False
    elapsed = int((time.perf_counter() - started) * 1000)
    return passed, elapsed, str(detail)[:60]


def show_endpoints(port):
    entries = [
        ("Google", ["/google"]),
        ("Bing", ["/bing"]),
        ("有道翻译", ["/youdao"]),
        ("火山引擎翻译", ["/volcengine"]),
        ("DeepLX", ["/deeplx/translate", "/deeplx/<后端>/translate"]),
    ]

    ui.title("服务地址")
    for name, paths in entries:
        urls = " 或 ".join("http://127.0.0.1:%d%s" % (port, path) for path in paths)
        print("  %s%s" % (ui.pad(name, 14), urls))
    print()
    print(ui.dim("  在 Manggo 的服务设置里填对应地址，凭据字段任意"))


def show_status():
    target = target_dir()
    port = configured_port()

    ui.title("状态")
    ui.row("安装目录", target if target.exists() else ui.dim("未安装"))

    state = service_state(port)
    if not state:
        ui.row("服务", "http://127.0.0.1:%d  %s" % (port, ui.red("未运行")))
        return

    ui.row("服务", "http://127.0.0.1:%d  %s" % (port, ui.green("运行中")))

    names = sorted(state.get("providers", []))
    ui.title("后端测试")
    with ThreadPoolExecutor(max_workers=len(names) or 1) as pool:
        futures = [pool.submit(test_provider, port, name) for name in names]
        # 并发请求，按名称顺序输出
        for name, future in zip(names, futures):
            passed, elapsed, detail = future.result()
            label = ui.green("正常") if passed else ui.red("失败")
            line = "  %s%s  %dms" % (ui.pad(name, 12), label, elapsed)
            if detail:
                line += "  " + ui.dim(detail)
            print(line)
