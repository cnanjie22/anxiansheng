# -*- coding: utf-8 -*-
"""wechat_mp/layout_render.py —— 把 LLM 的排版决策渲染成微信兼容 HTML。

分工（关键设计）：
  【LLM】决定**结构**：哪些段落是结论卡 / 高亮 / 警示 / 步骤 / 表格 / 图
  【代码】决定**样式**：固定 design token + 微信安全降级

  为什么样式必须留在代码里：
  微信编辑器会**不可预测地剥离 CSS**。我们已经踩过 inline-block 的固定
  height 被剥 -> badge 塌成 0 高 -> 序号散架（后台预览才暴露）。
  任何「让模型直接吐 HTML」的方案都不可回归 —— 模型今天吐 height、
  明天吐 padding，样式在后台就散架，而且没有测试能提前发现。

  所以这里：
    - 块型白名单固定（12 种）
    - 每种块型的 HTML 由代码写死
    - LLM 只能选块型 + 选 emphasis，选错了也只是退回默认样式
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

# ------------------------------------------------------------------
# design token（与 strategy/风格指南.md 一致）
# ------------------------------------------------------------------
BRAND = "#1A7F5A"
BRAND_DARK = "#0E5C40"
BRAND_SOFT = "#EAF5F0"
INK = "#1F2329"
INK_SUB = "#5F6B7A"
RULE = "#E3E6E8"
WHITE = "#FFFFFF"

WARN_BG = "#FFF4E5"
WARN_BAR = "#D97706"
WARN_INK = "#8A4B08"

BODY_SIZE = "16px"
BODY_LH = "1.8"
PARA_GAP = "18px"
H2_SIZE = "18px"
H3_SIZE = "16px"
TBL_SIZE = "14px"


# ------------------------------------------------------------------
# 中文引号规范化
# ------------------------------------------------------------------
# 痛点：LLM 起草正文时经常混用英文直引号 "..." ，在微信正文里非常显眼。
# 微信/中文排版惯例：引号用「」或弯引号 “”。本项目统一用「」。
#
# 只对**中文正文**生效，code 块里的 " 是语法的一部分，绝不能动。
# 调用方（render_blocks）负责跳过 code。
import re as _re

# 直引号成对匹配：先匹配双引号对，避免把单个 " 误转
_CN_QUOTE_RE = _re.compile(r'"([^"\n]{1,40})"')


def cn_quotes(text: str) -> str:
    """把英文直引号对 "..." 转成中文书名引号「...」。

    规则：
      - 成对的 "..."  -> 「...」
      - 落单的 "      -> 保留（多半是代码/单位，贸然换会更糟）
      - 已经是「」的不动
    """
    if not text or '"' not in text:
        return text
    # 已用「」包裹的内容不再处理
    out = []
    idx = 0
    for m in _CN_QUOTE_RE.finditer(text):
        out.append(text[idx:m.start()])
        out.append("「" + m.group(1) + "」")
        idx = m.end()
    out.append(text[idx:])
    return "".join(out)


# ------------------------------------------------------------------
# figmap: -> 微信素材库 URL
# ------------------------------------------------------------------
# 为什么要在这里做：
#   publish.md_to_html 有 resolve_figmap()，但 LLM 排版路径走 layout_render，
#   不经过它。骨架模板里的 `![二维码](figmap:global/wechat_qrcode.png)`
#   在 layout 路径下会变成坏图（figmap: 不是有效 URL）。
#
# 所以 layout 路径必须自己解析一份。
# 找不到映射时**保留原样并跳过该图**（不渲染坏图），与 publish 行为一致。
_FIGMAP_RE = re.compile(r"!\[([^\]]*)\]\(figmap:([^)\s]+)\)")
_FIG_URLS: dict[str, str] = {}
# 二维码图片的 URL 集合（用于选样式：限宽 200px）
# 不能靠 URL 内容判断 —— 素材库 URL 是随机串，不含原始文件名。
_QR_URLS: set[str] = set()


def set_fig_urls(fig_urls: dict[str, str]) -> None:
    """由 layout_pipeline 调用，注入 fig_key -> url 映射。"""
    global _FIG_URLS, _QR_URLS
    _FIG_URLS = dict(fig_urls or {})
    _QR_URLS = {u for k, u in _FIG_URLS.items() if "qrcode" in k.lower()}


def _resolve_figmap(text: str) -> str:
    def repl(m):
        alt, key = m.group(1), m.group(2)
        url = _FIG_URLS.get(key, "")
        if not url:
            return ""          # 找不到就删掉这张图，不留坏图
        return f"![{alt}]({url})"
    return _FIGMAP_RE.sub(repl, text)

# ------------------------------------------------------------------
# 加粗率上限（降级保护）
# ------------------------------------------------------------------
# 实测（2026-11-27，修正统计口径后）：
#   我们 5 篇加粗/百字 = 1.07 ~ 1.69
#   量子位 0.4 ~ 0.7，机器之心 0.0 ~ 0.2
#   我们是对标号的 2~22 倍。
#
# 为什么这是问题：
#   加粗是**视觉锚点**，是稀缺资源。一段话里 4 处加粗 = 整段都在喊
#   = 等于没强调。读者（和微信的图文分析里的「重点突出」直觉）都会钝化。
#
# 注意：<strong> 几乎全部来自**原文 md 里的 ** 标记**（实测 30/31 ~ 46/48），
# 不是块级 emphasis 造成的。所以必须在渲染层做总量控制。
#
# 目标区间：对齐量子位 0.4 ~ 1.0 / 百字。
BOLD_RATE_MAX = 1.0      # 上限：超过就自动降级
BOLD_RATE_TARGET = 0.8   # 目标：保留到这个密度


def _strip_bold(html: str, keep: set[int]) -> str:
    """把第 keep 序号之外的 <strong> 降级成普通文字（去掉标签，保留文字）。

    keep 是要**保留**的 <strong> 的出现序号（从 0 开始，按出现顺序）。
    """
    out = []
    idx = 0
    pos = 0
    for m in re.finditer(r"<strong\b[^>]*>(.*?)</strong>", html, flags=re.S):
        out.append(html[pos:m.start()])
        if idx in keep:
            out.append(m.group(0))
        else:
            out.append(m.group(1))     # 去标签，保留文字
        idx += 1
        pos = m.end()
    out.append(html[pos:])
    return "".join(out)


def limit_bold(html: str) -> tuple[str, dict]:
    """把加粗率压到 BOLD_RATE_MAX 以内。返回 (html, 统计)。"""
    text = re.sub(r"<[^>]+>", "", html)
    wc = len(re.sub(r"\s", "", text))
    n = html.count("<strong")
    info = {"words": wc, "strong_before": n, "rate_before": 0.0,
            "strong_after": n, "rate_after": 0.0, "dropped": 0}
    if wc <= 0 or n == 0:
        return html, info

    rate = n / wc * 100
    info["rate_before"] = round(rate, 2)
    if rate <= BOLD_RATE_MAX:
        info["rate_after"] = rate
        info["strong_after"] = n
        return html, info

    # 超标：按密度保留前 N 个（优先保留靠前的，读者先看到）
    target = max(1, int(BOLD_RATE_TARGET * wc / 100))
    keep = set(range(min(target, n)))
    new_html = _strip_bold(html, keep)
    n2 = new_html.count("<strong")
    info["strong_after"] = n2
    info["rate_after"] = round(n2 / wc * 100, 2)
    info["dropped"] = n - n2
    return new_html, info

def _esc(s: str) -> str:
    return html.escape(s, quote=False)


def inline(text: str) -> str:
    """行内标记 -> HTML（与 publish.md_to_html 保持一致）。

    图片统一走微信素材库 URL（调用方先替换好 figmap:）。
    """
    # 中文引号规范化必须在 escape **之前**：
    # escape 会把 " 变成 &quot;，之后再匹配就找不到了。
    # code 块走 _code() 不经过这里，所以代码里的引号不受影响。
    text = cn_quotes(text)
    # figmap: -> 真实 URL（必须在 escape 之前，否则 & 会被转义）
    text = _resolve_figmap(text)
    text = _esc(text)
    # 二维码图：限宽 200px 居中 + 正确 data-ratio（原图 551x618 -> 0.89）
    # 正文配图：满宽 + 固定 0.72（1080x720）
    def _img_repl(m):
        alt, url = m.group(1), m.group(2)
        if url in _QR_URLS:
            return ('<img class="rich_pages wxw-img" data-src="' + url + '" src="' + url + '" '
                    'data-type="png" data-ratio="0.89" data-w="551" alt="' + alt + '" '
                    'style="max-width:200px;width:200px;display:block;margin:24px auto 8px;'
                    'border-radius:6px;box-shadow:0 2px 12px rgba(31,35,41,0.08);">')
        return ('<img class="rich_pages wxw-img" data-src="' + url + '" src="' + url + '" '
                'data-type="jpeg" data-ratio="0.72" data-w="1080" alt="' + alt + '" '
                'style="max-width:100%;display:block;margin:20px auto;'
                'border-radius:8px;box-shadow:0 2px 12px rgba(31,35,41,0.08);">')

    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", _img_repl, text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
                  r'<a href="\2" style="color:' + BRAND + r';text-decoration:none;'
                  r'border-bottom:1px solid ' + BRAND + r';">\1</a>', text)
    text = re.sub(r"\*\*([^*]+)\*\*",
                  r'<strong style="color:' + BRAND_DARK + r';background:' + BRAND_SOFT
                  + r';padding:1px 4px;border-radius:3px;font-weight:600;">\1</strong>', text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"`([^`]+)`",
                  r'<code style="background:' + BRAND_SOFT + r';padding:2px 6px;border-radius:3px;'
                  r'font-size:14px;color:' + BRAND_DARK + r';font-family:Menlo,Consolas,monospace;">\1</code>',
                  text)
    text = re.sub(r"~~([^~]+)~~", r"<s>\1</s>", text)
    return text


def _li_block(item_html: str, marker: str, marker_color: str) -> str:
    """渲染列表项（自绘 marker，微信不剥离 list 语义）。

    【微信安全】序号 badge 不能写 height / line-height：
    微信编辑器保存草稿时会剥掉 inline-block 的固定高，
    badge 塌成 0 高 -> 序号变裸数字、内容被挤到下一行散架。
    用 padding 撑高（微信不剥离 padding）。
    """
    if marker.isdigit():
        badge = (
            f'<span style="display:inline-block;min-width:18px;padding:2px 6px;'
            f'text-align:center;border-radius:4px;background:{marker_color};color:{WHITE};'
            f'font-size:12px;line-height:1.4;font-weight:700;'
            f'font-family:Arial,Helvetica,sans-serif;text-indent:0;'
            f'margin-right:8px;vertical-align:middle;">{marker}</span>'
        )
        pad = "padding-left:26px;text-indent:-26px;"
    else:
        badge = (
            f'<span style="display:inline-block;width:7px;height:7px;border-radius:50%;'
            f'background:{marker_color};margin-right:11px;vertical-align:middle;'
            f'text-indent:0;"></span>'
        )
        pad = "padding-left:20px;text-indent:-20px;"
    return (
        '<p style="margin:8px 0;font-size:' + BODY_SIZE + ';line-height:' + BODY_LH + ';'
        'color:' + INK + ';letter-spacing:.3px;' + pad + '">'
        + badge + item_html + "</p>"
    )


# ------------------------------------------------------------------
# 各块型渲染器
# ------------------------------------------------------------------
def _para(text: str, emph: str = "none") -> str:
    extra = ""
    if emph == "key":
        extra = f"color:{BRAND_DARK};"
    elif emph == "warn":
        extra = f"color:{WARN_INK};"
    return (f'<p style="font-size:{BODY_SIZE};line-height:{BODY_LH};'
            f'margin:{PARA_GAP} 0;color:{INK};letter-spacing:.3px;{extra}">'
            f"{inline(text)}</p>")


def _card(text: str, emph: str = "none") -> str:
    """结论卡：浅底 + 左品牌边 + 稍大字号（首屏黄金位）。"""
    return (f'<section style="background:{BRAND_SOFT};border-left:4px solid {BRAND};'
            f'border-radius:0 6px 6px 0;padding:16px 18px;margin:6px 0 20px;'
            f'line-height:{BODY_LH};font-size:17px;color:{INK};">'
            f"{inline(text)}</section>")


def _callout(text: str, emph: str = "none") -> str:
    """高亮块：品牌底 + 左侧粗条 + 品牌色标题感。"""
    return (f'<section style="background:{BRAND_SOFT};border-left:4px solid {BRAND};'
            f'border-radius:0 6px 6px 0;padding:14px 16px;margin:18px 0;'
            f'line-height:{BODY_LH};font-size:{BODY_SIZE};color:{INK};">'
            f"{inline(text)}</section>")


def _warn(text: str, emph: str = "none") -> str:
    """警示块：暖色底 + 左橙边。"""
    return (f'<section style="background:{WARN_BG};border-left:4px solid {WARN_BAR};'
            f'border-radius:0 6px 6px 0;padding:14px 16px;margin:18px 0;'
            f'line-height:{BODY_LH};font-size:{BODY_SIZE};color:{WARN_INK};">'
            f"{inline(text)}</section>")


def _cta(text: str, emph: str = "none") -> str:
    """文末转化块：品牌色加粗。"""
    return (f'<section style="background:{BRAND_SOFT};border-left:4px solid {BRAND};'
            f'border-radius:0 6px 6px 0;padding:14px 16px;margin:18px 0;'
            f'line-height:{BODY_LH};font-size:{BODY_SIZE};color:{INK};">'
            f'<strong style="color:{BRAND_DARK};font-weight:700;">{inline(text)}</strong>'
            f"</section>")


def _quote(text: str, emph: str = "none") -> str:
    return (f'<blockquote style="border-left:4px solid {BRAND};background:{BRAND_SOFT};'
            f'padding:12px 14px;margin:16px 0;color:{INK};font-size:{BODY_SIZE};'
            f'line-height:{BODY_LH};border-radius:0 4px 4px 0;">'
            f"{inline(text)}</blockquote>")


def _steps(items: list[str], emph: str = "none") -> str:
    out = [f'<section style="margin:16px 0;">']
    for i, it in enumerate(items, 1):
        out.append(_li_block(inline(it), str(i), BRAND))
    out.append("</section>")
    return "".join(out)


def _bullets(items: list[str], emph: str = "none") -> str:
    out = [f'<section style="margin:16px 0;">']
    for it in items:
        out.append(_li_block(inline(it), "●", BRAND))
    out.append("</section>")
    return "".join(out)


def _h2(text: str, emph: str = "none") -> str:
    return (f'<h2 style="font-size:{H2_SIZE};color:{BRAND_DARK};font-weight:700;'
            f'line-height:1.5;margin:34px 0 16px;padding:8px 0 8px 12px;'
            f'border-left:4px solid {BRAND};background:{BRAND_SOFT};'
            f'border-radius:0 4px 4px 0;">{inline(text)}</h2>')


def _h3(text: str, emph: str = "none") -> str:
    return (f'<h3 style="font-size:{H3_SIZE};color:{BRAND};font-weight:600;'
            f'line-height:1.5;margin:26px 0 12px;padding-bottom:6px;'
            f'border-bottom:1px solid {RULE};">{inline(text)}</h3>')


def _table(rows: list[list[str]], emph: str = "none") -> str:
    """表格：按列数降级字号（375px 手机上列多必须缩，否则横向溢出）。"""
    if not rows:
        return ""
    ncol = len(rows[0])
    if ncol >= 5:
        tbl_size, cell_pad = "12px", "5px 4px"
    elif ncol == 4:
        tbl_size, cell_pad = "12px", "6px 5px"
    elif ncol == 3:
        tbl_size, cell_pad = "13px", "8px 7px"
    else:
        tbl_size, cell_pad = TBL_SIZE, "10px 12px"
    out = [f'<table style="width:100%;max-width:100%;border-collapse:collapse;'
           f'font-size:{tbl_size};margin:18px 0;border:1px solid {RULE};'
           f'table-layout:fixed;word-break:break-word;overflow-wrap:anywhere;">'
           "<thead><tr>"]
    for c in rows[0]:
        out.append(f'<th style="border:1px solid {RULE};padding:{cell_pad};'
                   f'background:{BRAND_SOFT};text-align:left;font-weight:600;'
                   f'color:{BRAND_DARK};font-size:{tbl_size};word-break:break-word;">'
                   f"{inline(c)}</th>")
    out.append("</tr></thead><tbody>")
    for row in rows[1:]:
        out.append("<tr>")
        for c in row:
            out.append(f'<td style="border:1px solid {RULE};padding:{cell_pad};'
                       f'color:{INK};font-size:{tbl_size};line-height:1.6;'
                       f'word-break:break-word;">{inline(c)}</td>')
        out.append("</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def _code(text: str, lang: str = "", emph: str = "none") -> str:
    body = _esc(text)
    label = ""
    if lang:
        label = (f'<p style="margin:20px 0 0;font-size:12px;color:{INK_SUB};'
                 f'letter-spacing:.5px;">{_esc(lang.upper())}</p>')
    return (label +
            f'<pre style="background:{BRAND_SOFT};border-left:4px solid {BRAND};'
            f'padding:14px 16px;border-radius:0 6px 6px 0;font-size:13px;line-height:1.7;'
            f'font-family:Menlo,Consolas,monospace;white-space:pre-wrap;word-break:break-word;'
            f'overflow-x:auto;color:{INK};margin:0 0 4px;">{body}</pre>')


def _image(url: str, alt: str, emph: str = "none") -> str:
    if not url:
        return ""
    return (f'<img class="rich_pages wxw-img" data-src="{url}" src="{url}" '
            f'data-type="jpeg" data-ratio="0.72" data-w="1080" alt="{_esc(alt)}" '
            f'style="max-width:100%;display:block;margin:20px auto;'
            f'border-radius:8px;box-shadow:0 2px 12px rgba(31,35,41,0.08);">')


def _divider(emph: str = "none") -> str:
    return f'<hr style="border:none;border-top:1px solid {RULE};margin:30px 0;">'


RENDERERS = {
    "para": _para, "card": _card, "callout": _callout, "warn": _warn,
    "cta": _cta, "quote": _quote, "steps": _steps, "bullets": _bullets,
    "h2": _h2, "h3": _h3, "table": _table, "code": _code,
    "divider": _divider, "image": _image,
}


# ------------------------------------------------------------------
# 文末机器块（2026-11-28）
# ------------------------------------------------------------------
# 三种块，各自固定样式：
#   📎 相关阅读   -> 列表，每条一个「书名 —— 搜「关键词」」
#   📌 资料来源   -> 小字灰色，链接自动可点
#   🔎 关键词索引 -> 品牌浅底卡片，关键词加粗
# 这些块不进 LLM，也不计入加粗率（是元信息不是正文）。


def _machine_head(text: str) -> str:
    """机器块标题（emoji + 加粗文字）。

    注意：inline() 已经会把 `**xxx**` 变成 <strong>，
    所以这里**不能再包一层 <strong>**（会出现嵌套，微信里样式会跑）。
    """
    return (f'<p style="margin:22px 0 10px;font-size:{BODY_SIZE};line-height:{BODY_LH};'
            f'color:{INK};font-weight:700;">{inline(text)}</p>')


def _machine_note(text: str) -> str:
    """机器块里的小字说明。"""
    return (f'<p style="margin:8px 0 0;font-size:13px;line-height:1.7;color:#8A8F98;'
            f'font-style:normal;">{inline(text)}</p>')


def _machine_list(items: list[str]) -> str:
    """相关阅读列表。"""
    out = []
    for it in items:
        out.append(
            f'<p style="margin:6px 0;font-size:14px;line-height:1.7;color:{INK};'
            f'padding-left:2px;">· {inline(it)}</p>')
    return "".join(out)


def _machine_card(text: str) -> str:
    """关键词索引卡片（品牌浅底）。"""
    return (f'<section style="background:{BRAND_SOFT};border-left:4px solid {BRAND};'
            f'border-radius:0 6px 6px 0;padding:12px 14px;margin:14px 0;'
            f'font-size:14px;line-height:1.75;color:{INK};">{inline(text)}</section>')


def _machine_source(text: str) -> str:
    """资料来源（小字，链接可点）。"""
    return (f'<p style="margin:4px 0;font-size:12px;line-height:1.7;color:#9AA0A8;">'
            f'{inline(text)}</p>')


def _toolbox_line(text: str) -> str:
    """炼金工具箱里的正文行（正常字号）。"""
    return (f'<p style="margin:8px 0;font-size:15px;line-height:1.8;color:{INK};">'
            f'{inline(text)}</p>')


def _toolbox_note(text: str) -> str:
    """炼金工具箱里的小字斜体说明。"""
    return (f'<p style="margin:8px 0;font-size:13px;line-height:1.7;color:#8A8F98;">'
            f'<em>{inline(text)}</em></p>')


def render_qr_block(qr_md: str) -> str:
    """渲染微信二维码块（限宽 200px 居中）。

    qr_md 是 `![微信二维码](figmap:global/wechat_qrcode.png)` 这样的 markdown。
    找不到 URL 时返回空串（不渲染坏图）。
    """
    if not qr_md:
        return ""
    m = re.search(r"!\[([^\]]*)\]\(([^)\s]+)\)", qr_md)
    if not m:
        return ""
    alt, key = m.group(1), m.group(2)
    # key 形如 "figmap:global/wechat_qrcode.png" -> 剥掉前缀
    if key.startswith("figmap:"):
        key = key[len("figmap:"):]
    url = _FIG_URLS.get(key, "")
    if not url:
        return ""
    return ('<img class="rich_pages wxw-img" data-src="' + url + '" src="' + url + '" '
            'data-type="png" data-ratio="0.89" data-w="551" alt="' + alt + '" '
            'style="max-width:200px;width:200px;display:block;margin:24px auto 8px;'
            'border-radius:6px;box-shadow:0 2px 12px rgba(31,35,41,0.08);">')


def render_machine_blocks(machine_md: str) -> str:
    """把文末机器块（markdown 文本）渲染成 HTML。

    machine_md 是 llm_layout.split_machine_blocks 抽出来的原文。
    这里只做「段落切分 + 样式套用」，**不改内容**。

    四种块，靠标题行的 emoji 区分：
      🧪 炼金工具箱 -> 正文行 + 小字说明
      📎 相关阅读   -> 列表，每条一个「书名 —— 搜「关键词」」
      📌 资料来源   -> 小字灰色，链接自动可点
      🔎 关键词索引 -> 品牌浅底卡片，关键词加粗

    切分策略（2026-11-28 修）：
        先按 `---` 切「节」，再在节里按**行**处理。
        绝不能按段落（\n\n）切 —— 关键词索引的 4 行之间没有空行，
        按段落切会把 4 行并成 1 段，inline() 的 ** 跨行配对导致排版串味。
    """
    if not machine_md.strip():
        return ""
    NL = chr(10)
    DASH = NL + "---" + NL
    out: list[str] = []

    for sec in machine_md.split(DASH):
        sec = sec.strip()
        if not sec:
            continue
        lines = [x.strip() for x in sec.split(NL)]
        lines = [x for x in lines if x]
        if not lines:
            continue

        head = lines[0]
        body = lines[1:]

        # ---- 🧪 炼金工具箱 ----
        if "\U0001F9EA" in head:
            out.append(_machine_head(head))
            for r in body:
                if r.startswith("*") and r.rstrip().endswith("*"):
                    out.append(_toolbox_note(r.strip("*")))
                else:
                    out.append(_toolbox_line(r))
            continue

        # ---- 📌 资料来源 ----
        if "\U0001F4CC" in head:
            out.append(_machine_head(head))
            for r in body:
                out.append(_machine_source(r))
            continue

        # ---- 🔎 关键词索引（多行，每行一个「关键词 -> 资产」）----
        if "\U0001F50E" in head:
            out.append(_machine_head(head))
            for r in body:
                if r.startswith("*") and r.rstrip().endswith("*"):
                    out.append(_machine_note(r.strip("*")))
                else:
                    out.append(_machine_card(r))
            continue

        # ---- 📎 相关阅读 ----
        if "\U0001F4CE" in head:
            out.append(_machine_head(head))
            for r in body:
                if r.startswith("\u00B7"):
                    out.append(_machine_list([r.lstrip("\u00B7 ").strip()]))
                elif r.startswith("*") and r.rstrip().endswith("*"):
                    out.append(_machine_note(r.strip("*")))
                else:
                    out.append(_machine_note(r))
            continue

        # ---- 其它：不认识的标题，原样当说明行输出（不丢内容）----
        out.append(_machine_head(head))
        for r in body:
            out.append(_machine_note(r))
    return "".join(out)


def render_blocks(blocks: list[dict], fig_urls: dict[str, str]) -> str:
    """渲染块列表。fig_urls: {fig_key: 微信素材库URL}"""
    out: list[str] = []
    for b in blocks:
        t = b.get("type", "para")
        fn = RENDERERS.get(t)
        if fn is None:
            # 未知块型 -> 退化成普通段落（不丢内容）
            if isinstance(b.get("text"), str):
                out.append(_para(b["text"], b.get("emphasis", "none")))
            continue
        emph = b.get("emphasis", "none")
        if t == "image":
            ref = b.get("ref", "")
            url = fig_urls.get(ref, "")
            if not url:
                continue          # 没上传的图直接跳过，不留坏图
            out.append(_image(url, b.get("alt", ""), emph))
        elif t == "table":
            out.append(_table(b.get("rows", []), emph))
        elif t in ("steps", "bullets"):
            out.append(fn(b.get("items", []), emph))
        elif t == "code":
            # code 块里的 " 是语法的一部分，不能做中文引号转换
            out.append(_code(b.get("text", ""), b.get("lang", ""), emph))
        elif t == "divider":
            out.append(_divider(emph))
        else:
            out.append(fn(b.get("text", ""), emph))
    body = "\n".join(out)
    html = (f'<section style="font-size:{BODY_SIZE};line-height:{BODY_LH};color:{INK};'
            f'letter-spacing:.3px;word-break:break-word;">{body}</section>')
    # 加粗率降级保护（超过上限就自动去掉多余的 <strong>）
    html, _info = limit_bold(html)
    return html


def load_layout(tid: str, layout_dir: Path) -> dict | None:
    p = layout_dir / f"{tid}.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
