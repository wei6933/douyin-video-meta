---
name: douyin-video-meta
description: 解析抖音分享链接或视频 ID，获取作品发布时间、城市行政区划码、IP 属地等公开元数据。适用于开发者调试、数据整理和字段核验；不用于绕过登录、风控、隐私限制或批量抓取非公开数据。
---

# 抖音视频元数据解析

## 适用场景

用户提供抖音分享文本、短链、网页链接或 `aweme_id`，需要获取：

- 视频发布/创建时间；
- 城市行政区划码；
- IP 属地；
- 国家/地区；
- 作品标题、作者、分享链接等基础信息。

## 先判断输入

从以下内容提取视频 ID：

- `https://www.douyin.com/video/<id>`
- `https://www.iesdouyin.com/share/video/<id>/`
- `https://v.douyin.com/<short_code>/`
- 分享文本中的 `数字 ID`

短链需要跟随一次 HTTP 重定向，从最终 URL 中提取 `/video/<id>`。不要把分享文本中的其他数字（如 `mid`、`iid`、`did`）误当成 `aweme_id`。

## 已验证的客户端详情接口

```http
GET https://aweme.snssdk.com/aweme/v1/aweme/detail/
```

也可尝试同构域名：

```text
https://api.amemv.com/aweme/v1/aweme/detail/
https://api-hl.amemv.com/aweme/v1/aweme/detail/
```

### 基础查询参数

```text
aweme_id=<视频ID>
aid=1128
app_name=aweme
version_code=290000
version_name=29.0.0
device_platform=android
os=android
channel=googleplay
device_type=Pixel 7
language=zh
region=CN
sys_region=CN
timezone_name=Asia/Shanghai
resolution=1080*2400
dpi=420
ac=wifi
app_language=zh-Hans
carrier_region=CN
mcc_mnc=46001
iid=1
device_id=1
openudid=1
cdid=1
install_id=1
ts=<当前秒级时间戳>
```

### 请求头

```http
User-Agent: com.ss.android.ugc.aweme/290000 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36
Accept: application/json
```

`ts` 每次请求使用当前秒级时间戳。设备参数可作为基础调试值，但不保证长期有效；若平台更新风控，需要使用真实客户端抓包得到的参数。

## 关键字段

成功响应结构：

```json
{
  "status_code": 0,
  "aweme_detail": {
    "aweme_id": "7722790030574026875",
    "create_time": 1798102177,
    "city": "450800",
    "ip_attribution": "广西",
    "region": "CN",
    "desc": "...",
    "share_url": "..."
  }
}
```

| 目标 | JSON 路径 | 说明 |
|---|---|---|
| 发布时间 | `aweme_detail.create_time` | Unix 秒级时间戳；当前接口未单独返回 `publish_time` 时，用该字段作为作品发布/创建时间。 |
| 城市编码 | `aweme_detail.city` | 行政区划代码，例如 `450800` 表示广西贵港市；需要映射为城市名。 |
| IP 属地 | `aweme_detail.ip_attribution` | 平台展示的 IP 属地，通常为省级或国家/地区，不保证精确到市。 |
| 国家/地区 | `aweme_detail.region` | 国家或地区编码，例如 `CN`。 |
| 标题 | `aweme_detail.desc` | 作品文案。 |
| 分享链接 | `aweme_detail.share_url` | 服务端返回的分享 URL。 |
| 作者 | `aweme_detail.author.nickname` | 作者昵称。 |

## 时间转换

`create_time` 是秒级 Unix 时间戳。默认按北京时间 `UTC+8` 输出：

```python
from datetime import datetime, timezone, timedelta

publish_time = datetime.fromtimestamp(
    aweme_detail["create_time"],
    timezone(timedelta(hours=8)),
).strftime("%Y-%m-%d %H:%M:%S")
```

## 城市编码映射

`city` 是行政区划码，不是城市名称。常见格式：

- `450000`：广西壮族自治区；
- `450800`：广西壮族自治区贵港市；
- `450100`：广西壮族自治区南宁市。

解析时应使用权威行政区划数据或本地映射表。不要仅凭 `ip_attribution` 推断 `city`，也不要把 `city` 解释成真实 GPS 位置。

## 字段边界

必须明确区分：

1. `create_time`：作品创建/发布时间；若服务端另有 `publish_time`，以实际响应为准。
2. `ip_attribution`：平台展示的 IP 属地，可能只到省、国家或地区。
3. `city`：服务端返回的城市行政区划编码，可能来自发布时网络归属、运营商数据、账号/作品地区数据或平台内部映射。
4. `aweme_poi_info`、`anchors`、`poi_biz`：作者挂载的 POI 或地点锚点，不等于 IP 属地。
5. `position`、`geofencing`：经纬度或地理围栏相关字段；为空时不能推断位置。

不能声称这些字段是用户实时定位、真实 IP 或精确到街道的位置。

## 标准输出格式

优先输出结构化结果：

```json
{
  "aweme_id": "7722790030574026875",
  "publish_time": "2026-12-24 16:49:37",
  "city_code": "450800",
  "city_name": "贵港市",
  "ip_attribution": "广西",
  "region": "CN",
  "title": "最后的最后 只不过是一场梦#选择失忆 #DJ阿智",
  "share_url": "https://www.iesdouyin.com/share/video/7722790030574026875/"
}
```

如果城市映射缺失，保留 `city_code` 并标注“城市名待映射”，不要编造。

## 失败排查

- `403 Blocked by ArgusSecurityPlugin`：网页端缺少设备标识、Cookie、签名或风控参数；不要尝试绕过风控，可改用真实客户端抓包参数或官方授权接口。
- `status_code != 0`：检查视频是否删除、私密、地区不可见、ID 错误或参数失效。
- `city` 为空：该作品可能没有城市编码，不能用 `ip_attribution` 强行补成市。
- `create_time` 为 `0`：可能是私密、删除、不可见或接口未返回有效时间。
- 短链解析失败：先跟随重定向，再从最终 URL 提取 ID。
- 字段缺失：以真实响应为准，不要根据旧样本假定所有视频都有 `city` 或 `ip_attribution`。

## 官方接口与商业数据的区别

- 抖音开放平台视频接口主要面向授权账号，通常返回 `create_time`、分享链接、互动数据等；POI 信息需要相应权限，且不等于 IP 属地。
- 火山引擎内容洞察的 `based_location.public_location` 可作为商业数据来源，但文档口径主要是 IP 属地/省级维度，城市字段是否有值取决于数据覆盖。
- 本 Skill 使用的是客户端公开详情端点的调试方法，不代表抖音官方开放 API；生产环境应遵守平台条款、隐私要求和数据使用规范。

## 安全与合规

- 只处理用户主动提供的公开视频链接或 ID。
- 不采集真实 IP、设备标识、手机号、Cookie、Token 或其他个人敏感信息。
- 不绕过登录、验证码、设备风控、访问控制或批量限制。
- 不把城市编码解释成精确 GPS、实时位置或用户身份信息。
- 不将接口结果用于骚扰、人肉、诈骗、舆情攻击或其他违法用途。
