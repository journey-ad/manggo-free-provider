"""启动项注册与卸载"""

import json
import os
import plistlib
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from installer.paths import (
    BASE_DIR,
    LABEL,
    LOG_NAME,
    SOURCE_DIRS,
    SOURCE_FILES,
    plist_path,
    startup_script,
    systemd_unit,
)


def launch_kind():
    if sys.platform == "darwin":
        return "LaunchAgent"
    if os.name == "nt":
        return "启动目录脚本"
    return "systemd 用户单元"


def log_hint(target):
    if sys.platform.startswith("linux"):
        return "journalctl --user -u %s" % LABEL
    return str(target / LOG_NAME)


def copy_sources(target):
    target.mkdir(parents=True, exist_ok=True)
    for name in SOURCE_FILES:
        shutil.copy2(BASE_DIR / name, target / name)
    for name in SOURCE_DIRS:
        destination = target / name
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(
            BASE_DIR / name,
            destination,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )


def _proxy_env(proxy):
    if not proxy:
        return {}
    return {"HTTPS_PROXY": proxy, "HTTP_PROXY": proxy}


def _write_launch_agent(target, port, proxy):
    path = plist_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    log = str(target / LOG_NAME)
    env = {"BRIDGE_PORT": str(port)}
    env.update(_proxy_env(proxy))
    config = {
        "Label": LABEL,
        "ProgramArguments": ["/usr/bin/python3", str(target / "main.py")],
        "WorkingDirectory": str(target),
        "EnvironmentVariables": env,
        "StandardOutPath": log,
        "StandardErrorPath": log,
        "RunAtLoad": True,
        "KeepAlive": True,
    }
    with path.open("wb") as file:
        plistlib.dump(config, file)
    subprocess.run(["launchctl", "unload", str(path)], capture_output=True)
    subprocess.run(["launchctl", "load", str(path)], capture_output=True)


def _remove_launch_agent():
    path = plist_path()
    if not path.exists():
        return
    subprocess.run(["launchctl", "unload", str(path)], capture_output=True)
    path.unlink()


def _kill_windows_process(target):
    """只结束运行安装目录 main.py 的 Python 进程"""
    script = (
        "Get-CimInstance Win32_Process -Filter \"Name LIKE 'python%%'\" | "
        "Where-Object { $_.CommandLine -like '*%s*main.py*' } | "
        "Invoke-CimMethod -MethodName Terminate | Out-Null" % target
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True)


def _write_windows_startup(target, port, proxy):
    python = Path(sys.executable)
    launcher = python.with_name("pythonw.exe")
    if not launcher.exists():
        launcher = python

    env = {"BRIDGE_PORT": str(port)}
    env.update(_proxy_env(proxy))
    env_lines = "".join(
        'wshShell.Environment("PROCESS")("%s") = "%s"\n' % item for item in env.items()
    )
    script = (
        'Set wshShell = CreateObject("WScript.Shell")\n'
        "%s"
        'wshShell.Run """%s"" ""%s\\main.py""", 0, False\n' % (env_lines, launcher, target)
    )
    path = startup_script()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(script, encoding="ascii")
    _kill_windows_process(target)
    subprocess.Popen(["wscript.exe", str(path)])


def _write_systemd_unit(target, port, proxy):
    unit = systemd_unit()
    unit.parent.mkdir(parents=True, exist_ok=True)
    env = {"BRIDGE_PORT": str(port)}
    env.update(_proxy_env(proxy))
    env_lines = "".join("Environment=%s=%s\n" % item for item in env.items())
    unit.write_text(
        "[Unit]\nDescription=manggo-free-provider\n\n"
        "[Service]\nWorkingDirectory=%s\nExecStart=%s %s/main.py\n%sRestart=always\n\n"
        "[Install]\nWantedBy=default.target\n"
        % (target, sys.executable, target, env_lines),
        encoding="utf-8",
    )
    subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True)
    subprocess.run(["systemctl", "--user", "enable", LABEL], capture_output=True)
    # 已在运行时 enable --now 不会重启，restart 让新配置生效
    subprocess.run(["systemctl", "--user", "restart", LABEL], capture_output=True)


def start_service(target, port, proxy):
    if sys.platform == "darwin":
        _write_launch_agent(target, port, proxy)
    elif os.name == "nt":
        _write_windows_startup(target, port, proxy)
    else:
        _write_systemd_unit(target, port, proxy)


def stop_service(target):
    if sys.platform == "darwin":
        _remove_launch_agent()
    elif os.name == "nt":
        script = startup_script()
        if script.exists():
            script.unlink()
        _kill_windows_process(target)
    else:
        subprocess.run(["systemctl", "--user", "disable", "--now", LABEL], capture_output=True)
        unit = systemd_unit()
        if unit.exists():
            unit.unlink()
            subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True)


def service_state(port, timeout=3):
    """服务健康检查结果，未运行或端口被其他程序占用时返回 None"""
    try:
        url = "http://127.0.0.1:%d/" % port
        with urllib.request.urlopen(url, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if payload.get("service") == "manggo-bridge":
            return payload
    except Exception:
        pass
    return None


def port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def wait_ready(port, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if service_state(port, timeout=1):
            return True
        time.sleep(0.5)
    return False
