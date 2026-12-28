#!/usr/bin/env python3
"""Parse public Douyin video metadata and optionally render a card.

The script is intentionally dependency-free: it uses only the Python standard
library. It does not bypass login, captcha, risk control, or access controls.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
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


def http_request(url: str, timeout: int = 20, method: str = "GET", headers: dict[str, str] | None = None):
    request_headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json,text/html,*/*",
    }
    if headers:
        request_headers.update(headers)
    request = urllib.request.Request(url, headers=request_headers, method=method)
    return urllib.request.urlopen(request, timeout=timeout)


def http_get(url: str, timeout: int = 20) -> str:
    with http_request(url, timeout=timeout, method="GET") as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def resolve_short_url(url: str, timeout: int = 15) -> str:
    """Follow redirects for v.douyin.com short links without cookies."""
    try:
        with http_request(url, timeout=timeout, method="GET") as response:
            return response.geturl()
    except urllib.error.HTTPError as exc:
        location = exc.headers.get("Location") if exc.headers else None
        if location:
            return urllib.parse.urljoin(url, location)
        return url
    except (urllib.error.URLError, TimeoutError):
        return url


def run_command(cmd: list[str], timeout: int = 30) -> dict[str, Any]:
    """Run a read-only environment probe and return a compact result."""
    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return {
            "command": cmd,
            "ok": completed.returncode == 0,
            "returncode": completed.returncode,
            "stdout": completed.stdout.strip()[:1000],
            "stderr": completed.stderr.strip()[:1000],
        }
    except FileNotFoundError:
        return {"command": cmd, "ok": False, "returncode": None, "error": "command not found"}
    except subprocess.TimeoutExpired:
        return {"command": cmd, "ok": False, "returncode": None, "error": "timeout"}
    except OSError as exc:
        return {"command": cmd, "ok": False, "returncode": None, "error": str(exc)}


def python_version_tuple() -> tuple[int, int, int] | None:
    try:
        return sys.version_info[:3]
    except Exception:
        return None


def detect_environment() -> dict[str, Any]:
    """Detect Python and common package managers without installing anything."""
    version = python_version_tuple()
    python_ok = bool(version and version >= (3, 10, 0))
    candidates = ["python3", "python", "py"]
    executables = {name: shutil.which(name) for name in candidates}
    preferred = next((name for name in candidates if executables.get(name)), None)
    managers = {}
    for name in ["winget", "choco", "brew", "apt-get", "dnf", "yum", "pacman", "apk"]:
        path = shutil.which(name)
        if path:
            managers[name] = path

    install_commands: list[dict[str, str]] = []
    if not python_ok:
        system = platform.system().lower()
        if system == "windows":
            install_commands = [
                {"manager": "winget", "command": "winget install --id Python.Python.3.12 -e --accept-source-agreements --accept-package-agreements"},
                {"manager": "choco", "command": "choco install python312 -y"},
            ]
        elif system == "darwin":
            install_commands = [{"manager": "brew", "command": "brew install python@3.12"}]
        elif system == "linux":
            if "apt-get" in managers:
                install_commands.append({"manager": "apt-get", "command": "sudo apt-get update && sudo apt-get install -y python3 python3-pip"})
            elif "dnf" in managers:
                install_commands.append({"manager": "dnf", "command": "sudo dnf install -y python3 python3-pip"})
            elif "yum" in managers:
                install_commands.append({"manager": "yum", "command": "sudo yum install -y python3 python3-pip"})
            elif "pacman" in managers:
                install_commands.append({"manager": "pacman", "command": "sudo pacman -S --needed python python-pip"})
            elif "apk" in managers:
                install_commands.append({"manager": "apk", "command": "sudo apk add python3 py3-pip"})

    return {
        "platform": platform.platform(),
        "system": platform.system(),
        "python_executable": sys.executable,
        "python_version": ".".join(str(x) for x in version) if version else None,
        "python_ok": python_ok,
        "python_candidates": executables,
        "preferred_python": preferred,
        "package_managers": managers,
        "install_commands": install_commands,
        "auto_install_allowed": False,
        "auto_install_reason": "技能默认只做检测；安装系统级 Python 需用户明确授权，并由宿主在具备权限的终端执行。",
        "required_packages": [],
        "optional_packages": [],
        "network_required_for_video_check": True,
        "notes": [
            "核心解析、卡片和播放源检测只使用 Python 标准库，不需要 pip 安装第三方包。",
            "若宿主没有 Python，可按 install_commands 手动安装；安装后重新运行 --doctor。",
            "ChatGPT、Claude.ai 等无本地执行环境的平台，应使用 HTTP API 或手动粘贴脚本。",
        ],
    }


def check_play_url(url: str, timeout: int = 15) -> dict[str, Any]:
    """Check a temporary playback URL with HEAD, falling back to a ranged GET."""
    headers = {"Referer": "https://www.douyin.com/"}
    try:
        with http_request(url, timeout=timeout, method="HEAD", headers=headers) as response:
            return {
                "url": url,
                "ok": 200 <= response.status < 400,
                "status_code": response.status,
                "content_type": response.headers.get("Content-Type"),
                "content_length": response.headers.get("Content-Length"),
                "method": "HEAD",
                "checked_at": datetime.now(BEIJING_TZ).strftime("%Y-%m-%d %H:%M:%S"),
            }
    except urllib.error.HTTPError as exc:
        head_error = f"HTTP {exc.code}"
    except Exception as exc:  # noqa: BLE001 - network probe should remain non-fatal
        head_error = f"{type(exc).__name__}: {exc}"

    try:
        ranged_headers = dict(headers)
        ranged_headers["Range"] = "bytes=0-1023"
        with http_request(url, timeout=timeout, method="GET", headers=ranged_headers) as response:
            return {
                "url": url,
                "ok": 200 <= response.status < 400,
                "status_code": response.status,
                "content_type": response.headers.get("Content-Type"),
                "content_length": response.headers.get("Content-Length"),
                "method": "GET Range",
                "head_error": head_error,
                "checked_at": datetime.now(BEIJING_TZ).strftime("%Y-%m-%d %H:%M:%S"),
            }
    except Exception as exc:  # noqa: BLE001
        return {
            "url": url,
            "ok": False,
            "error": f"{type(exc).__name__}: {exc}",
            "head_error": head_error,
            "checked_at": datetime.now(BEIJING_TZ).strftime("%Y-%m-%d %H:%M:%S"),
        }


def extract_play_sources(detail: dict[str, Any]) -> dict[str, Any]:
    """Extract public playback fields and preserve watermark metadata."""
    video = detail.get("video") or {}
    sources: list[dict[str, Any]] = []
    for field, label in [
        ("play_addr", "默认播放源"),
        ("play_addr_h264", "H.264 播放源"),
        ("play_addr_265", "H.265 播放源"),
        ("play_addr_lowbr", "低码率播放源"),
        ("download_addr", "平台下载地址"),
    ]:
        item = video.get(field) or {}
        urls = item.get("url_list") or []
        if not urls:
            continue
        sources.append({
            "field": field,
            "label": label,
            "url": urls[0],
            "all_urls": urls,
            "width": item.get("width"),
            "height": item.get("height"),
            "data_size": item.get("data_size"),
            "uri": item.get("uri"),
            "watermark_hint": "download_addr 通常包含平台水印参数；播放源字段不等同于无水印承诺。" if field == "download_addr" else None,
        })
    return {
        "has_watermark": video.get("has_watermark"),
        "duration_ms": video.get("duration"),
        "sources": sources,
        "recommended": next((s for s in sources if s["field"] == "play_addr"), sources[0] if sources else None),
    }


def city_map_path() -> Path:
    """Return the writable local city-code cache used by this skill."""
    return Path(__file__).resolve().parent.parent / "assets" / "city_codes.json"


def load_city_map(path: Path | None = None) -> dict[str, str]:
    """Load optional city mapping. Missing or invalid files are non-fatal."""
    candidates = [
        path,
        city_map_path(),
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


def save_city_map(city_map: dict[str, str], path: Path | None = None) -> bool:
    """Persist newly verified codes. A read-only install must not fail parsing."""
    target = path or city_map_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(city_map, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return True
    except OSError:
        return False


def verify_city_code_online(code: str, timeout: int = 12) -> dict[str, Any]:
    """Verify a six-digit administrative code from an official public source."""
    if not CITY_CODE_PATTERN.match(code):
        return {"ok": False, "code": code, "error": "invalid administrative code"}

    province_code = code[:2]
    province_names = {
        "11": "北京市", "12": "天津市", "13": "河北省", "14": "山西省",
        "15": "内蒙古自治区", "21": "辽宁省", "22": "吉林省", "23": "黑龙江省",
        "31": "上海市", "32": "江苏省", "33": "浙江省", "34": "安徽省",
        "35": "福建省", "36": "江西省", "37": "山东省", "41": "河南省",
        "42": "湖北省", "43": "湖南省", "44": "广东省", "45": "广西壮族自治区",
        "46": "海南省", "50": "重庆市", "51": "四川省", "52": "贵州省",
        "53": "云南省", "54": "西藏自治区", "61": "陕西省", "62": "甘肃省",
        "63": "青海省", "64": "宁夏回族自治区", "65": "新疆维吾尔自治区",
    }
    province = province_names.get(province_code)
    if not province:
        return {"ok": False, "code": code, "error": "unknown province prefix"}

    year = datetime.now(BEIJING_TZ).year
    annual_url = f"https://www.mca.gov.cn/mzsj/xzqh/{year}/{year}1201.html"
    raw = ""
    try:
        raw = http_get(annual_url, timeout=timeout)
    except Exception:
        for fallback_year in range(year - 1, 2019, -1):
            fallback_url = (
                f"https://www.mca.gov.cn/mzsj/xzqh/{fallback_year}/"
                f"{fallback_year}1201.html"
            )
            try:
                raw = http_get(fallback_url, timeout=timeout)
                annual_url = fallback_url
                break
            except Exception:
                continue

    if not raw or code not in raw:
        query = urllib.parse.urlencode({
            "shengji": f"{province}（{province_code}）",
            "diji": "-1",
            "xianji": "-1",
        }, encoding="gb18030")
        query_url = "http://xzqh.mca.gov.cn/defaultQuery?" + query
        try:
            raw = urllib.request.urlopen(
                urllib.request.Request(query_url, headers={"User-Agent": USER_AGENT}),
                timeout=timeout,
            ).read().decode("gb18030", errors="replace")
            annual_url = query_url
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "code": code, "error": f"{type(exc).__name__}: {exc}"}

    row_pattern = re.compile(r"<tr[^>]*>(.*?)</tr>", re.IGNORECASE | re.DOTALL)
    cell_pattern = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.IGNORECASE | re.DOTALL)
    for row_html in row_pattern.findall(raw):
        if code not in row_html:
            continue
        cells = []
        for cell in cell_pattern.findall(row_html):
            text = re.sub(r"<[^>]+>", "", cell)
            text = re.sub(r"\s+", "", text)
            cells.append(text)
        code_index = next((i for i, value in enumerate(cells) if value == code), None)
        if code_index is None:
            continue
        candidates = []
        if code_index > 0:
            candidates.append(cells[code_index - 1])
        if code_index + 1 < len(cells):
            candidates.append(cells[code_index + 1])
        name = next(
            (value for value in candidates
             if value and re.search(r"(省|市|自治区|特别行政区|盟|州|地区)$", value)),
            None,
        )
        if not name:
            continue
        return {
            "ok": True,
            "code": code,
            "city_name": name,
            "province_name": province,
            "source": "民政部县以上行政区划代码",
            "source_url": annual_url,
            "verified_at": datetime.now(BEIJING_TZ).strftime("%Y-%m-%d %H:%M:%S"),
        }

    return {"ok": False, "code": code, "error": "official page did not return an exact matching row"}


def resolve_city_name(
    code: str | None,
    city_map: dict[str, str],
    *,
    online_lookup: bool = True,
    persist: bool = True,
) -> tuple[str | None, dict[str, Any]]:
    """Resolve a code through local cache, official lookup, then explicit failure."""
    if not code:
        return None, {"status": "missing_code", "online_lookup": online_lookup}

    local_name = city_map.get(code)
    if local_name:
        return local_name, {
            "status": "local_map",
            "source": "local city_codes.json",
            "online_lookup": online_lookup,
        }

    if not online_lookup:
        return None, {
            "status": "not_mapped",
            "online_lookup": False,
            "message": "本地映射缺失，且本次未启用联网核验。",
        }

    result = verify_city_code_online(code)
    if result.get("ok"):
        name = result["city_name"]
        city_map[code] = name
        saved = save_city_map(city_map) if persist else False
        result["status"] = "online_verified"
        result["cached"] = saved
        return name, result

    return None, {
        "status": "verification_failed",
        "online_lookup": True,
        "error": result.get("error"),
        "source_url": result.get("source_url"),
    }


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


def get_video_meta(
    input_text: str,
    city_map: dict[str, str] | None = None,
    *,
    online_city_lookup: bool = True,
    persist_city_cache: bool = True,
) -> dict[str, Any]:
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
    city_name, city_resolution = resolve_city_name(
        city_code,
        city_map,
        online_lookup=online_city_lookup,
        persist=persist_city_cache,
    )
    cover = None
    video = detail.get("video") or {}
    cover_info = video.get("cover") or {}
    cover_urls = cover_info.get("url_list") or []
    if cover_urls:
        cover = cover_urls[0]

    author = detail.get("author") or {}
    play_sources = extract_play_sources(detail)
    return {
        "aweme_id": str(detail.get("aweme_id") or aweme_id),
        "publish_time": parse_create_time(detail.get("create_time")),
        "create_time_raw": detail.get("create_time"),
        "city_code": city_code,
        "city_name": city_name,
        "city_resolution": city_resolution,
        "ip_attribution": detail.get("ip_attribution"),
        "region": detail.get("region"),
        "title": detail.get("desc"),
        "author": author.get("nickname"),
        "author_unique_id": author.get("unique_id"),
        "cover_url": cover,
        "play_sources": play_sources,
        "share_url": detail.get("share_url") or final_url,
        "source_url": input_text,
        "data_quality": {
            "publish_time_verified": bool(detail.get("create_time")),
            "city_mapped": bool(city_name),
            "city_verified_online": city_resolution.get("status") == "online_verified",
            "cover_available": bool(cover),
            "play_source_available": bool(play_sources.get("sources")),
        },
        "boundary_notes": [
            "city 是平台返回的行政区划编码，不等同于实时 GPS 位置。",
            "ip_attribution 是平台展示的 IP 属地，不等同于真实 IP 地址。",
            "发布时间由 create_time 按北京时间 UTC+8 转换。",
            "play_sources 是平台当前返回的临时播放地址，可能过期、失效或受网络环境影响；不保证无水印，也不用于绕过水印、登录、签名或风控。",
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

    city_display = meta.get("city_name")
    if not city_display and meta.get("city_code"):
        resolution = meta.get("city_resolution") or {}
        if resolution.get("status") == "verification_failed":
            city_display = f"{meta['city_code']}（官方核验失败）"
        elif resolution.get("status") == "not_mapped":
            city_display = f"{meta['city_code']}（未核验）"
        else:
            city_display = meta["city_code"]
    location = " / ".join(
        part for part in [city_display, meta.get("ip_attribution")] if part
    ) or "未返回"
    play = meta.get("play_sources") or {}
    recommended = play.get("recommended") or {}
    play_url = recommended.get("url") or ""
    access = play.get("access_check") or {}
    play_status = "可访问" if access.get("ok") else ("待检测" if not access else "不可访问")
    play_block = ""
    if play_url:
        play_block = f"""
      <div class=\"row play-row\"><div class=\"label\">播放源</div><div class=\"value\">
        <a href=\"{esc(play_url)}\" target=\"_blank\" rel=\"noreferrer\">打开最新临时播放地址</a>
        <div class=\"sub\">状态：{esc(play_status)}；{esc(recommended.get('width') or '未知')}×{esc(recommended.get('height') or '未知')}；字段：{esc(recommended.get('field') or '')}</div>
        <div class=\"sub\">临时签名地址，可能过期；不保证无水印。</div>
      </div></div>"""
    cover = meta.get("cover_url") or ""
    cover_block = (
        f'<img src=\"{esc(cover)}\" alt=\"抖音视频封面\" loading=\"lazy\" '
        'onerror=\"this.closest(\'.cover\').classList.add(\'cover-fallback\');this.remove()\">'
        if cover
        else '<div class="cover-empty">未获取到封面</div>'
    )

    return f"""<!doctype html>
<html lang=\"zh-CN\">
<head>
<meta charset=\"utf-8\">
<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">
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
.sub {{ margin-top:5px; color:#64748b; font-size:12px; line-height:1.45; word-break:break-all; }}
a {{ color:#2563eb; text-decoration:none; word-break:break-all; }}
</style>
</head>
<body>
<article class=\"card\">
  <div class=\"cover\">
    <div class=\"badge\">DOUYIN META</div>
    {cover_block}
    <div class=\"title\">{esc(meta.get('title') or '抖音视频')}</div>
  </div>
  <div class=\"body\">
    <div class=\"author\">
      <div class=\"avatar\">{esc((meta.get('author') or '抖')[:1])}</div>
      <div>
        <div class=\"author-name\">{esc(meta.get('author') or '未知作者')}</div>
        <div class=\"author-sub\">抖音公开作品元数据</div>
      </div>
    </div>
    <div class=\"grid\">
      <div class=\"row\"><div class=\"label\">发布时间</div><div class=\"value\">{esc(meta.get('publish_time') or '未返回')}</div></div>
      <div class=\"row\"><div class=\"label\">发布地点</div><div class=\"value\">{esc(location)}</div></div>
      <div class=\"row\"><div class=\"label\">城市编码</div><div class=\"value\">{esc(meta.get('city_code') or '未返回')}</div></div>
      <div class=\"row\"><div class=\"label\">视频 ID</div><div class=\"value\">{esc(meta.get('aweme_id') or '')}</div></div>
      {play_block}
    </div>
    <p class=\"note\">城市编码与 IP 属地均不是实时定位或真实 IP；发布时间按北京时间转换。播放源仅用于公开作品的临时播放，不代表无水印下载或绕过平台限制。</p>
  </div>
</article>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="解析抖音公开视频元数据")
    parser.add_argument("input", nargs="?", help="抖音分享文本、短链、网页链接或视频 ID")
    parser.add_argument("--html", action="store_true", help="输出可直接预览的 HTML 卡片")
    parser.add_argument("--html-output", help="将 HTML 写入指定文件；不指定则输出到 stdout")
    parser.add_argument("--city-map", help="自定义城市编码 JSON 映射文件")
    parser.add_argument(
        "--no-online-city-lookup",
        action="store_true",
        help="本地映射缺失时不联网核验，仅保留城市编码",
    )
    parser.add_argument(
        "--no-cache-write",
        action="store_true",
        help="联网核验成功后不写回本地 city_codes.json",
    )
    parser.add_argument("--doctor", action="store_true", help="检测 Python、网络、安装命令和技能运行环境")
    parser.add_argument("--check-play", action="store_true", help="对最新播放源执行 HEAD/Range GET 可访问性检测")
    parser.add_argument("--no-check-play", action="store_true", help="只返回播放源，不发起可访问性检测")
    args = parser.parse_args()

    if args.doctor:
        env = detect_environment()
        print(json.dumps({"ok": env["python_ok"], "data": env}, ensure_ascii=False, indent=2))
        return 0 if env["python_ok"] else 2

    if not args.input:
        parser.error("请提供抖音分享文本、短链、网页链接、视频 ID，或使用 --doctor 检测环境。")

    city_map = load_city_map(Path(args.city_map)) if args.city_map else None
    try:
        meta = get_video_meta(
            args.input,
            city_map=city_map,
            online_city_lookup=not args.no_online_city_lookup,
            persist_city_cache=not args.no_cache_write,
        )
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1

    if args.check_play and not args.no_check_play:
        recommended = (meta.get("play_sources") or {}).get("recommended") or {}
        url = recommended.get("url")
        if url:
            meta["play_sources"]["access_check"] = check_play_url(url)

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
