#!/usr/bin/env python3
"""安装与卸载 manggo-free-provider

交互式运行显示菜单；带 action 参数时直接执行对应操作
"""

import argparse
import sys

from installer import actions, status
from installer.paths import DEFAULT_PORT


def parse_port(text):
    error = actions.port_error(text)
    if error:
        raise argparse.ArgumentTypeError(error)
    return int(text)


def main():
    parser = argparse.ArgumentParser(description="安装与卸载 manggo-free-provider")
    parser.add_argument("action", nargs="?", choices=("install", "uninstall", "status"))
    parser.add_argument("--port", type=parse_port, default=DEFAULT_PORT, help="监听端口，默认 1188")
    parser.add_argument("--proxy", default="", help="代理地址，留空时读取系统代理")
    args = parser.parse_args()

    if args.action == "install":
        if not actions.install(port=args.port, proxy=args.proxy):
            sys.exit(1)
    elif args.action == "uninstall":
        actions.uninstall()
    elif args.action == "status":
        status.show_status()
    else:
        actions.menu()


if __name__ == "__main__":
    main()
