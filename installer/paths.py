"""安装目录与启动项路径"""

import os
import plistlib
import re
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
LABEL = "com.manggo.free-provider"
DEFAULT_PORT = 1188
SOURCE_FILES = ("main.py",)
SOURCE_DIRS = ("common", "providers")
LOG_NAME = "bridge.log"


def target_dir():
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "ManggoBridge"
    if os.name == "nt":
        return Path(os.environ["LOCALAPPDATA"]) / "ManggoBridge"
    return Path.home() / ".local" / "share" / "manggo-bridge"


def plist_path():
    return Path.home() / "Library" / "LaunchAgents" / ("%s.plist" % LABEL)


def startup_script():
    startup = (
        Path(os.environ["APPDATA"])
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / "Startup"
    )
    return startup / "ManggoBridge.vbs"


def systemd_unit():
    return Path.home() / ".config" / "systemd" / "user" / ("%s.service" % LABEL)


def launch_file():
    if sys.platform == "darwin":
        return plist_path()
    if os.name == "nt":
        return startup_script()
    return systemd_unit()


def installed_env():
    """从启动项读取安装时配置的环境变量"""
    path = launch_file()
    if not path.exists():
        return {}
    if sys.platform == "darwin":
        with path.open("rb") as file:
            return plistlib.load(file).get("EnvironmentVariables", {})
    if os.name == "nt":
        pattern = r'\("(\w+)"\) = "([^"]*)"'
    else:
        pattern = r"^Environment=(\w+)=(.*)$"
    text = path.read_text(encoding="utf-8", errors="replace")
    return dict(re.findall(pattern, text, re.MULTILINE))


def configured_port():
    try:
        return int(installed_env().get("BRIDGE_PORT", DEFAULT_PORT))
    except ValueError:
        return DEFAULT_PORT
