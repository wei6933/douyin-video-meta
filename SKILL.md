---
name: douyin-video-meta
description: Parse public Douyin share links or video IDs for cover URL, publish time, city code, IP attribution, author, title, share URL and current playable source, and render a preview card. Use when the user sends a Douyin link and asks for metadata, location, publish time, cover, author, playback link, or an intuitive card. Works in Doubao, Yuanbao, Claude Code, ChatGPT Actions and other agents that support filesystem skills, HTTP Actions, MCP or code execution.
---

# 抖音视频元数据与信息卡

## 适用范围

用户主动提供抖音分享文本、短链、网页链接或视频 ID，并要求：

- 解析发布时间、作者、封面、标题、城市编码、IP 属地、分享链接和平台当前返回的播放源；
- 生成直观的视频信息卡；
- 核验某个公开作品的基础元数据和播放地址可访问性；
- 把结果整理成 JSON、Markdown 或 HTML 预览。

只处理用户主动提供的公开作品。不要绕过登录、验证码、设备风控、访问控制、批量限制或平台条款。不要采集 Cookie、Token、真实 IP、设备标识等敏感信息。播放源只用于公开作品的临时播放，不承诺无水印，不用于绕过水印、签名、登录、风控或下载限制。

## 首次运行：先做环境自检

任何宿主第一次使用时，先在技能目录执行：

```bash
python3 scripts/douyin_video_meta.py --doctor
```

Windows 可使用：

```powershell
python scripts\douyin_video_meta.py --doctor
```

脚本会检测操作系统、Python 版本、`python3`/`python`/`py` 命令、常见包管理器和可执行安装命令。核心解析、HTML 卡片、播放源提取与 HEAD/Range 检测均只使用 Python 标准库，不需要 `pip install`。

- `python_ok=true`：直接使用 `preferred_python` 执行解析。
- `python_ok=false`：把 `install_commands` 原样交给用户，由用户明确授权后在有安装权限的终端执行；不要在后台静默安装系统软件。
- 没有本地执行能力的 ChatGPT、Claude.ai 网页端、元宝云端对话等平台，不假设本机 Python 可用；改用已部署的 HTTP API、MCP 网关，或让用户在具备代码执行能力的环境中运行脚本。
- 网络不可用时，只返回环境诊断，不伪造视频字段或播放地址。

## 标准执行流程

1. 从用户输入中提取 `aweme_id`。优先识别 `/video/<id>`、`/share/video/<id>/`、`aweme_id=<id>`；短链先跟随一次重定向。
2. 运行内置脚本。脚本只依赖 Python 标准库，不需要安装 `requests`：

```bash
python3 scripts/douyin_video_meta.py "<抖音链接或视频ID>"
```

Windows 可使用：

```powershell
python scripts\douyin_video_meta.py "<抖音链接或视频ID>"
```

3. 用户要求“能播放就直接贴最新链接”时，使用播放检测：

```bash
python3 scripts/douyin_video_meta.py "<抖音链接或视频ID>" --check-play
```

只提取地址、不发起网络探测时使用 `--no-check-play`。脚本优先选择 `play_addr`，同时保留 `play_addr_h264`、`play_addr_265`、`play_addr_lowbr` 和 `download_addr` 等字段；`download_addr` 中的水印参数或 `has_watermark` 都不能被解释为“无水印”。

4. 需要直接生成可预览 HTML 卡片时运行：

```bash
python3 scripts/douyin_video_meta.py "<抖音链接或视频ID>" --html --check-play
```

如果当前 Agent 支持聊天内 HTML 渲染，直接把脚本输出的 HTML 作为可预览内容展示；如果宿主只支持文件预览，可写入临时 HTML 并交付。不要声称已经生成文件，除非确实写入并交付了文件。

5. 优先展示用户明确要求的字段：封面、发布时间、发布地点、作者、最新可访问播放源。其他字段作为补充。
6. 城市名按“本地 `assets/city_codes.json` → 民政部行政区划查询平台联网核验 → 失败后保留编码并说明原因”的顺序处理。核验成功后自动缓存到本地映射，后续直接命中；联网失败、超时或官方页面没有精确匹配时，才显示“城市编码待核验”，不要猜测城市名。用户明确要求离线时使用 `--no-online-city-lookup`，要求只核验不写缓存时使用 `--no-cache-write`。
7. 若接口失败，说明具体错误和可能原因，不尝试绕过风控，不伪造封面、时间、地点、作者或播放链接。

## 输出格式

### JSON

```json
{
  "ok": true,
  "data": {
    "aweme_id": "7723518143704795903",
    "publish_time": "2026-12-26 15:55:01",
    "city_code": "330700",
    "city_name": "金华市",
    "ip_attribution": "浙江",
    "title": "整装待发#BSKA",
    "author": "BSKA香水曺",
    "cover_url": "https://...",
    "share_url": "https://...",
    "play_sources": {
      "has_watermark": null,
      "recommended": {
        "field": "play_addr",
        "url": "https://...",
        "width": 1080,
        "height": 1920
      },
      "access_check": {
        "ok": true,
        "status_code": 200,
        "content_type": "video/mp4",
        "method": "HEAD"
      }
    }
  }
}
```

### 聊天卡片文案

当宿主不能直接渲染 HTML 时，使用紧凑卡片：

```text
【抖音视频信息卡】
封面：<cover_url>
作者：<author>
发布时间：<publish_time>
发布地点：<city_name>（IP 属地：<ip_attribution>）
标题：<title>
最新播放源：<recommended.url>（<access_check.status_code> / <access_check.content_type>）
```

封面必须使用脚本返回的真实 `cover_url`。如果宿主支持图片卡片，直接用该 URL 生成图片预览；不要用搜索到的相似商品图、头像或其他视频封面替代。播放链接必须来自本次解析结果，并同时说明它是临时签名地址、不保证无水印；检测失败时不要把旧链接或猜测链接当作可播放地址。

## 字段边界

- `publish_time` 来自 `create_time`，按北京时间 UTC+8 转换；只有接口实际返回时才展示。
- `city_code` 是平台返回的行政区划编码，可能来自发布时网络归属、运营商数据、账号或作品地区数据，不等同于实时 GPS 位置。
- `ip_attribution` 是平台展示的 IP 属地，通常只到省级或国家/地区，不等同于真实 IP 地址。
- `cover_url` 是作品封面资源，可能有有效期；失效时重新解析，不使用旧链接冒充当前封面。
- `share_url` 可能包含平台追踪参数；展示时可保留完整 URL，但不要把其中的 `did`、`iid` 等设备参数主动扩散给无关方。
- `play_sources.recommended.url` 是接口当前返回的临时播放地址，可能因签名、时间、网络环境或平台策略失效。HEAD 成功或 Range GET 返回视频类型，只能证明该地址在检测时可访问，不能证明永久有效、无水印、可下载或可二次分发。
- `has_watermark` 是平台字段；`download_addr` 含 `watermark=1` 等参数也只说明下载地址的水印提示，不能反向证明 `play_addr` 无水印。

## 跨平台使用

### 豆包

把整个目录放到用户技能根目录：

```text
C:\Users\house\Doubao\skills\douyin-video-meta
```

或当前豆包工作区的用户技能目录。重启豆包或开启新会话后，技能列表应能发现 `SKILL.md`。豆包开放平台的 Plugin Skill 可按 `skills/douyin-video-meta/` 组织，并保留 `scripts/`、`assets/` 等资源目录。

### Claude Code / Claude Agent SDK

个人技能目录：

```text
~/.claude/skills/douyin-video-meta/
```

Windows：

```text
C:\Users\<用户名>\.claude\skills\douyin-video-meta\
```

项目级目录：

```text
.claude/skills/douyin-video-meta/
```

Claude Code 会在启动时读取 `name` 和 `description`，命中后加载本文件，并可通过 Bash 执行脚本。Claude.ai 网页端可按其自定义 Skill 上传入口打包 ZIP；API 环境若没有外网或不能安装依赖，应改用已部署的 HTTP API 或只返回静态说明。

### 元宝

元宝开放平台的 Skill 入口为 `SKILL.md`。若要上架或接入线上服务，按元宝开放平台要求完成企业资质、Skill 上传、Connector/MCP 配置和审核。普通本地使用时，可把本目录作为 Agent Skill 交给支持文件系统技能的元宝工作环境；若元宝当前客户端只支持平台审核后的技能，则需要通过开放平台发布。

### ChatGPT / GPTs

ChatGPT 普通对话不能直接读取本地 `SKILL.md` 并执行本机脚本。两种可用方式：

1. **GPT Action / OpenAPI：** 部署 `deploy/server.py` 或等价 HTTP 服务，在 GPT 编辑器的 Actions 中导入 `deploy/openapi.json`。该方式需要公网 HTTPS 地址；不要把本地 `localhost` 直接作为线上 Action 地址。
2. **手动粘贴：** 把 `SKILL.md` 内容和脚本粘贴到 GPT 自定义指令或代码环境中，由 GPT 按相同流程执行；这不是自动发现的本地 Skill。

## 宿主适配规则

- **豆包 / 元宝本地技能环境：** 首次调用先运行 `--doctor`；若支持终端和文件预览，直接执行脚本并渲染 HTML。若只能聊天输出，把 HTML 原样放入宿主支持的代码块或卡片能力。
- **Claude Code / Codex / 其他本地 Agent：** 安装到对应技能目录后，由宿主读取 `SKILL.md`，用其 Bash 工具执行；环境缺 Python 时先输出安装命令，不擅自改系统。
- **Claude.ai / ChatGPT 网页端：** 若没有本地终端，不声称已在本机检测；优先使用部署后的 HTTP API。ChatGPT 可通过 GPT Actions 导入 OpenAPI，Claude 可通过 MCP、HTTP 工具或用户手动粘贴脚本。
- **MCP 网关：** 可把 `deploy/server.py` 包成 MCP 工具，分别暴露元数据、HTML 卡片、播放源检测和环境诊断；工具描述中保留“不绕过风控、不承诺无水印”的边界。
- **无外网或接口风控：** 返回已取得的字段和明确错误，不重试伪造参数、不采集 Cookie/Token，不提供绕过方案。

## 失败排查

- `403 Blocked by ArgusSecurityPlugin`：缺少设备标识、签名、Cookie 或触发风控；不要绕过，改用官方授权接口、已部署服务或用户提供的公开页面信息。
- `status_code != 0`：检查视频是否删除、私密、地区不可见、ID 错误或参数失效。
- `city` 为空：不要用 `ip_attribution` 推断城市。
- `create_time` 为 `0` 或缺失：不要编造发布时间。
- 封面为空：只展示文字信息，并说明未取得封面。
- 短链解析失败：保留原始链接，让用户提供完整网页链接或视频 ID。
- 播放源 `ok=false`：说明检测时不可访问，不把该地址称为可播放；可重新解析获取新签名地址，仍失败则只返回元数据。
- `--doctor` 显示 Python 缺失：按平台安装命令处理；安装后重新自检。若宿主禁止系统安装，改用 HTTP API 或代码执行环境。

## 安全与隐私

- 不采集真实 IP、手机号、Cookie、Token、设备标识或用户身份信息。
- 不用于骚扰、人肉、诈骗、舆情攻击、批量抓取或其他违法用途。
- 不把城市编码解释成精确位置，不把 IP 属地解释成实时定位。
- 脚本只请求用户提供的公开视频详情端点，不执行登录、验证码绕过或签名伪造。
