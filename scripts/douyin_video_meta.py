#!/usr/bin/env python3
"""Parse public Douyin video metadata and optionally render a card.

The script is intentionally dependency-free: it uses only the Python standard
library. It does not bypass login, captcha, risk control, or access controls.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

DETAIL_URL = "https://aweme.snssdk.com/aweme/v1/aweme/detail/"
BEIJING_TZ = timezone(timedelta(hours=8))
USER_AGENT = (
    "com.ss.android.ugc.aweme/290000 "
    "(Linux; Android 14; Pixel 7) "
    "AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"
)

BASE_PARAMS = {
    "aid": "1128",
    "app_name": "aweme",
    "version_code": "290000",
    "version_name": "29.0.0",
    "device_platform": "android",
    "os": "android",
    "channel": "googleplay",
    "device_type": "Pixel 7",
    "language": "zh",
    "region": "CN",
    "sys_region": "CN",
    "timezone_name": "Asia/Shanghai",
    "resolution": "1080*2400",
    "dpi": "420",
    "ac": "wifi",
    "app_language": "zh-Hans",
    "carrier_region": "CN",
    "mcc_mnc": "46001",
    "iid": "1",
    "device_id": "1",
    "openudid": "1",
    "cdid": "1",
    "install_id": "1",
}

CITY_CODE_PATTERN = re.compile(r"^\d{6}$")
AWEME_ID_PATTERN = re.compile(r"(?:/video/|/share/video/|aweme_id=)(\d{15,21})")
RAW_ID_PATTERN = re.compile(r"\b(\d{15,21})\b")


def extract_aweme_id(text: str) -> str | None:
    """Extract a video ID from a share text, URL, or raw ID."""
    if not text:
        return None
    match = AWEME_ID_PATTERN.search(text)
    if match:
        return match.group(1)
    match = RAW_ID_PATTERN.search(text)
    return match.group(1) if match else None


def http_get(url: str, timeout: int = 20) -> str:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json,text/html,*/*",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def resolve_short_url(url: str, timeout: int = 15) -> str:
    """Follow redirects for v.douyin.com short links without cookies."""
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.geturl()
    except urllib.error.HTTPError as exc:
        location = exc.headers.get("Location") if exc.headers else None
        if location:
            return urllib.parse.urljoin(url, location)
        return url
    except (urllib.error.URLError, TimeoutError):
        return url


def load_city_map(path: Path | None = None) -> dict[str, str]:
    """Load optional city mapping. Missing or invalid files are non-fatal."""
    candidates = [
        path,
        Path(__file__).resolve().parent.parent / "assets" / "city_codes.json",
        Path(__file__).resolve().parent.parent / "city_codes.example.json",
    ]
    for candidate in candidates:
        if candidate and candidate.exists():
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return {str(k): str(v) for k, v in data.items()}
            except (json.JSONDecodeError, OSError):
                continue
    return {}


def parse_create_time(value: Any) -> str | None:
    if value in (None, "", 0, "0"):
        return None
    try:
        timestamp = int(value)
    except (TypeError, ValueError):
        return None
    return datetime.fromtimestamp(timestamp, BEIJING_TZ).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def normalize_city_code(value: Any) -> str | None:
    if value in (None, "", 0, "0"):
        return None
    text = str(value).strip()
    return text if CITY_CODE_PATTERN.match(text) else None


def get_video_meta(input_text: str, city_map: dict[str, str] | None = None) -> dict[str, Any]:
    aweme_id = extract_aweme_id(input_text)
    final_url = input_text

    if not aweme_id and urllib.parse.urlparse(input_text).netloc:
        final_url = resolve_short_url(input_text)
        aweme_id = extract_aweme_id(final_url)

    if not aweme_id:
        raise ValueError("无法从输入中提取抖音视频 ID；请提供分享链接或 15-21 位视频 ID。")

    params = dict(BASE_PARAMS)
    params["aweme_id"] = aweme_id
    params["ts"] = str(int(time.time()))
    url = f"{DETAIL_URL}?{urllib.parse.urlencode(params)}"

    try:
        payload = json.loads(http_get(url))
    except json.JSONDecodeError as exc:
        raise RuntimeError("抖音接口未返回有效 JSON，可能触发风控、链接失效或需要更新请求参数。") from exc
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"请求失败：HTTP {exc.code}。不要绕过登录、验证码或设备风控。") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"网络请求失败：{exc.reason}") from exc

    status_code = payload.get("status_code")
    if status_code not in (0, "0"):
        raise RuntimeError(f"接口返回异常：{json.dumps(payload, ensure_ascii=False)[:1000]}")

    detail = payload.get("aweme_detail") or {}
    if not detail:
        raise RuntimeError("接口未返回 aweme_detail；视频可能已删除、私密、地区不可见或 ID 错误。")

    city_code = normalize_city_code(detail.get("city"))
    city_map = city_map if city_map is not None else load_city_map()
    cover = None
    video = detail.get("video") or {}
    cover_info = video.get("cover") or {}
    cover_urls = cover_info.get("url_list") or []
    if cover_urls:
        cover = cover_urls[0]

    author = detail.get("author") or {}
    return {
        "aweme_id": str(detail.get("aweme_id") or aweme_id),
        "publish_time": parse_create_time(detail.get("create_time")),
        "create_time_raw": detail.get("create_time"),
        "city_code": city_code,
        "city_name": city_map.get(city_code) if city_code else None,
        "ip_attribution": detail.get("ip_attribution"),
        "region": detail.get("region"),
        "title": detail.get("desc"),
        "author": author.get("nickname"),
        "author_unique_id": author.get("unique_id"),
        "cover_url": cover,
        "share_url": detail.get("share_url") or final_url,
        "source_url": input_text,
        "data_quality": {
            "publish_time_verified": bool(detail.get("create_time")),
            "city_mapped": bool(city_code and city_map.get(city_code)),
            "cover_available": bool(cover),
        },
        "boundary_notes": [
            "city 是平台返回的行政区划编码，不等同于实时 GPS 位置。",
            "ip_attribution 是平台展示的 IP 属地，不等同于真实 IP 地址。",
            "发布时间由 create_time 按北京时间 UTC+8 转换。",
        ],
    }


def render_card_html(meta: dict[str, Any]) -> str:
    def esc(value: Any) -> str:
        return (
            str(value if value is not None else "")
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#39;")
        )

    location = " / ".join(
        part for part in [meta.get("city_name"), meta.get("ip_attribution")] if part
    ) or "未返回"
    cover = meta.get("cover_url") or ""
    cover_block = (
        f'<img src="{esc(cover)}" alt="抖音视频封面" loading="lazy" '
        'onerror="this.closest(\'.cover\').classList.add(\'cover-fallback\');this.remove()">'
        if cover
        else '<div class="cover-empty">未获取到封面</div>'
    )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>抖音视频信息卡</title>
<style>
:root {{ color-scheme: light; font-family: -apple-system,BlinkMacSystemFont,\"Segoe UI\",\"PingFang SC\",\"Microsoft YaHei\",sans-serif; }}
* {{ box-sizing: border-box; }}
body {{ margin:0; min-height:100vh; display:grid; place-items:center; padding:24px; background:linear-gradient(135deg,#f6f7fb,#eef1f8); }}
.card {{ width:min(430px,100%); overflow:hidden; border-radius:24px; background:#fff; box-shadow:0 24px 70px rgba(20,28,50,.18); border:1px solid rgba(15,23,42,.08); }}
.cover {{ position:relative; aspect-ratio:4/3; background:#111827; }}
.cover img {{ width:100%; height:100%; object-fit:cover; display:block; }}
.cover::after {{ content:\"\"; position:absolute; inset:auto 0 0; height:42%; background:linear-gradient(transparent,rgba(0,0,0,.62)); }}
.badge {{ position:absolute; left:16px; top:16px; z-index:1; padding:7px 11px; border-radius:999px; color:#fff; background:rgba(0,0,0,.52); backdrop-filter:blur(10px); font-size:12px; letter-spacing:.04em; }}
.title {{ position:absolute; left:18px; right:18px; bottom:15px; z-index:1; color:#fff; font-size:17px; line-height:1.35; font-weight:700; text-shadow:0 2px 10px rgba(0,0,0,.55); }}
.cover-empty {{ display:grid; place-items:center; height:100%; color:#cbd5e1; }}
.body {{ padding:20px; }}
.author {{ display:flex; align-items:center; gap:10px; margin-bottom:16px; }}
.avatar {{ width:42px; height:42px; border-radius:50%; display:grid; place-items:center; color:#fff; font-weight:800; background:linear-gradient(135deg,#111827,#475569); }}
.author-name {{ font-size:16px; font-weight:800; color:#111827; }}
.author-sub {{ margin-top:2px; font-size:12px; color:#64748b; }}
.grid {{ display:grid; gap:10px; }}
.row {{ display:grid; grid-template-columns:76px 1fr; gap:12px; align-items:start; padding:12px 13px; border-radius:14px; background:#f8fafc; border:1px solid #eef2f7; }}
.label {{ color:#64748b; font-size:13px; }}
.value {{ color:#0f172a; font-size:14px; font-weight:650; line-height:1.45; word-break:break-word; }}
.note {{ margin:14px 2px 0; color:#94a3b8; font-size:12px; line-height:1.55; }}
a {{ color:#2563eb; text-decoration:none; }}
</style>
</head>
<body>
<article class="card">
  <div class="cover">
    <div class="badge">DOUYIN META</div>
    {cover_block}
    <div class="title">{esc(meta.get('title') or '抖音视频')}</div>
  </div>
  <div class="body">
    <div class="author">
      <div class="avatar">{esc((meta.get('author') or '抖')[:1])}</div>
      <div>
        <div class="author-name">{esc(meta.get('author') or '未知作者')}</div>
        <div class="author-sub">抖音公开作品元数据</div>
      </div>
    </div>
    <div class="grid">
      <div class="row"><div class="label">发布时间</div><div class="value">{esc(meta.get('publish_time') or '未返回')}</div></div>
      <div class="row"><div class="label">发布地点</div><div class="value">{esc(location)}</div></div>
      <div class="row"><div class="label">城市编码</div><div class="value">{esc(meta.get('city_code') or '未返回')}</div></div>
      <div class="row"><div class="label">视频 ID</div><div class="value">{esc(meta.get('aweme_id') or '')}</div></div>
    </div>
    <p class="note">城市编码与 IP 属地均不是实时定位或真实 IP；发布时间按北京时间转换。</p>
  </div>
</article>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="解析抖音公开视频元数据")
    parser.add_argument("input", help="抖音分享文本、短链、网页链接或视频 ID")
    parser.add_argument("--html", action="store_true", help="输出可直接预览的 HTML 卡片")
    parser.add_argument("--html-output", help="将 HTML 写入指定文件；不指定则输出到 stdout")
    parser.add_argument("--city-map", help="自定义城市编码 JSON 映射文件")
    args = parser.parse_args()

    city_map = load_city_map(Path(args.city_map)) if args.city_map else None
    try:
        meta = get_video_meta(args.input, city_map=city_map)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1

    if args.html:
        html = render_card_html(meta)
        if args.html_output:
            Path(args.html_output).write_text(html, encoding="utf-8")
            print(json.dumps({"ok": True, "html_file": args.html_output}, ensure_ascii=False))
        else:
            print(html)
    else:
        print(json.dumps({"ok": True, "data": meta}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
