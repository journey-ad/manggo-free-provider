"""写入 Manggo 的翻译服务配置

配置存放在 Manggo 的 provider-config.sqlite3，指向本地服务的行由安装器维护
"""

import json
import os
import re
import sqlite3
import subprocess
import sys
import time
import uuid
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path


def _config_dir():
    """与 Go 的 os.UserConfigDir 一致，Manggo 的数据放在其下的 Manggo 目录"""
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support"
    if os.name == "nt":
        return Path(os.environ["APPDATA"])
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


DB_PATH = _config_dir() / "Manggo" / "provider-config.sqlite3"
LOCAL_URL = re.compile(r"^http://127\.0\.0\.1:\d+(/.*)$")
PLACEHOLDER = "manggo-free"

# (provider_id, 名称, 路径, 翻译窗口显示, 配置)，按 Manggo 中的排序排列
SERVICES = [
    ("bing", "", "/bing", 1, {"apiKey": PLACEHOLDER, "region": ""}),
    ("google", "", "/google", 1, {"apiKey": PLACEHOLDER, "model": "nmt"}),
    ("youdao", "有道翻译", "/youdao", 1,
     {"appKey": PLACEHOLDER, "appSecret": PLACEHOLDER, "domain": "computer"}),
    ("volcengine", "火山引擎翻译", "/volcengine", 1,
     {"accessKeyId": PLACEHOLDER, "secretAccessKey": PLACEHOLDER, "region": "cn-north-1"}),
    ("deeplx", "火山翻译", "/deeplx/volcengine", 0, {"accessToken": ""}),
    ("deeplx", "Bing翻译", "/deeplx/bing", 0, {"accessToken": ""}),
    ("deeplx", "Google翻译", "/deeplx/google", 0, {"accessToken": ""}),
]


def available():
    return DB_PATH.exists()


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _running_exe():
    """正在运行的 Manggo 可执行文件路径，未运行时返回 None"""
    if os.name == "nt":
        output = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-Process -Name Manggo -ErrorAction SilentlyContinue | Select-Object -First 1).Path"],
            capture_output=True, text=True,
        ).stdout.strip()
        return output or None
    pids = subprocess.run(["pgrep", "-x", "Manggo"], capture_output=True, text=True).stdout.split()
    if not pids:
        return None
    if sys.platform == "darwin":
        return "Manggo"
    return os.readlink("/proc/%s/exe" % pids[0])


def _quit():
    if sys.platform == "darwin":
        subprocess.run(["osascript", "-e", 'quit app "Manggo"'], capture_output=True)
    elif os.name == "nt":
        subprocess.run(["taskkill", "/IM", "Manggo.exe"], capture_output=True)
    else:
        subprocess.run(["pkill", "-x", "Manggo"], capture_output=True)


def _launch(exe):
    if sys.platform == "darwin":
        subprocess.run(["open", "-a", "Manggo"], capture_output=True)
    elif os.name == "nt":
        subprocess.Popen([exe], creationflags=subprocess.DETACHED_PROCESS)
    else:
        subprocess.Popen([exe], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


@contextmanager
def _app_closed():
    """Manggo 运行时先退出，写完后重新打开，避免内存中的旧配置覆盖写入"""
    exe = _running_exe()
    if exe:
        _quit()
        deadline = time.monotonic() + 10
        while _running_exe() and time.monotonic() < deadline:
            time.sleep(0.3)
        if os.name == "nt" and _running_exe():
            # 只驻留托盘时不响应关闭消息
            subprocess.run(["taskkill", "/F", "/IM", "Manggo.exe"], capture_output=True)
    try:
        yield
    finally:
        if exe:
            _launch(exe)


def _connect():
    return closing(sqlite3.connect(str(DB_PATH)))


def _local_rows(conn):
    """指向本地服务的翻译服务行，返回 (instance_id, 路径, 配置)"""
    rows = []
    query = "SELECT instance_id, config_json FROM provider_configs WHERE service_type = 'translation'"
    for instance_id, config_json in conn.execute(query):
        config = json.loads(config_json or "{}")
        match = LOCAL_URL.match(config.get("baseUrl") or "")
        if match:
            rows.append((instance_id, match.group(1), config))
    return rows


def _backup(conn):
    path = DB_PATH.with_name(DB_PATH.name + ".bak")
    if path.exists():
        return
    with closing(sqlite3.connect(str(path))) as target:
        conn.backup(target)


def configure(port):
    """写入指向本地服务的配置，返回是否有改动"""
    base = "http://127.0.0.1:%d" % port
    with _connect() as conn:
        rows = _local_rows(conn)
    stale = [(instance_id, path, config) for instance_id, path, config in rows
             if config["baseUrl"] != base + path]
    existing = {path for _, path, _ in rows}
    missing = [service for service in SERVICES if service[2] not in existing]
    if not stale and not missing:
        return False

    now = _now()
    with _app_closed(), _connect() as conn:
        _backup(conn)
        with conn:
            for instance_id, path, config in stale:
                config["baseUrl"] = base + path
                conn.execute(
                    "UPDATE provider_configs SET config_json = ?, updated_at = ? WHERE instance_id = ?",
                    (json.dumps(config, ensure_ascii=False), now, instance_id),
                )
            top = conn.execute("SELECT COALESCE(MAX(priority), 0) FROM provider_configs").fetchone()[0]
            for offset, (provider_id, name, path, visible, config) in enumerate(missing):
                config = dict(config, baseUrl=base + path)
                conn.execute(
                    "INSERT INTO provider_configs (instance_id, service_type, provider_id, plugin_id,"
                    " name, visible_in_translation_window, priority, config_json, created_at, updated_at)"
                    " VALUES (?, 'translation', ?, 'builtin', ?, ?, ?, ?, ?, ?)",
                    (str(uuid.uuid4()), provider_id, name, visible, top + len(missing) - offset,
                     json.dumps(config, ensure_ascii=False), now, now),
                )
    return True


def remove():
    """删除指向本地服务的配置，返回删除的数量"""
    with _connect() as conn:
        ids = [(instance_id,) for instance_id, _, _ in _local_rows(conn)]
    if not ids:
        return 0
    with _app_closed(), _connect() as conn:
        _backup(conn)
        with conn:
            conn.executemany("DELETE FROM provider_configs WHERE instance_id = ?", ids)
    return len(ids)
