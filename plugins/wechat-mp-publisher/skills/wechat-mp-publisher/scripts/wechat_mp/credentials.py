# -*- coding: utf-8 -*-
"""从 公众号API.txt 解析凭证。

支持两种排版：
    AppID: wxbxxxx            （键值同行，冒号或等号分隔）
    AppID
    wxbxxxx                  （标签单独一行，值在下一行）
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CRED_FILE = PROJECT_ROOT / "公众号API.txt"

_LABELS = {
    "appid": "appid",
    "app_id": "appid",
    "appsecret": "secret",
    "app_secret": "secret",
    "secret": "secret",
}

_VALUE_RE = re.compile(r"^[A-Za-z0-9_\-]{8,64}$")


def _norm(line: str) -> str:
    return line.strip().strip("﻿").strip()


def parse_credential_text(text: str) -> Dict[str, str]:
    """解析凭证文本，返回 {'appid':..., 'secret':...}。"""
    lines = [_norm(ln) for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]

    result: Dict[str, str] = {}

    # 形式一：键值同行（key: value / key = value）
    for ln in lines:
        for sep in (":", "=", "："):
            if sep in ln:
                key, _, value = ln.partition(sep)
                key = key.strip().lower().replace(" ", "_")
                value = value.strip()
                if key in _LABELS and value and not result.get(_LABELS[key]):
                    result[_LABELS[key]] = value
                break

    # 形式二：标签单独一行，值为下一行
    for idx, ln in enumerate(lines):
        key = ln.lower().replace(" ", "_")
        if key in _LABELS and idx + 1 < len(lines):
            nxt = lines[idx + 1]
            # 下一行不是新标签，且看起来像值
            if nxt.lower().replace(" ", "_") not in _LABELS and _VALUE_RE.match(nxt):
                result.setdefault(_LABELS[key], nxt)

    return result


def load_credentials() -> Dict[str, str]:
    """读取 AppID / AppSecret。环境变量优先。"""
    appid = os.environ.get("WECHAT_APPID", "").strip()
    secret = os.environ.get("WECHAT_APPSECRET", "").strip()

    if not (appid and secret):
        if CRED_FILE.exists():
            parsed = parse_credential_text(
                CRED_FILE.read_text(encoding="utf-8", errors="ignore")
            )
            appid = appid or parsed.get("appid", "")
            secret = secret or parsed.get("secret", "")

    if not appid or not secret:
        raise RuntimeError(
            "未找到 AppID / AppSecret。请设置环境变量 WECHAT_APPID / WECHAT_APPSECRET，"
            f"或确保 {CRED_FILE} 存在。"
        )
    return {"appid": appid, "secret": secret}
