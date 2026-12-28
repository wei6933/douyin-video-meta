---
name: douyin-video-meta
description: Parse public Douyin share links or video IDs for cover URL, publish time, city code, IP attribution, author, title and share URL, and render a preview card. Use when the user sends a Douyin link and asks for metadata, location, publish time, cover, author, or an intuitive card. Works in Doubao, Claude Code, Yuanbao-compatible Agent Skills, and other agents that support filesystem skills.
---

# 抖音视频元数据与信息卡

## 适用范围

用户主动提供抖音分享文本、短链、网页链接或视频 ID，并要求：

- 解析发布时间、作者、封面、标题、城市编码、IP 属地、分享链接；
- 生成直观的视频信息卡；
- 核验某个公开作品的基础元数据；
- 把结果整理成 JSON、Markdown 或 HTML 预览。

只处理用户主动提供的公开作品。不要绕过登录、验证码、设备风控、访问控制、批量限制或平台条款。不要采集 Cookie、Token、真实 IP、设备标识等敏感信息。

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

3. 需要直接生成可预览 HTML 卡片时运行：

```bash
python3 scripts/douyin_video_meta.py "<抖音链接或视频ID>" --html
```

如果当前 Agent 支持文件预览，可把 HTML 写入临时文件并通过文件交付能力展示；如果只支持聊天内渲染，则把脚本输出的 HTML 作为代码块或按宿主支持的方式呈现。不要声称已经生成文件，除非确实写入并交付了文件。

4. 优先展示用户明确要求的字段：封面、发布时间、发布地点、作者。其他字段作为补充。
5. 城市名优先使用 `assets/city_codes.json`；映射缺失时保留 `city_code` 并标注“城市名待映射”，不要猜测。
6. 若接口失败，说明具体错误和可能原因，不尝试绕过风控，不伪造封面、时间、地点或作者。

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
    "share_url": "https://..."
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
```

封面必须使用脚本返回的真实 `cover_url`。如果宿主支持图片卡片，直接用该 URL 生成图片预览；不要用搜索到的相似商品图、头像或其他视频封面替代。

## 字段边界

- `publish_time` 来自 `create_time`，按北京时间 UTC+8 转换；只有接口实际返回时才展示。
- `city_code` 是平台返回的行政区划编码，可能来自发布时网络归属、运营商数据、账号或作品地区数据，不等同于实时 GPS 位置。
- `ip_attribution` 是平台展示的 IP 属地，通常只到省级或国家/地区，不等同于真实 IP 地址。
- `cover_url` 是作品封面资源，可能有有效期；失效时重新解析，不使用旧链接冒充当前封面。
- `share_url` 可能包含平台追踪参数；展示时可保留完整 URL，但不要把其中的 `did`、`iid` 等设备参数主动扩散给无关方。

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

## 失败排查

- `403 Blocked by ArgusSecurityPlugin`：缺少设备标识、签名、Cookie 或触发风控；不要绕过，改用官方授权接口、已部署服务或用户提供的公开页面信息。
- `status_code != 0`：检查视频是否删除、私密、地区不可见、ID 错误或参数失效。
- `city` 为空：不要用 `ip_attribution` 推断城市。
- `create_time` 为 `0` 或缺失：不要编造发布时间。
- 封面为空：只展示文字信息，并说明未取得封面。
- 短链解析失败：保留原始链接，让用户提供完整网页链接或视频 ID。

## 安全与隐私

- 不采集真实 IP、手机号、Cookie、Token、设备标识或用户身份信息。
- 不用于骚扰、人肉、诈骗、舆情攻击、批量抓取或其他违法用途。
- 不把城市编码解释成精确位置，不把 IP 属地解释成实时定位。
- 脚本只请求用户提供的公开视频详情端点，不执行登录、验证码绕过或签名伪造。
