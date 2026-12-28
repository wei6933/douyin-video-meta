# douyin-video-meta

解析抖音分享链接或视频 ID，获取公开作品的发布时间、城市行政区划码、IP 属地等元数据。

## 安装

把整个目录复制到豆包技能根目录：

```text
C:\Users\house\Doubao\skills\douyin-video-meta
```

安装后目录结构应为：

```text
douyin-video-meta/
├── SKILL.md
├── README.md
├── douyin_video_meta.py
└── city_codes.example.json
```

依赖：

```bash
pip install requests
```

## 使用

```bash
python douyin_video_meta.py "https://v.douyin.com/DjjhmjE7mEc/"
python douyin_video_meta.py 7722790030574026875
```

输出示例：

```json
{
  "aweme_id": "7722790030574026875",
  "publish_time": "2026-12-24 16:49:37",
  "city_code": "450800",
  "city_name": "贵港市",
  "ip_attribution": "广西",
  "region": "CN",
  "title": "最后的最后 只不过是一场梦#选择失忆 #DJ阿智",
  "author": "DJ阿智"
}
```

## 字段说明

- `publish_time`：由 `aweme_detail.create_time` 转换的北京时间。
- `city_code`：抖音返回的城市行政区划码。
- `city_name`：根据本地映射表解析的城市名；未覆盖时为 `null`。
- `ip_attribution`：平台展示的 IP 属地，通常只到省级或国家/地区。
- `region`：国家或地区编码。

`city` 不等于真实 GPS 位置，`ip_attribution` 也不等于真实 IP 地址。

## 合规说明

仅用于处理用户主动提供的公开视频链接或 ID。不要绕过登录、验证码、设备风控、访问控制或批量限制；不要采集 Cookie、Token、真实 IP、设备标识等敏感信息。
