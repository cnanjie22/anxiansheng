# -*- coding: utf-8 -*-
"""wechat_mp/fig_placement.py —— **代码管理配图位置**（2026-11-28 新增）

为什么需要这个模块
------------------
LLM 排版时，图的位置由模型自由决定，导致**漏图**：

    T038: md 5 张 -> layout 0 张   （全丢）
    T040: md 5 张 -> layout 2 张   （丢 3 张）

根因：图是「可选的加分项」，模型觉得某段不需要图就把图删了。
      提示词里写「宁可少放，不要凑数」进一步放大了这个问题。

后果：
    - 正文图数量不达标（preflight 硬伤）
    - 段落/图配比失控（有一段 0 图、有一段 3 图连着）
    - 每篇文章的视觉节奏随机，不利于账号风格统一

解法：**图的位置由代码接管，不交给 LLM**
    1. md 原文里已经写死了图的**确切位置**（`![alt](figmap:REF)` 紧跟在某段后）
    2. LLM 排版只负责「文字怎么排」，图块由本模块按 md 的锚点**强制插回**
    3. 已经在正确位置上的图**原地不动**（避免重复）
    4. LLM 把图放错位置（挪到别的段后面）-> 把**正文图与段落重新绑定**到 md 锚点

同时解决：
    - T038 的「🧪 炼金工具箱」被 LLM 当 h2 丢掉 -> 工具箱整体移入机器块

设计原则（与 layout_render 一致）：
    LLM 决定**结构**，代码决定**样式**与**位置**。
"""
from __future__ import annotations

import re

# md 里的图片引用
_MD_FIG_RE = re.compile(r"!\[([^\]]*)\]\(figmap:([^)\s]+)\)")

# 章节标题（## / ###）
_HEAD_RE = re.compile(r"^(#{2,3})\s*(.+?)\s*$", re.M)


def _norm(s: str) -> str:
    """归一化：去 markdown 标记、空白、标点，用于比对。"""
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"[*`>#]", "", s)
    s = re.sub(r"\s+", "", s)
    return s.strip()


def extract_md_figures(md: str) -> list[dict]:
    """从 md 原文抽出所有配图及其**上下文锚点**。

    返回 [{ref, alt, after_text, section}]：
      - ref        : fig key，如 'T038_lens'
      - alt        : 替代文字
      - after_text : 这张图前面那一段（去掉标记）的正文，用于锚定
      - section    : 所在小节标题
    """
    lines = md.split("\n")
    figs: list[dict] = []
    section = ""
    last_text = ""      # 最近一个非标题、非图、非空行、非 HTML 注释的文本行
    in_comment = False
    for ln in lines:
        s = ln.strip()
        if s.startswith("<!--"):
            in_comment = True
        if in_comment:
            if s.endswith("-->"):
                in_comment = False
            continue
        if not s:
            continue
        m = _HEAD_RE.match(ln)
        if m:
            section = m.group(2)
            last_text = ""
            continue
        fm = _MD_FIG_RE.fullmatch(s)
        if fm:
            figs.append({
                "ref": fm.group(2),
                "alt": fm.group(1),
                "after_text": last_text,
                "section": section,
            })
            continue
        # 记住最后一段文字（锚点）
        if s.startswith("|") or s.startswith(">"):
            pass          # 表格/引用不作为锚点，太脆
        else:
            last_text = s
    return figs


def _block_text(b: dict) -> str:
    """取块里可读的正文文字。"""
    if b.get("type") in ("steps", "bullets"):
        return " ".join(str(x) for x in (b.get("items") or []))
    if b.get("type") == "table":
        rows = b.get("rows") or []
        return " ".join(" ".join(str(c) for c in r) for r in rows)
    return str(b.get("text") or "")


def _block_is_image(b: dict) -> bool:
    return b.get("type") == "image"


def apply_figure_placement(blocks: list[dict], md: str,
                           keep_refs: set[str] | None = None) -> tuple[list[dict], list[str]]:
    """按 md 原文的图锚点，把配图重新绑定到 blocks 里。

    参数
    ----
    blocks : LLM 给的块列表（会被就地修改/返回新列表）
    md     : 文章原文（md），提供图的真实位置
    keep_refs : 这些 ref 属于机器块/二维码，**不要**当正文图处理

    返回
    ----
    (new_blocks, report)
      new_blocks : 处理后的块列表
      report     : 人类可读的日志
    """
    figs = [f for f in extract_md_figures(md)
            if (keep_refs is None or f["ref"] not in keep_refs)]
    if not figs:
        return blocks, ["[fig] 本篇无正文配图"]

    report: list[str] = []
    # 1) 先把 LLM 给的所有 image 块收起来（按 ref 索引）
    llm_images: dict[str, dict] = {}
    for b in blocks:
        if _block_is_image(b):
            llm_images.setdefault(b.get("ref", ""), b)
    # 2) 从 blocks 里移除 image 块（稍后按 md 锚点插回）
    rest = [b for b in blocks if not _block_is_image(b)]

    # 3) 建立「正文块 -> 归一化文本」索引，用于找锚点
    norm_blocks = [(_norm(_block_text(b)), i) for i, b in enumerate(rest)]

    # 4) 为每张图确定插入位置
    #    优先：紧跟在「after_text」对应的块后面
    #    兜底：放在该 section 的最后一个块后面
    #    再兜底：放在全文某个稳定位置（按 md 顺序对不上就按序补）
    md_refs = [f["ref"] for f in figs]
    placed: set[str] = set()
    inserts: dict[int, list[dict]] = {}   # rest 下标 -> [image block]

    for f in figs:
        ref = f["ref"]
        if ref in placed:
            continue
        anchor = _norm(f["after_text"])
        idx = None
        if anchor:
            # 找最匹配的后缀匹配（md 里可能是段落首句）
            for nt, i in norm_blocks:
                if not nt:
                    continue
                if nt == anchor or nt.endswith(anchor) or anchor.endswith(nt):
                    idx = i
                    break
        if idx is None and f["section"]:
            sec = _norm(f["section"])
            cand = [i for nt, i in norm_blocks if sec and sec in nt]
            if cand:
                idx = cand[-1]
        if idx is None:
            # 找不到锚点 -> 放到已放置的图之后 / 段落中部
            idx = len(rest) - 1
            report.append(f"[fig] {ref} 锚点未命中 -> 兜底放文末")
        img = llm_images.get(ref)
        if img is None:
            img = {"type": "image", "ref": ref, "alt": f["alt"], "emphasis": "none"}
            report.append(f"[fig] {ref} LLM 漏图 -> 代码补插")
        else:
            report.append(f"[fig] {ref} 重新绑定到 md 锚点")
        inserts.setdefault(idx, []).append(img)
        placed.add(ref)

    # 5) 重建块列表
    new_blocks: list[dict] = []
    for i, b in enumerate(rest):
        new_blocks.append(b)
        for img in inserts.get(i, []):
            new_blocks.append(img)

    # 6) LLM 给了但 md 里没有的图（幻觉/多配）-> 去掉
    for ref in llm_images:
        if ref not in placed and ref not in (keep_refs or set()):
            report.append(f"[fig] {ref} md 中不存在 -> 移除")

    return new_blocks, report
