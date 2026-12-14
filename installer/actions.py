"""安装、卸载与交互菜单"""

import shutil

from installer import manggo, status, ui
from installer.paths import configured_port, installed_env, target_dir
from installer.service import (
    copy_sources,
    launch_kind,
    log_hint,
    port_in_use,
    service_state,
    start_service,
    stop_service,
    wait_ready,
)


def port_error(text):
    if not text.isdigit() or not 1 <= int(text) <= 65535:
        return "端口无效"
    return None


def install(port=None, proxy=None):
    """未传参数时交互询问，取消时返回 None，否则返回是否成功"""
    if port is None:
        answer = ui.ask("监听端口", str(configured_port()), validate=port_error)
        if answer is None:
            return None
        port = int(answer)
    if proxy is None:
        proxy = ui.ask("代理地址，留空时读取系统代理", installed_env().get("HTTPS_PROXY", ""))
        if proxy is None:
            return None

    print()
    if port_in_use(port) and not service_state(port):
        print("  %s" % ui.red("端口 %d 已被占用" % port))
        return False

    target = target_dir()
    copy_sources(target)
    start_service(target, port, proxy)

    ui.row("目录", target)
    ui.row("启动", launch_kind())
    ui.row("代理", proxy or "读取系统代理")
    print()

    if not wait_ready(port):
        print("  %s" % ui.red("服务未响应"))
        ui.row("查看日志", log_hint(target))
        return False

    print("  %s  http://127.0.0.1:%d" % (ui.green("服务已启动"), port))
    if manggo.available():
        manggo.configure(port)
        print("  %s" % ui.green("已自动写入 Manggo 配置"))
    status.show_endpoints(port)
    return True


def uninstall(ask=False):
    """取消时返回 None"""
    target = target_dir()
    if ask and not ui.confirm("确认卸载"):
        return None

    stop_service(target)
    print()
    if manggo.available() and manggo.remove():
        print("  %s" % ui.green("已移除 Manggo 配置"))
    if target.exists():
        shutil.rmtree(target)
        print("  %s" % ui.green("已卸载"))
        ui.row("已删除", target)
    else:
        print("  %s" % ui.green("已清理启动项"))
    return True


def menu():
    ui.show_intro()
    while True:
        print()
        action = ui.choose_action()
        if action in (None, "quit"):
            print()
            return
        if action == "install":
            result = install()
        elif action == "uninstall":
            result = uninstall(ask=True)
        else:
            status.show_status()
            result = True
        # 取消时直接回到菜单
        if result is None:
            continue
        print()
        ui.pause()
