# 跨平台安装与接入

## 通用目录

```text
douyin-video-meta/
├── SKILL.md
├── README.md
├── assets/
│   └── city_codes.json
├── scripts/
│   └── douyin_video_meta.py
├── deploy/
│   ├── server.py
│   └── openapi.json
└── references/
    └── platform-install.md
```

脚本只使用 Python 标准库，Python 3.10+ 可直接运行。

## 豆包

### 本地技能目录

Windows：

```powershell
git clone https://github.com/wei6933/douyin-video-meta.git "C:\Users\house\Doubao\skills\douyin-video-meta"
```

如果仓库结构尚未调整为 `scripts/`、`assets/`、`deploy/`，可把当前优化版目录整体覆盖到上述路径。

重启豆包或开启新会话后，发送抖音链接并要求“解析封面、发布时间、发布地点、作者并生成卡片”。

### 豆包开放平台 Plugin Skill

按豆包文档，Plugin 内技能放在 `skills/<skill-name>/SKILL.md`，可附带 `scripts/`、`assets/`、`references/`。独立开放平台 Skill 的上传入口和审核规则以豆包开放平台当前文档为准。

## Claude Code

个人安装：

```bash
mkdir -p ~/.claude/skills
cp -R douyin-video-meta ~/.claude/skills/
```

Windows PowerShell：

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills"
Copy-Item -Recurse -Force ".\douyin-video-meta" "$env:USERPROFILE\.claude\skills\"
```

项目级安装：

```bash
mkdir -p .claude/skills
cp -R douyin-video-meta .claude/skills/
```

Claude Code 启动时读取 `SKILL.md` 的 `name` 和 `description`，命中后执行脚本。

## Claude.ai

在支持自定义 Skill 上传的 Claude.ai 版本中，把整个 `douyin-video-meta` 目录压缩为 ZIP，通过 Settings → Features 或当前界面提供的自定义技能入口上传。

注意：

- Claude.ai、Claude Code、Claude API 的技能不会自动同步。
- Claude API 沙箱可能无外网且不能临时安装依赖；需要远程解析时使用已部署的 HTTP API。

## 元宝

元宝开放平台的 Skill 入口是 `SKILL.md`。若只使用本地 Agent 能力，可把目录放入当前元宝工作环境支持的技能目录；若要在元宝开放平台上架，需要：

1. 完成企业资质和应用创建；
2. 上传 Skill 包；
3. 如调用线上服务，配置 Connector/MCP；
4. 按需关联交互卡片；
5. 调试、测试、提测并等待平台评测上架。

普通元宝客户端的“技能”市场安装与开放平台开发者上架不是同一条路径。

## ChatGPT / GPTs

ChatGPT 不能仅凭本地 `SKILL.md` 自动执行本机脚本。推荐部署 HTTP API：

```bash
export DOUYIN_META_API_KEY="替换为强随机密钥"
python deploy/server.py
```

生产环境使用 HTTPS 反向代理或云函数暴露公网地址，然后：

1. 打开 ChatGPT GPT 编辑器；
2. 进入 Actions → Create new action；
3. 导入 `deploy/openapi.json`；
4. 把 `servers[0].url` 改成真实 HTTPS 地址；
5. 鉴权选择 API Key，Header 为 `Authorization`，值为 `Bearer <DOUYIN_META_API_KEY>`；
6. 在 GPT Instructions 中加入：

```text
当用户发送抖音链接或视频 ID，并要求解析封面、发布时间、发布地点、作者或生成卡片时，调用 getDouyinVideoMeta。若用户要求网页卡片，调用 getDouyinVideoCardHtml。只使用用户主动提供的公开链接，不绕过登录、风控或访问限制。
```

如果不部署 API，可把 `SKILL.md` 和 `scripts/douyin_video_meta.py` 内容粘贴到支持代码执行的 GPT 环境中，但这属于手动指令接入，不是自动发现的本地技能。

## 其他 Agent

支持 Agent Skills 的通用宿主通常读取：

```text
<skills-root>/douyin-video-meta/SKILL.md
```

常见候选根目录包括：

- `~/.agents/skills`
- `~/.gemini/skills`
- `~/.trae/skills`
- `~/.trae-cn/skills`
- `~/.qoder/skills`
- `~/.qoder-cn/skills`

不同宿主的实际目录可能不同，安装前以该宿主官方文档为准。若宿主没有文件系统技能能力，但支持 MCP、HTTP Action 或代码执行，可使用 `deploy/server.py` 或把脚本粘贴进代码环境。

## 验证

```bash
python scripts/douyin_video_meta.py "https://v.douyin.com/你的短链/"
python scripts/douyin_video_meta.py "https://v.douyin.com/你的短链/" --html
```

预期：

- JSON 模式返回 `ok: true`、`data`；
- HTML 模式返回可预览卡片；
- 城市映射缺失时 `city_name` 为 `null`，不猜测；
- 接口失败时返回明确错误，不伪造字段。
