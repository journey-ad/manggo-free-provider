# manggo-free-provider

Manggo 在近期的更新中移除了无需 key 的翻译服务商，免费用户已经无法免配置 key 使用，不过 Manggo 的翻译服务支持填写自定义地址。

这个项目在本地运行一个 HTTP 服务，把 Manggo 发来的请求转发到各家网页版的翻译接口，再把结果按 Manggo 期望的格式返回。

使用时不需要申请官方 API 凭据，只需把 Manggo 服务地址指向本地，配置选项中的密钥等可任意填写，无实际作用。

<details>
<summary>AI Agent 安装指南</summary>

### 无交互安装

```bash
python3 install.py install
python3 install.py install --port 1188 --proxy http://127.0.0.1:7890
```

| 参数 | 说明 |
|---|---|
| `--port` | 监听端口，默认 1188 |
| `--proxy` | 代理地址，留空使用系统代理 |

### 无交互卸载

```bash
python3 install.py uninstall
```

### 安装目录

| 平台 | 路径 |
|---|---|
| macOS | `~/Library/Application Support/ManggoBridge` |
| Windows | `%LOCALAPPDATA%\ManggoBridge` |
| Linux | `~/.local/share/manggo-bridge` |

### 验证

```bash
curl -s http://127.0.0.1:1188/
```

返回的 JSON 中 `service` 为 `manggo-bridge` 表示服务已启动。

### 服务地址

| 服务 | 地址 |
|---|---|
| Google | `http://127.0.0.1:1188/google` |
| Bing | `http://127.0.0.1:1188/bing` |
| 有道翻译 | `http://127.0.0.1:1188/youdao` |
| 火山引擎翻译 | `http://127.0.0.1:1188/volcengine` |
| DeepLX | `http://127.0.0.1:1188/deeplx/translate` |

在 Manggo 的服务设置里填入对应地址，凭据字段任意填写，无实际作用。

</details>

## 安装

```bash
python3 install.py
```

菜单提供安装、卸载和状态入口。安装时询问监听端口和代理地址：

- 端口默认 1188
- 代理地址留空则使用系统代理

## 卸载

```bash
python3 install.py
```

选择卸载，停止服务并删除开机启动项与安装目录。

## 服务地址

| 服务 | 地址 | 请求路径 |
|---|---|---|
| Google | `http://127.0.0.1:1188/google` | `GET/POST /google/language/translate/v2` |
| Bing | `http://127.0.0.1:1188/bing` | `POST /bing/translate?api-version=3.0` |
| 有道翻译 | `http://127.0.0.1:1188/youdao` | `POST /youdao/api` |
| 火山引擎翻译 | `http://127.0.0.1:1188/volcengine` | `POST /volcengine` |
| DeepLX | `http://127.0.0.1:1188/deeplx` | `POST /deeplx/translate`、`POST /deeplx/<后端>/translate` |

在 Manggo 的服务设置里填对应地址，凭据字段任意填写即可。

DeepLX 接口可以指定后端，未指定时按 google、bing、volcengine 的顺序尝试。

## 后端

| 后端 | 上游接口 |
|---|---|
| google | translate.google.com |
| bing | edge.microsoft.com |
| volcengine | translate.volcengine.com |
| youdao | dict-trans.youdao.com |

## 测试

```bash
python3 -m unittest discover tests
```

## 免责声明

本项目用于个人学习研究与网页交互能力验证，请勿用于大批量调用或商业化用途，由此产生的任何问题由使用者自行承担。
