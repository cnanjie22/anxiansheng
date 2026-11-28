# -*- coding: utf-8 -*-
"""
公众号 API 配置与诊断工具。

用法:
    python wechat_mp/check.py          # 诊断连接 + 拉取账号信息
    python wechat_mp/check.py --ip     # 只显示本机出口公网 IP
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from wechat_mp.client import (
    ApiUnauthorizedError,
    IPNotWhitelistedError,
    WeChatError,
    WeChatMPClient,
)


def get_public_ip() -> str:
    """获取本机出口公网 IP。"""
    import requests

    for url in (
        "https://ipinfo.io/json",
        "https://api.ipify.org?format=json",
        "https://ifconfig.me/ip",
    ):
        try:
            r = requests.get(url, timeout=10)
            if r.ok:
                data = r.json() if "json" in r.headers.get("content-type", "") else None
                if isinstance(data, dict) and data.get("ip"):
                    return str(data["ip"])
                text = r.text.strip()
                if text and len(text) < 64 and all(c in "0123456789abcdefABCDEF.: " for c in text):
                    return text
        except Exception:
            continue
    return "获取失败"


def main() -> int:
    parser = argparse.ArgumentParser(description="公众号 API 连接诊断")
    parser.add_argument("--ip", action="store_true", help="仅显示本机出口公网 IP")
    parser.add_argument("--token", action="store_true", help="仅获取 access_token")
    parser.add_argument("--no-caps", action="store_true", help="跳过接口权限体检")
    args = parser.parse_args()

    client = WeChatMPClient()

    print("=" * 62)
    print("公众号: AlchemyIQ 炼金智术")
    print(f"AppID : {client.appid}")
    print("=" * 62)

    ip = get_public_ip()
    print(f"本机出口公网 IP: {ip}")

    if args.ip:
        return 0

    print("\n[1/2] 获取 access_token ...")
    try:
        token = client.get_access_token(force_refresh=True)
        print(f"  ✅ 成功: {token[:12]}...{token[-6:]}")
    except IPNotWhitelistedError as exc:
        print(f"  ❌ 失败: {exc.errmsg}")
        print(f"\n  ⛔ {exc.hint}")
        print(f"\n  请把 IP  {ip}  加入白名单后重试。")
        print("  后台路径: 微信公众平台 -> 设置与开发 -> 基本配置 -> IP白名单")
        return 40164
    except WeChatError as exc:
        print(f"  ❌ 失败: {exc}")
        return exc.errcode

    if args.token:
        return 0

    print("\n[2/2] 拉取公众号账号信息 ...")
    try:
        info = client.get_account_info()
        print("  ✅ 成功:")
        print(json.dumps(info, ensure_ascii=False, indent=4))
    except IPNotWhitelistedError as exc:
        print(f"  ❌ {exc.errmsg}\n  ⛔ {exc.hint}")
        return 40164
    except WeChatError as exc:
        print(f"  ❌ 失败: {exc}")
        return exc.errcode

    print("\n" + "=" * 62)
    print("✅ 全部通过，公众号 API 已配置就绪。")
    print("=" * 62)

    if not args.no_caps:
        report_capabilities(client)
    return 0


CAPABILITY_CHECKS = [
    ("草稿箱 draft/add",       "draft_add",      True),
    ("草稿列表 draft/batchget", "draft_batchget", True),
    ("素材统计 material/count", "material_count", True),
    ("JS-SDK ticket",           "jsapi_ticket",   True),
    ("已发布 freepublish",      "freepublish",    False),
    ("阅读统计 datacube",       "datacube",       False),
    ("自定义菜单 menu",         "menu",           False),
]


def report_capabilities(client: WeChatMPClient) -> None:
    """检测当前账号各接口的实际可用性（订阅号权限有限）。"""
    print("\n" + "=" * 62)
    print("接口权限体检")
    print("=" * 62)

    def probe(name: str) -> tuple[str, str]:
        try:
            if name == "draft_add":
                client.draft_batchget()
            elif name == "draft_batchget":
                client.draft_batchget()
            elif name == "material_count":
                client.get_material_count()
            elif name == "jsapi_ticket":
                client.get_jsapi_ticket()
            elif name == "freepublish":
                client.freepublish_batchget()
            elif name == "datacube":
                client.get_article_read_total("2026-11-19", "2026-11-26")
            elif name == "menu":
                client.get_menu()
            return "✅ 可用", ""
        except ApiUnauthorizedError:
            return "⛔ 无权限", "errcode 48001"
        except WeChatError as exc:
            return "⚠️ 异常", f"errcode {exc.errcode}"

    for label, key, _expected in CAPABILITY_CHECKS:
        status, detail = probe(key)
        print(f"  {status}  {label:<26} {detail}")

    print("\n📌 结论：")
    print("  · 发布路径 = 本地写稿 → draft/add → mp.weixin.qq.com 后台手动群发")
    print("  · 数据统计 = 后台手抄 → data/manual_stats.csv → review.py --csv")


if __name__ == "__main__":
    raise SystemExit(main())
