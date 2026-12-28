# douyin-video-meta

解析抖音分享链接、短链或视频 ID，获取公开作品的封面、发布时间、城市编码、IP 属地、作者、标题、分享链接和平台当前返回的播放源，并可生成直观的 HTML 信息卡。

## 特性

- 仅使用 Python 标准库，Python 3.10+ 可直接运行，无需安装 `requests`。
- 首次运行自动检测 Python、包管理器、安装命令和网络能力；默认不静默安装系统软件。
- 自动识别分享文本、短链、网页链接和 15–21 位视频 ID。
- 输出结构化 JSON，也可输出 HTML 卡片。
- 可提取最新播放源，并用 HEAD 或 Range GET 检测当前可访问性。
- 内置常见城市映射；本地缺失时自动查询民政部行政区划公开页面，核验成功后写回缓存，核验失败才保留编码并标记待核验。
- 提供可选 HTTP API 和 OpenAPI 定义，供 ChatGPT Actions、远程 Agent 或 MCP 网关接入。
- 适配豆包、元宝、Claude Code、Claude.ai、ChatGPT 及其他支持 Agent Skills、HTTP Actions、MCP 或代码执行的宿主。

## 快速使用

首次安装或换设备后先自检：

```bash
python3 scripts/douyin_video_meta.py --doctor
```

Windows：

```powershell
python scripts\douyin_video_meta.py --doctor
```

解析元数据：

```bash
python3 scripts/douyin_video_meta.py "https://v.douyin.com/xxxx/"
```

解析并检测最新播放源：

```bash
python3 scripts/douyin_video_meta.py "https://v.douyin.com/xxxx/" --check-play
```

生成 HTML 卡片：

```bash
python3 scripts/douyin_video_meta.py "https://v.douyin.com/xxxx/" --html --check-play
```

城市编码默认自动联网核验并缓存。需要只使用本地映射时：

```bash
python3 scripts/douyin_video_meta.py "https://v.douyin.com/xxxx/" --no-online-city-lookup
```

联网核验但不写回缓存：

```bash
python3 scripts/douyin_video_meta.py "https://v.douyin.com/xxxx/" --no-cache-write
```

写入 HTML 文件：

```bash
python3 scripts/douyin_video_meta.py "https://v.douyin.com/xxxx/" --html --check-play --html-output card.html
```

Windows：

```powershell
python scripts\douyin_video_meta.py "https://v.douyin.com/xxxx/" --html --check-play
```

## 输出字段

| 字段 | 含义 |
|---|---|
| `aweme_id` | 抖音视频 ID |
| `publish_time` | 由 `create_time` 转换的北京时间 |
| `city_code` | 平台返回的行政区划码 |
| `city_name` | 本地映射或官方联网核验得到的城市名；失败时为 `null` |
| `city_resolution` | 城市名来源、核验状态、失败原因和缓存结果 |
| `ip_attribution` | 平台展示的 IP 属地，通常只到省级或国家/地区 |
| `author` | 作者昵称 |
| `cover_url` | 视频封面 URL |
| `title` | 作品文案 |
| `share_url` | 服务端返回的分享链接 |
| `play_sources` | 平台当前返回的播放地址、码率、尺寸、水印字段和可访问性检测结果 |

`city` 不等于真实 GPS 位置，`ip_attribution` 也不等于真实 IP 地址。播放地址是临时签名地址，可能过期；检测可播放不等于无水印、可下载或可二次分发。

## 安装到不同平台

完整说明见 [`references/platform-install.md`](references/platform-install.md)。

### 豆包

```text
C:\Users\house\Doubao\skills\douyin-video-meta
```

重启豆包或开启新会话后生效。

### Claude Code

```bash
cp -R douyin-video-meta ~/.claude/skills/
```

### 元宝

- 本地 Agent 环境：放入元宝当前支持的技能目录。
- 元宝开放平台：上传 Skill 包；需要线上服务时配置 Connector/MCP，并按平台流程审核上架。

### ChatGPT

ChatGPT 普通对话不能直接读取本地 `SKILL.md`。部署 `deploy/server.py` 后，在 GPT Actions 中导入 `deploy/openapi.json`，并把服务器地址替换为公网 HTTPS 地址。

### 其他支持代码执行或 MCP 的平台

- 有终端和文件系统：把目录放入该平台的技能目录，首次运行 `--doctor`。
- 只有代码执行沙箱：粘贴脚本或上传 ZIP，在沙箱中运行；若沙箱无外网，改用 HTTP API。
- 只有 MCP/HTTP 工具：把 `deploy/server.py` 暴露为 MCP 工具或 HTTP Action，并增加环境诊断、元数据、HTML 卡片、播放源检测四个工具入口。

## 可选 HTTP API

```bash
export DOUYIN_META_API_KEY="替换为强随机密钥"
python deploy/server.py
```

接口：

- `GET /v1/doctor`：返回运行环境诊断。
- `POST /v1/video-meta`：返回 JSON 元数据；可传 `check_play: true`。
- `POST /v1/video-card`：返回 HTML 卡片；可传 `check_play: true`。
- `GET /health`：健康检查。

请求示例：

```bash
curl -X POST http://127.0.0.1:8765/v1/video-meta \
  -H "Authorization: Bearer $DOUYIN_META_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"input":"https://v.douyin.com/xxxx/"}'
```

生产环境应使用 HTTPS、强随机密钥、速率限制和日志脱敏。

## 合规说明

仅处理用户主动提供的公开视频链接或 ID。不要绕过登录、验证码、设备风控、访问控制或批量限制；不要采集 Cookie、Token、真实 IP、设备标识等敏感信息。不得用于骚扰、人肉、诈骗、舆情攻击或其他违法用途。
