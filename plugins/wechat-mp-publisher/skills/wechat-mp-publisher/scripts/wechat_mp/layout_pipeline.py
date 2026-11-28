# -*- coding: utf-8 -*-
"""wechat_mp/layout_pipeline.py —— 把 LLM 排版决策接入发布流水线。

职责：
    data/layout/{TID}.json  ->  微信兼容 HTML
    assets/figs_map.json    ->  fig_key -> 微信素材库 URL

设计（与 layout_render.py 一致）：
    LLM 决定**结构**，代码决定**样式**。
    没有 layout.json 就退回 md_to_html（向后兼容，绝不因为排版失败而丢稿）。
"""
from __future__ import annotations

import json
from pathlib import Path

from wechat_mp import fig_placement, layout_render

import os

ROOT = Path(__file__).resolve().parent.parent
LAYOUT_DIR = ROOT / "data" / "layout"
FIGS_MAP = ROOT / "assets" / "figs_map.json"


def load_fig_urls(tid: str = "", map_path: Path | None = None) -> dict[str, str]:
    """figs_map.json -> {fig_key: url}。

    figs_map 的 key 形如 'T001/T001_scene.jpg'，而 layout 的 image.ref 是 'T001_scene'。
    这里同时建立两种索引：
        - 'T001_scene'            (纯 key，来自 layout.ref)
        - 'T001/T001_scene.jpg'   (原始 key)
    外加按 topic 的短 key 'scene' -> url，方便人工写 layout。
    """
    p = map_path or FIGS_MAP
    if not p.exists():
        return {}
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}

    urls: dict[str, str] = {}
    for k, v in raw.items():
        if not isinstance(v, dict):
            continue
        url = v.get("url") or ""
        if not url:
            continue
        urls[k] = url                                  # 'T001/T001_scene.jpg'
        stem = Path(k).stem                             # 'T001_scene'
        urls.setdefault(stem, url)
        topic = k.split("/")[0] if "/" in k else ""
        if topic:
            short = stem[len(topic) + 1:] if stem.startswith(topic + "_") else stem
            if short:
                urls.setdefault(f"{topic}/{short}", url)
    return urls




def _load_md(tid: str) -> str:
    """读文章 md 原文（用于取配图锚点）。失败返回空串。"""
    p = ROOT / "strategy" / "articles" / f"{tid}.md"
    if not p.exists():
        return ""
    try:
        return p.read_text(encoding="utf-8")
    except Exception:
        return ""


def _machine_refs(layout: dict) -> set[str]:
    """机器块 + 二维码占用的 fig ref（这些不当正文图处理）。"""
    refs: set[str] = set()
    for key in ("_machine", "_qr"):
        blob = str(layout.get(key) or "")
        for m in fig_placement._MD_FIG_RE.finditer(blob):
            refs.add(m.group(2))
    return refs


def render_topic(tid: str, layout_dir: Path | None = None,
                 map_path: Path | None = None) -> tuple[str | None, str]:
    """返回 (html, digest)。没有 layout.json 时返回 (None, "")。"""
    ld = layout_dir or LAYOUT_DIR
    layout = layout_render.load_layout(tid, ld)
    if not layout:
        return None, ""
    blocks = layout.get("blocks") or []
    if not blocks:
        return None, ""
    fig_urls = load_fig_urls(tid, map_path)
    # 注入给 layout_render，让 inline() 能解析 figmap: -> 微信 URL
    # （layout 路径不经过 publish.md_to_html 的 resolve_figmap）
    layout_render.set_fig_urls(fig_urls)

    # ---- 配图位置由代码接管（2026-11-28）----
    # 实测 LLM 会漏图：T038 5 张 -> 0 张，T040 5 张 -> 2 张。
    # md 原文已写死每张图的确切位置，这里按 md 锚点重新绑定。
    md_raw = _load_md(tid)
    if md_raw:
        keep = {f for f in _machine_refs(layout) }
        blocks, rep = fig_placement.apply_figure_placement(blocks, md_raw, keep_refs=keep)
        if os.environ.get("MP_DEBUG_FIG"):
            for line in rep:
                print("   ", line)

    html = layout_render.render_blocks(blocks, fig_urls)

    # 文末机器块（相关阅读 / 资料来源 / 关键词索引）由代码按固定样式接回。
    # 不走 LLM —— 实测交给 LLM 会被丢掉 7 段（2026-11-28）。
    machine = layout.get("_machine") or ""
    if machine:
        mh = layout_render.render_machine_blocks(machine)
        if mh:
            html += mh

    # 二维码：由代码插到「扫码加我微信」那句**前面**（LLM 会丢它）
    qr_md = layout.get("_qr") or ""
    if qr_md:
        qr_html = layout_render.render_qr_block(qr_md)
        if qr_html:
            html = _insert_qr(html, qr_html)

    digest = (layout.get("digest") or "").strip()
    return html, digest


def _insert_qr(html: str, qr_html: str) -> str:
    """把二维码插到「扫码」承接句所在段落之前。

    找不到就插到最末尾（宁可位置不完美，也不能没有二维码）。
    """
    import re as _re
    # 找含「扫码」的 <p> ... </p>
    for m in _re.finditer(r"<p[^>]*>(?:(?!</p>).)*?扫码(?:(?!</p>).)*?</p>", html, _re.S):
        return html[:m.start()] + qr_html + html[m.start():]
    return html + qr_html


def build_content_html(tid: str, raw: str, is_html_source: bool,
                       layout_dir: Path | None = None,
                       map_path: Path | None = None) -> tuple[str, str, str]:
    """统一入口。返回 (content_html, digest, source)。source: layout | html | md"""
    html, digest = render_topic(tid, layout_dir, map_path)
    if html:
        return html, digest, "layout"
    if is_html_source:
        return raw, "", "html"
    from wechat_mp.publish import md_to_html
    return md_to_html(raw), "", "md"
