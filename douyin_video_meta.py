#!/usr/bin/env python3
"""Douyin public video metadata parser.

Usage:
    python douyin_video_meta.py "https://v.douyin.com/xxxx/"
    python douyin_video_meta.py 7722790030574026875

The script only reads public video metadata returned by the client detail
endpoint. It does not bypass login, captcha, device risk control, or access
controls.
"""

from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests

DETAIL_URL = "https://aweme.snssdk.com/aweme/v1/aweme/detail/"
BEIJING_TZ = timezone(timedelta(hours=8))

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

HEADERS = {
    "User-Agent": (
        "com.ss.android.ugc.aweme/290000 "
        "(Linux; Android 14; Pixel 7) "
        "AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"
    ),
    "Accept": "application/json",
}


def extract_aweme_id(text: str) -> str | None:
    """Extract an aweme_id from a share text, URL, or raw ID."""
    patterns = [
        r"/video/(\d+)",
        r"/share/video/(\d+)",
        r"aweme_id=(\d+)",
        r"\b(\d{15,21})\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    return None


def resolve_short_url(url: str, timeout: int = 15) -> str:
    """Follow redirects for v.douyin.com short links."""
    try:
        response = requests.get(
            url,
            headers={"User-Agent": HEADERS["User-Agent"]},
            allow_redirects=True,
            timeout=timeout,
        )
        return response.url
    except requests.RequestException:
        return url


def load_city_map() -> dict[str, str]:
    """Load optional city mapping from the skill directory."""
    path = Path(__file__).with_name("city_codes.example.json")
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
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


def get_video_meta(input_text: str) -> dict[str, Any]:
    aweme_id = extract_aweme_id(input_text)

    if not aweme_id and urlparse(input_text).netloc:
        final_url = resolve_short_url(input_text)
        aweme_id = extract_aweme_id(final_url)

    if not aweme_id:
        raise ValueError("无法从输入中提取 aweme_id")

    params = dict(BASE_PARAMS)
    params["aweme_id"] = aweme_id
    params["ts"] = str(int(time.time()))

    response = requests.get(
        DETAIL_URL,
        params=params,
        headers=HEADERS,
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json()

    if payload.get("status_code") != 0:
        raise RuntimeError(f"接口返回异常: {payload}")

    detail = payload.get("aweme_detail") or {}
    city_code = detail.get("city")
    city_map = load_city_map()

    return {
        "aweme_id": detail.get("aweme_id", aweme_id),
        "publish_time": parse_create_time(detail.get("create_time")),
        "create_time_raw": detail.get("create_time"),
        "city_code": city_code,
        "city_name": city_map.get(str(city_code)) if city_code else None,
        "ip_attribution": detail.get("ip_attribution"),
        "region": detail.get("region"),
        "title": detail.get("desc"),
        "share_url": detail.get("share_url"),
        "author": (detail.get("author") or {}).get("nickname"),
    }


def main() -> None:
    if len(sys.argv) != 2:
        print("用法: python douyin_video_meta.py <分享链接或视频ID>")
        raise SystemExit(2)

    try:
        result = get_video_meta(sys.argv[1])
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
        raise SystemExit(1)

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
