# -*- coding: utf-8 -*-
"""
公众号发文助手：把 HTML/Markdown 文章推送到草稿箱或直接发布。

用法:
    # 存草稿
    python wechat_mp/publish.py --title "标题" --content-file article.html --cover cover.jpg --draft

    # 直接发布
    python wechat_mp/publish.py --title "标题" --content-file article.html --cover cover.jpg --publish
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from wechat_mp.client import (
    IPNotWhitelistedError,
    WeChatError,
    WeChatMPClient,
    normalize_author,
    normalize_title,
)


# ------------------------------------------------------------------
# 排版设计 token（与 strategy/风格指南.md §六 / 对标分析 §2 一致）
# ------------------------------------------------------------------
BRAND = "#1A7F5A"          # 品牌绿（唯一强调色）
BRAND_DARK = "#0E5C40"
BRAND_SOFT = "#EAF5F0"     # 浅品牌色（代码块/表头/加粗底）
INK = "#1F2329"            # 正文墨色
INK_SUB = "#5F6B7A"        # 次要文字
RULE = "#E3E6E8"           # 分隔线

BODY_SIZE = "16px"         # 正文字号
BODY_LH = "1.8"            # 行距
PARA_GAP = "18px"          # 段间距
H2_SIZE = "18px"
H3_SIZE = "16px"
TBL_SIZE = "14px"          # 表格字号（列多时降级到 13px）

# 正文配图映射：{文章ID/文件名: {"media_id": ..., "url": ...}}
# 正文图必须走微信素材库（material/add_material type=image），
# 外链图片在微信正文里不会显示。
FIGS_MAP_PATH = Path(__file__).resolve().parent.parent / "assets" / "figs_map.json"


# 二维码图片的 URL 集合（用于选样式：限宽 200px）
# 不能靠 URL 内容判断 —— 素材库 URL 是随机串，不含原始文件名。
# 由 resolve_figmap() 在替换 figmap: 时按 key 登记。
_QR_URLS: set[str] = set()


def load_figs_map() -> dict:
    """读取正文配图的 media_id -> url 映射（读不到返回空 dict）。"""
    try:
        if not FIGS_MAP_PATH.exists():
            return {}
        return json.loads(FIGS_MAP_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def resolve_figmap(markdown_text: str) -> str:
    """把 ![alt](figmap:KEY) 换成 ![alt](微信素材库URL)。

    - 找不到映射 -> 保留原样并由调用方报错（避免生成坏图）
    - 已上传过的 URL 直接复用，不重复上传
    """
    figs = load_figs_map()
    if not figs:
        return markdown_text

    def repl(m):
        alt, key = m.group(1), m.group(2)
        meta = figs.get(key)
        if not meta:
            return m.group(0)
        url = meta.get("url") or ""
        if not url:
            return m.group(0)
        if "qrcode" in key.lower():
            _QR_URLS.add(url)
        return f"![{alt}]({url})"

    return re.sub(r"!\[([^\]]*)\]\(figmap:([^)\s]+)\)", repl, markdown_text)


def _li_block(item_html: str, marker: str, marker_color: str) -> str:
    """渲染一个列表项。

    **不用 <ol>/<ul>/<li>**：微信编辑器保存时会剥离 list 语义，
    序号会变成正文里的裸文本，列表在后台预览里散架。

    这里用两层：
      - 外层 <section> position:relative  —— 承载绝对定位的 marker
      - 内层 <p> padding-left 让正文避开 marker

    marker 是自绘的（数字 / 圆点），不依赖浏览器 list-style，
    微信渲染保留度最高。

    marker 用 inline-block + 圆角背景块（数字）或纯色点（圆点），
    视觉上比微信默认的 "1." 干净。
    """
    if marker.isdigit():
        # 【微信安全】序号 badge 不能写 height / line-height。
        # 微信编辑器保存草稿时会剥掉 inline-block 的固定高，
        # badge 塌成 0 高 -> 序号变裸数字、内容被挤到下一行散架。
        # 用 padding 撑高（微信不剥离 padding），并去掉 padding-left:
        # badge 在行内流里，padding-left 会让首行多缩进一格。
        badge = (
            f'<span style="display:inline-block;min-width:18px;padding:2px 6px;'
            f'text-align:center;border-radius:4px;background:{marker_color};color:#FFFFFF;'
            f'font-size:12px;line-height:1.4;font-weight:700;'
            f'font-family:Arial,Helvetica,sans-serif;text-indent:0;'
            f'margin-right:8px;vertical-align:middle;">{marker}</span>'
        )
        # 悬挂缩进：首行负缩进把 badge 拉到最左，续行靠 padding-left 对齐文字
        pad = "padding-left:26px;text-indent:-26px;"
    else:
        # 圆点同理：不用 height，改用 padding 撑出直径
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


def _wrap_lead(body: str) -> str:
    """把「结论先行」小节的第一段渲染成结论卡片。

    首屏黄金位：微信分享/列表里读者只看得到第一屏，
    结论卡片（浅底 + 左边框 + 稍大字号）让第一眼就抓到核心结论。
    """
    # 定位 H2「结论先行」之后的第一段 <p>...</p>
    m = re.search(
        r'(<h2[^>]*>(?:结论先行|结论|先说结果)[^<]*</h2>)\s*'
        r'<p style="[^"]*">(?P<inner>.*?)</p>',
        body,
        re.S,
    )
    if not m:
        return body

    inner = m.group("inner")
    card = (
        f'<section style="background:{BRAND_SOFT};border-left:4px solid {BRAND};'
        f'border-radius:0 6px 6px 0;padding:16px 18px;margin:6px 0 20px;'
        f'line-height:{BODY_LH};font-size:17px;color:{INK};">'
        f"{inner}</section>"
    )
    return body[:m.start()] + m.group(1) + card + body[m.end():]


def _wrap_cta(body: str) -> str:
    """把文末「回复「X」，拿走《...》」渲染成品牌色 CTA 块。

    对标账号的高转化做法：钩子不能只是一行普通文字，
    要做成视觉上"可点"的模块（底色块 + 品牌色左边框）。
    """
    pat = re.compile(
        r'<p[^>]*>(?P<pre>[^<]*?)'
        r'<strong[^>]*>(?P<kw>[^<]*?)</strong>'
        r'(?P<rest>[^<]*?)</p>'
    )

    def repl(m: re.Match) -> str:
        pre = m.group("pre").strip()
        kw = m.group("kw")
        rest = m.group("rest").strip()
        if "\u56de\u590d" not in kw and "\u62ff\u8d70" not in kw:
            return m.group(0)
        inner = (pre + " " if pre else "") + kw
        if rest:
            inner += " " + rest
        return (
            f'<p style="margin:0;"><section style="background:{BRAND_SOFT};'
            f'border-left:4px solid {BRAND};border-radius:0 6px 6px 0;'
            f'padding:14px 16px;margin:18px 0;line-height:{BODY_LH};'
            f'font-size:{BODY_SIZE};">'
            f'<strong style="color:{BRAND_DARK};font-weight:700;">{inner}</strong>'
            f"</section></p>"
        )

    return pat.sub(repl, body)


def md_to_html(markdown_text: str) -> str:
    """轻量 Markdown -> HTML（标题/粗体/列表/引用/链接/图片/表格/代码/分隔线）。

    微信编辑器只支持有限标签，这里输出尽量兼容的内联样式。
    排版规范见 strategy/风格指南.md §六 / strategy/对标账号分析.md §2。
    """
    # 去掉 HTML 注释（内部元信息，不进正文）
    markdown_text = re.sub(r"<!--.*?-->", "", markdown_text, flags=re.DOTALL)

    # 正文配图：figmap:KEY -> 微信素材库 URL
    markdown_text = resolve_figmap(markdown_text)

    lines = markdown_text.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    in_code = False
    code_lang = ""
    code_buf: list[str] = []
    in_ul = False
    in_ol = False
    in_ul_item = False   # 上一行是否为列表项（用于续行判定）
    in_ol_item = False
    ol_num = 0          # ol 序号计数器（自绘 marker 用）
    in_table = False
    tbl_size = TBL_SIZE

    def close_lists():
        nonlocal in_ul, in_ol, in_ul_item, in_ol_item, ol_num
        if in_ul:
            out.append("</section>")
            in_ul = False
            in_ul_item = False
        if in_ol:
            out.append("</section>")
            in_ol = False
            in_ol_item = False
        ol_num = 0

    def close_table():
        nonlocal in_table
        if in_table:
            out.append("</tbody></table>")
            in_table = False

    def inline(text: str) -> str:
        text = html.escape(text, quote=False)
        # 微信编辑器标准图片格式：
        #   data-src = 真实地址（微信后台/客户端读取这个）
        #   src     = 占位（部分客户端只认 src，填 data-src 里的同值更稳）
        # 必须用 https://mmbiz.qpic.cn，http:// 会被草稿接口当外链剥掉。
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
                      r'<strong style="color:' + BRAND_DARK + ';background:' + BRAND_SOFT
                      + r';padding:1px 4px;border-radius:3px;font-weight:600;">\1</strong>', text)
        text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
        text = re.sub(r"`([^`]+)`",
                      r'<code style="background:' + BRAND_SOFT + ';padding:2px 6px;border-radius:3px;'
                      r'font-size:14px;color:' + BRAND_DARK + r';font-family:Menlo,Consolas,monospace;">\1</code>',
                      text)
        text = re.sub(r"~~([^~]+)~~", r"<s>\1</s>", text)
        return text

    def flush_code():
        nonlocal in_code, code_lang, code_buf
        if not in_code:
            return
        lang = code_lang or ""
        body = html.escape("\n".join(code_buf))
        label = ""
        if lang:
            label = (
                '<p style="margin:20px 0 0;font-size:12px;color:' + INK_SUB + ';'
                'letter-spacing:.5px;">' + html.escape(lang.upper()) + "</p>"
            )
        out.append(
            label
            + '<pre style="background:' + BRAND_SOFT + ';border-left:4px solid ' + BRAND + ';'
            'padding:14px 16px;border-radius:0 6px 6px 0;font-size:13px;line-height:1.7;'
            'font-family:Menlo,Consolas,monospace;white-space:pre-wrap;word-break:break-word;'
            'overflow-x:auto;color:' + INK + ';margin:0 0 4px;">'
            + body + "</pre>"
        )
        in_code = False
        code_lang = ""
        code_buf = []

    i = 0
    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()

        # 代码块
        m = re.match(r"^```\s*(\S+)?\s*$", line)
        if m:
            close_lists()
            close_table()
            if in_code:
                flush_code()
            else:
                in_code = True
                code_lang = (m.group(1) or "").strip()
                code_buf = []
            i += 1
            continue
        if in_code:
            code_buf.append(line)
            i += 1
            continue

        # 表格
        if line.strip().startswith("|") and line.strip().endswith("|"):
            close_lists()
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c or "-") for c in cells):
                i += 1
                continue
            if not in_table:
                ncol = len(cells)
                # 列数决定字号和内边距：手机上 375px 宽，列多必须降级，
                # 否则表格横向溢出，读者要左右拖（体验很差）。
                if ncol >= 5:
                    tbl_size, cell_pad = "12px", "5px 4px"
                elif ncol == 4:
                    tbl_size, cell_pad = "12px", "6px 5px"
                elif ncol == 3:
                    tbl_size, cell_pad = "13px", "8px 7px"
                else:
                    tbl_size, cell_pad = TBL_SIZE, "10px 12px"
                out.append(
                    f'<table style="width:100%;max-width:100%;border-collapse:collapse;'
                    f'font-size:{tbl_size};margin:18px 0;border:1px solid {RULE};'
                    f'table-layout:fixed;word-break:break-word;overflow-wrap:anywhere;">'
                    "<thead><tr>"
                )
                for c in cells:
                    out.append(
                        f'<th style="border:1px solid {RULE};padding:{cell_pad};background:{BRAND_SOFT};'
                        f'text-align:left;font-weight:600;color:{BRAND_DARK};'
                        f'font-size:{tbl_size};word-break:break-word;">' + inline(c) + "</th>"
                    )
                out.append("</tr></thead><tbody>")
                in_table = True
            else:
                out.append("<tr>")
                for c in cells:
                    out.append(
                        f'<td style="border:1px solid {RULE};padding:{cell_pad};color:{INK};'
                        f'font-size:{tbl_size};line-height:1.6;word-break:break-word;">'
                        + inline(c) + "</td>"
                    )
                out.append("</tr>")
            i += 1
            continue
        close_table()

        # 标题
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            close_lists()
            lvl = len(m.group(1))
            sizes = {1: 22, 2: 18, 3: 16, 4: 15, 5: 15, 6: 15}
            weight = "700" if lvl <= 2 else "600"
            if lvl == 1:
                style = (f"font-size:{sizes[lvl]}px;color:{BRAND_DARK};font-weight:{weight};"
                         f"line-height:1.4;margin:0 0 20px;")
            elif lvl == 2:
                style = (f"font-size:{H2_SIZE};color:{BRAND_DARK};font-weight:{weight};"
                         f"line-height:1.5;margin:34px 0 16px;padding:8px 0 8px 12px;"
                         f"border-left:4px solid {BRAND};background:{BRAND_SOFT};"
                         f"border-radius:0 4px 4px 0;")
            elif lvl == 3:
                style = (f"font-size:{H3_SIZE};color:{BRAND};font-weight:{weight};"
                         f"line-height:1.5;margin:26px 0 12px;padding-bottom:6px;"
                         f"border-bottom:1px solid {RULE};")
            else:
                style = (f"font-size:{sizes.get(lvl, 15)}px;color:{INK_SUB};"
                         f"font-weight:{weight};line-height:1.5;margin:20px 0 10px;")
            out.append(f'<h{lvl} style="{style}">' + inline(m.group(2)) + f"</h{lvl}>")
            i += 1
            continue

        # 列表续行（缩进且不以 - * + 或数字开头）
        if (in_ul_item or in_ol_item) \
                and re.match(r"^\s{2,}\S", line) \
                and not re.match(r"^\s*[-*+]\s+", line) \
                and not re.match(r"^\s*\d+\.\s+", line) \
                and out and out[-1].endswith("</p>"):
            cont = inline(line.strip())
            out[-1] = out[-1][:-len("</p>")] + "<br>" + cont + "</p>"
            i += 1
            continue

        # 列表（支持续行：缩进的行属于上一项）
        #
        # 【为什么不用 <ol>/<ul>/<li>】
        # 微信编辑器在保存/渲染时会剥离 list-style 与 list 语义，
        # 结果 ol 的序号变成正文里的裸文本"1."，每一项独占一段，
        # 视觉上完全散架（微信后台预览实测）。
        # 所以这里改成：用 <p> + 绝对定位的自绘 marker（数字/圆点），
        # 不依赖任何 list 语义，微信保留度最高。
        if re.match(r"^\s*[-*+]\s+", line):
            if not in_ul:
                close_lists()
                out.append(f'<section style="margin:16px 0;">')
                in_ul = True
            item = inline(re.sub(r"^\s*[-*+]\s+", "", line))
            out.append(_li_block(item, marker="\u25cf", marker_color=BRAND))
            in_ul_item = True
            i += 1
            continue
        if re.match(r"^\s*\d+\.\s+", line):
            if not in_ol:
                close_lists()
                out.append(f'<section style="margin:16px 0;">')
                in_ol = True
            ol_num += 1
            item = inline(re.sub(r"^\s*\d+\.\s+", "", line))
            out.append(_li_block(item, marker=str(ol_num), marker_color=BRAND))
            in_ol_item = True
            i += 1
            continue

        # 引用（连续的 > 行合并成 1 个 blockquote）
        if re.match(r"^\s*>\s?", line):
            close_lists()
            quote_parts = []
            while i < len(lines):
                cur = lines[i].rstrip()
                if re.match(r"^\s*>\s?", cur):
                    q = re.sub(r"^\s*>\s?", "", cur)
                    if q.strip():
                        quote_parts.append(inline(q.strip()))
                    elif quote_parts and quote_parts[-1] != "<br>":
                        # 空 > 行 = 句段分隔（去重）
                        quote_parts.append("<br>")
                else:
                    break
                i += 1
            out.append(
                f'<blockquote style="border-left:4px solid {BRAND};background:{BRAND_SOFT};'
                f'padding:12px 14px;margin:16px 0;color:{INK};font-size:{BODY_SIZE};'
                f'line-height:{BODY_LH};border-radius:0 4px 4px 0;">'
                + "<br><br>".join(x for x in quote_parts if x != "<br>") + "</blockquote>"
            )
            continue

        # 分隔线
        if re.match(r"^\s*(---+|\*\*\*+)\s*$", line):
            close_lists()
            out.append(f'<hr style="border:none;border-top:1px solid {RULE};margin:30px 0;">')
            i += 1
            continue

        # 空行
        if not line.strip():
            close_lists()
            i += 1
            continue

        # 段落
        close_lists()
        out.append(f'<p style="font-size:{BODY_SIZE};line-height:{BODY_LH};'
                   f'margin:{PARA_GAP} 0;color:{INK};letter-spacing:.3px;">'
                   f"{inline(line)}</p>")
        i += 1

    close_lists()
    close_table()
    flush_code()

    body = "\n".join(out)
    body = _wrap_lead(body)
    body = _wrap_cta(body)
    # 注意：局部变量**不能叫 html** —— 会遮蔽模块顶部的 `import html`，
    # 导致 inline() 里的 html.escape 报 NameError。
    out_html = (f'<section style="font-size:{BODY_SIZE};line-height:{BODY_LH};color:{INK};'
                f'letter-spacing:.3px;word-break:break-word;">{body}</section>')
    # 加粗率降级保护（与 layout_render 同一标准：对齐量子位 0.4~1.0/百字）
    from wechat_mp.layout_render import limit_bold
    out_html, _info = limit_bold(out_html)
    return out_html


def extract_digest(content_html: str, limit: int = 120) -> str:
    """从正文中提取摘要。

    微信 digest 上限是 120 **字节**（UTF-8），中文每字 3 字节，
    所以约等于 40 个汉字。这里按字节截断并保证不切断多字节字符。
    """
    text = re.sub(r"<[^>]+>", "", content_html)
    text = html.unescape(text).strip().replace("\n", " ")
    text = re.sub(r"\s+", " ", text)
    raw = text.encode("utf-8")
    if len(raw) <= limit:
        return text

    cut = raw[:limit]
    while cut:
        try:
            s = cut.decode("utf-8")
            break
        except UnicodeDecodeError:
            cut = cut[:-1]
    else:
        return ""

    # 尽量断在句号/标点处
    for sep in ("。", "！", "？", "；", "，", " ", "、"):
        idx = s.rfind(sep)
        if idx >= len(s) // 2:
            return s[: idx + 1]
    return s


def build_article(
    client: WeChatMPClient,
    title: str,
    content_html: str,
    cover_path: str,
    author: str = "",
    digest: str = "",
    content_source_url: str = "",
    thumb_media_id: str = "",
) -> dict:
    """上传封面并构造 article 字典。"""
    cover = Path(cover_path)
    if not cover.exists():
        raise FileNotFoundError(f"封面图不存在: {cover_path}")

    if thumb_media_id:
        media_id = thumb_media_id
        print(f"  使用已有封面 media_id: {media_id}")
    else:
        print(f"  上传封面图: {cover.name}")
        res = client.upload_permanent_thumb(str(cover))
        media_id = res["media_id"]
        print(f"  封面 media_id: {media_id}")

    norm_title = normalize_title(title)
    if norm_title != title:
        print(f"  ⚠️ 标题超长（微信上限 64 字节），已截断为: {norm_title}")

    return {
        "title": norm_title,
        "author": normalize_author(author),
        "digest": digest or extract_digest(content_html),
        "content": content_html,
        "content_source_url": content_source_url,
        "thumb_media_id": media_id,
        "need_open_comment": 0,
        "only_fans_can_comment": 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="公众号发文助手")
    parser.add_argument("--title", required=True, help="文章标题")
    parser.add_argument("--content-file", required=True, help="正文文件 (.html 或 .md)")
    parser.add_argument("--cover", required=True, help="封面图路径 (jpg/png)")
    parser.add_argument("--author", default="炼金智术", help="作者名（限 8 字节，会自动截断）")
    parser.add_argument("--digest", default="")
    parser.add_argument("--source-url", default="", help="原文链接")
    parser.add_argument("--thumb-media-id", default="", help="已上传的封面 media_id（跳过上传）")
    parser.add_argument("--draft", action="store_true", help="存入草稿箱（默认）")
    parser.add_argument("--publish", action="store_true", help="立即发布")
    args = parser.parse_args()

    content_file = Path(args.content_file)
    if not content_file.exists():
        print(f"❌ 正文文件不存在: {content_file}")
        return 1

    raw = content_file.read_text(encoding="utf-8", errors="ignore")
    content_html = raw if content_file.suffix.lower() in (".html", ".htm") else md_to_html(raw)
    print(f"正文已加载 ({len(content_html)} 字符)")

    client = WeChatMPClient()
    try:
        article = build_article(
            client, args.title, content_html, args.cover,
            author=args.author, digest=args.digest,
            content_source_url=args.source_url, thumb_media_id=args.thumb_media_id,
        )
    except IPNotWhitelistedError as exc:
        print(f"❌ {exc.errmsg}\n⛔ {exc.hint}")
        return 40164
    except WeChatError as exc:
        print(f"❌ {exc}")
        return exc.errcode

    try:
        if args.publish:
            print("\n-> 新增图文素材...")
            res = client.add_news_article([article], title=args.title, author=args.author,
                                          digest=article["digest"], content=content_html,
                                          content_source_url=args.source_url)
            media_id = res["media_id"]
            print(f"   media_id: {media_id}")
            print("\n-> 立即发布...")
            pub = client.publish_now(media_id)
            print(f"   发布结果: {json.dumps(pub, ensure_ascii=False)}")
            print("\n✅ 已发布")
        else:
            print("\n-> 存入草稿箱...")
            res = client.draft_add([article], title=args.title, author=args.author,
                                    digest=article["digest"], content=content_html,
                                    content_source_url=args.source_url)
            print(f"   media_id: {res.get('media_id')}")
            print("\n✅ 已存入草稿箱，可在公众号后台预览后发布")
    except IPNotWhitelistedError as exc:
        print(f"❌ {exc.errmsg}\n⛔ {exc.hint}")
        return 40164
    except WeChatError as exc:
        print(f"❌ {exc}")
        return exc.errcode

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
