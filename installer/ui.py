"""终端样式与交互

提问在 Ctrl-C 取消时返回 None
"""

import importlib
import os
import subprocess
import sys

from installer.paths import BASE_DIR

DEPS_DIR = BASE_DIR / ".deps"


def _style(text, code):
    if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
        return text
    return "\033[%sm%s\033[0m" % (code, text)


def dim(text):
    return _style(text, "2")


def bold(text):
    return _style(text, "1")


def green(text):
    return _style(text, "32")


def red(text):
    return _style(text, "31")


def pad(text, width):
    shown = sum(2 if ord(ch) > 127 else 1 for ch in text)
    return text + " " * max(0, width - shown)


def title(text):
    print()
    print("  %s" % bold(text))


def row(label, value):
    print("  %s%s" % (pad(label, 10), value))


_questionary_module = None


def questionary():
    """首次使用时导入 questionary，缺失时安装到项目内的 .deps 目录"""
    global _questionary_module
    if _questionary_module:
        return _questionary_module

    sys.path.insert(0, str(DEPS_DIR))
    try:
        import questionary
    except ImportError:
        print("安装依赖 questionary")
        # 安装到独立目录，避开系统 Python 的 externally-managed 限制
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--quiet",
             "--target", str(DEPS_DIR), "-r", str(BASE_DIR / "requirements.txt")]
        )
        importlib.invalidate_caches()
        try:
            import questionary
        except ImportError:
            print("依赖安装失败")
            raise SystemExit(1)

    _questionary_module = questionary
    return questionary


def _ask(question):
    try:
        return question.unsafe_ask()
    except KeyboardInterrupt:
        return None


def ask(prompt, default="", validate=None):
    """validate 返回错误文案，通过时返回 None"""
    def check(value):
        if not validate:
            return True
        return validate(value.strip()) or True

    answer = _ask(questionary().text(prompt, default=default, validate=check))
    return None if answer is None else answer.strip()


def confirm(prompt):
    return _ask(questionary().confirm(prompt, default=False))


def choose_action():
    q = questionary()
    return _ask(q.select(
        "选择操作",
        choices=[
            q.Choice("安装", value="install"),
            q.Choice("卸载", value="uninstall"),
            q.Choice("状态", value="status"),
            q.Choice("退出", value="quit"),
        ],
    ))


def show_intro():
    print()
    print("  %s" % bold("manggo-free-provider"))
    print("  %s" % dim("把 Manggo 的翻译请求转发到各家网页版翻译接口"))


def pause():
    if sys.stdin.isatty():
        _ask(questionary().press_any_key_to_continue("  按任意键返回"))
