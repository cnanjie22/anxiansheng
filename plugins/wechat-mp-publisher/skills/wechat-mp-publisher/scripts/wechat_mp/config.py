# -*- coding: utf-8 -*-
"""公众号配置：环境变量覆盖 + 公众号API.txt 回退。"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"
DATA_DIR = PROJECT_ROOT / "data"


def load_config() -> Dict[str, Any]:
    """读取 config/config.json（不存在则返回空配置）。"""
    path = CONFIG_DIR / "config.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_config(cfg: Dict[str, Any]) -> Path:
    """保存配置到 config/config.json。"""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    path = CONFIG_DIR / "config.json"
    path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def get_wechat_credentials() -> Dict[str, str]:
    """返回 {"appid", "secret", "name"}。"""
    from wechat_mp.client import _load_credentials

    creds = _load_credentials()
    cfg = load_config()
    name = cfg.get("wechat_name") or os.environ.get("WECHAT_NAME", "")
    if not name:
        raw = PROJECT_ROOT / "公众号API.txt"
        if raw.exists():
            lines = [ln.strip() for ln in raw.read_text(encoding="utf-8", errors="ignore").splitlines()]
            if len(lines) >= 2:
                name = lines[1]
    return {"appid": creds["appid"], "secret": creds["secret"], "name": name}


def get_account_settings() -> Dict[str, Any]:
    """公众号运营相关配置（作者、封面图、菜单等）。"""
    cfg = load_config()
    return {
        "author": cfg.get("author", "炼金"),
        "content_source_url": cfg.get("content_source_url", ""),
        "need_open_comment": cfg.get("need_open_comment", 0),
        "only_fans_can_comment": cfg.get("only_fans_can_comment", 0),
        "thumb_media_id": cfg.get("thumb_media_id", ""),
    }
