# -*- coding: utf-8 -*-
"""
内容流水线：选题库 -> 文章草稿 -> 封面 -> 草稿箱/发布。

用法:
    # 列出某阶段的选题
    python wechat_mp/pipeline.py list --stage S1

    # 按选题 ID 建一篇草稿（生成正文骨架 + 封面占位）
    python wechat_mp/pipeline.py new --topic T001

    # 从选题库生成排期表
    python wechat_mp/pipeline.py calendar --stage S1 --weeks 4

    # 发布：正文+封面齐全后推送
    python wechat_mp/pipeline.py publish --topic T001 --draft
    python wechat_mp/pipeline.py publish --topic T001 --publish

    # 批量：把某阶段所有已就绪文章送进草稿箱
    python wechat_mp/pipeline.py batch --stage S1 --draft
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
from wechat_mp.config import get_account_settings
from wechat_mp.publish import build_article, extract_digest, md_to_html
from wechat_mp.layout_pipeline import build_content_html

ROOT = Path(__file__).resolve().parent.parent
STRATEGY = ROOT / "strategy"
ARTICLES = STRATEGY / "articles"
COVERS = STRATEGY / "covers"
BANK_PATH = STRATEGY / "topic_bank.json"


def load_bank() -> dict:
    if not BANK_PATH.exists():
        print("❌ 找不到选题库，请先运行: python strategy/build_bank.py")
        raise SystemExit(1)
    return json.loads(BANK_PATH.read_text(encoding="utf-8"))


def find_topic(bank: dict, tid: str) -> dict:
    for t in bank["topics"]:
        if t["id"].lower() == tid.lower():
            return t
    print(f"❌ 选题不存在: {tid}")
    raise SystemExit(1)


# ------------------------------------------------------------------
# 文末「加微信」承接句（按支柱定制）
# ------------------------------------------------------------------
# 2026-11-27 定。
#
# 为什么要定制、而不是统一一句「加我微信」：
#   - 统一话术会让读者觉得是营销号，转化率最低。
#   - 微信好友申请里带「从哪篇来」的备注词，我一进来就知道对方诉求，
#     不用再问一遍「你想了解啥」。
#   - 承接句必须说明「加我能得到什么」，不能只是亮个二维码。
#
# 备注词 = 支柱 + 钩子关键词，控制在 6-10 字，微信好友申请框里不刺眼。
WX_CTA = {
    "P1": ("办公提效", "我朋友圈会同步发新的办公流程拆解"),
    "P2": ("编程实战", "我朋友圈会同步发新的提示词和避坑点"),
    "P3": ("商业化", "我朋友圈会同步发报价和接单的实际案例"),
    "P4": ("认知拆解", "我朋友圈会同步发新的模型判断标准"),
    "P5": ("案例复盘", "我朋友圈会同步发完整的复盘过程"),
}
WX_DEFAULT = ("落地实操", "我朋友圈会同步发新的 AI 落地案例")


def wx_cta_for(topic: dict) -> tuple[str, str]:
    """返回 (好友申请备注词, 加微信后能得到什么)。"""
    tag, promise = WX_CTA.get(topic.get("pillar", ""), WX_DEFAULT)
    # 备注词带上钩子里的关键词，读者一看就知道从哪篇来的
    kw = (topic.get("keywords") or [""])
    extra = kw[0] if kw else ""
    note = f"{tag}·{extra}" if extra else tag
    return note, promise

# ---------------------------------------------------------------- 正文骨架
def article_skeleton(topic: dict, bank: dict) -> str:
    """按《风格指南》的标准结构生成正文骨架（供人工填充）。"""
    pillar = next((p for p in bank["pillars"] if p["id"] == topic["pillar"]), {})
    pname = pillar.get("name", "")
    wx_note, wx_promise = wx_cta_for(topic)

    md = f"""<!--
选题 ID : {topic['id']}
支柱    : {pillar.get('id','')} {pname}
类型    : {topic['type']}
关键词  : {', '.join(topic.get('keywords', []))}
钩子    : {topic['hook']}
阶段    : {topic['stage']}

【动笔前对照《strategy/风格指南.md》】
□ 标题含数字/场景/结果 三者之一
□ 开头 3 行给出结论
□ 有可复制的东西（提示词/模板/清单/公式）
□ 有「踩坑/边界」段落
□ 数字真实，未编造
□ 段落 <= 4 行
□ 结尾有明确行动号召 + 钩子
-->

## 结论先行

<!-- 用 3 行内说清结果：{topic['hook']}。例：把周报从 3 小时压到 10 分钟。 -->

（写结论）

## 场景

<!-- 什么场景？原来怎么做？痛在哪？ -->


## 怎么做

<!-- 主体，占全文 50%+。带序号、给步骤、贴提示词。 -->

1. 

2. 

3. 

## 效果验证

<!-- 数据、准确率、哪里翻车。没有数据就写「我没量」。 -->


## 边界与踩坑

<!-- 必写。哪些情况这招不管用、哪里必须人工复核。 -->


## 动手试试

<!-- 一步到位的动作 + 转发理由 -->

回复「模板」，拿走《27 个办公提示词 + 8 个流程图》。

觉得有用，转给那个天天被追周报的朋友。

---

🧪 **炼金工具箱**

本文提到的提示词和模板，我整理成了一份可以直接复制的合集。

**回复「模板」**，拿走《27 个办公提示词 + 8 个流程图》。

---

![微信二维码](figmap:global/wechat_qrcode.png)

*扫码加我微信，备注「{wx_note}」。加的时候说一句你现在最想被 AI 接管的那件重复活，{wx_promise}。*

*AI 辅助起草，已人工核对 · 每周 3-4 篇，只发真正用过的东西*
"""
    return md


def cover_placeholder(topic: dict) -> str:
    """生成封面图占位说明（无文字版：内容驱动图形）。

    2026-11-27 起封面 **不放任何文字** —— 微信信息流里标题已经压在封面上方，
    封面再写一遍标题是「二次废话」，还会挤掉主视觉。
    封面只负责一件事：让人在缩略图尺寸下认出「这是哪类内容」。
    """
    pillar = topic["pillar"]
    return f"""封面规格（无文字版）:
  比例: 2.35:1 (900x383)
  文字: **不放任何文字**（含品牌角标）
  品牌识别: 左上角无字「炼金」几何标记（三角+内圆）
  图形: 必须从文章内容推导（一个强主剪影 + 少量辅助元素）
  配色: 2-3 色相渐变 + 1 点缀色（封面 ≠ 正文单一强调色）

生成命令:
  python strategy/make_cover2.py --topic {topic['id']}

关联内容: {topic['title']}
钩子: {topic.get('hook', '')}

文件名: {topic['id']}.jpg
"""


# ---------------------------------------------------------------- 命令
def cmd_list(bank: dict, stage: str, pillar: str) -> None:
    topics = bank["topics"]
    if stage:
        topics = [t for t in topics if t["stage"] == stage]
    if pillar:
        topics = [t for t in topics if t["pillar"] == pillar]
    pmap = {p["id"]: p["name"] for p in bank["pillars"]}
    print(f"\n选题 {len(topics)} 条\n" + "=" * 76)
    for t in topics:
        print(f"{t['id']}  [{t['pillar']} {pmap.get(t['pillar'],'')}]  {t['stage']}")
        print(f"      {t['title']}")
        print(f"      钩子: {t['hook']}  |  类型: {t['type']}")
    print("=" * 76 + "\n")


def cmd_new(bank: dict, topic: dict) -> None:
    ARTICLES.mkdir(parents=True, exist_ok=True)
    COVERS.mkdir(parents=True, exist_ok=True)
    md_path = ARTICLES / f"{topic['id']}.md"
    md_path.write_text(article_skeleton(topic, bank), encoding="utf-8")
    cover_path = COVERS / f"{topic['id']}.txt"
    cover_path.write_text(cover_placeholder(topic), encoding="utf-8")
    print(f"✅ 正文骨架: {md_path}")
    print(f"✅ 封面说明: {cover_path}")
    print(f"\n标题: {topic['title']}")
    print("下一步: 填写正文 -> 生成封面图 (900x383) -> python wechat_mp/pipeline.py publish "
          f"--topic {topic['id']} --draft")


def cmd_calendar(bank: dict, stage: str, weeks: int) -> None:
    topics = [t for t in bank["topics"] if t["stage"] == stage]
    if not topics:
        print(f"❌ 阶段 {stage} 没有选题")
        return
    per_week = 5
    days = ["一", "二", "三", "四", "五"]
    pmap = {p["id"]: p["name"] for p in bank["pillars"]}
    print(f"\n排期表 · {stage} · {weeks} 周（每周 {per_week} 篇）\n" + "=" * 76)
    for w in range(weeks):
        chunk = topics[w * per_week:(w + 1) * per_week]
        if not chunk:
            break
        print(f"\n--- 第 {w + 1} 周 ---")
        for i, t in enumerate(chunk):
            day = days[i % len(days)]
            print(f"  周{day}  {t['id']}  [{t['pillar']}]  {t['title']}")
    print("\n" + "=" * 76)
    print(f"合计 {min(weeks * per_week, len(topics))} 篇 / 共 {len(topics)} 条可选\n")


def cmd_publish(topic: dict, draft: bool, publish: bool, cover: str, thumb: str) -> int:
    md_path = ARTICLES / f"{topic['id']}.md"
    html_path = ARTICLES / f"{topic['id']}.html"
    src = html_path if html_path.exists() else md_path
    if not src.exists():
        print(f"❌ 正文不存在: {src}\n   先运行: python wechat_mp/pipeline.py new --topic {topic['id']}")
        return 1

    raw = src.read_text(encoding="utf-8", errors="ignore")
    content_html = raw if src.suffix.lower() in (".html", ".htm") else md_to_html(raw)

    cover_path = Path(cover) if cover else (COVERS / f"{topic['id']}.jpg")
    if not cover_path.exists():
        print(f"❌ 封面不存在: {cover_path}")
        print(f"   需要一张 2.35:1 (900x383) 的 JPG，按 strategy/covers/{topic['id']}.txt 的说明制作")
        return 1

    settings = get_account_settings()
    client = WeChatMPClient()
    try:
        article = build_article(
            client, topic["title"], content_html, str(cover_path),
            author=settings.get("author", "炼金"),
            digest=extract_digest(content_html),
            content_source_url=settings.get("content_source_url", ""),
            thumb_media_id=thumb or settings.get("thumb_media_id", ""),
        )
        if publish:
            res = client.add_news_article(
                [article], title=topic["title"], author=article["author"],
                digest=article["digest"], content=content_html)
            pub = client.publish_now(res["media_id"])
            print(f"✅ 已发布: {json.dumps(pub, ensure_ascii=False)}")
        else:
            res = client.draft_add(
                [article], title=topic["title"], author=article["author"],
                digest=article["digest"], content=content_html)
            print(f"✅ 已存入草稿箱, media_id: {res.get('media_id')}")
        return 0
    except IPNotWhitelistedError as exc:
        print(f"❌ {exc.errmsg}\n⛔ {exc.hint}")
        print("\n💡 降级方案：后台「草稿箱」→ 新建图文，手动粘贴 strategy/articles/"
              f"{topic['id']}.md 的内容。")
        return 40164
    except ApiUnauthorizedError as exc:
        print(f"⚠️  {exc.errmsg}\n⛔ {exc.hint}")
        if publish:
            print(f"\n💡 该订阅号无「群发发布」权限。已改为存入草稿箱，"
                  f"请到 mp.weixin.qq.com 后台点「群发」。")
            res = client.draft_add(
                [article], title=topic["title"], author=article["author"],
                digest=article["digest"], content=content_html)
            print(f"✅ 已存入草稿箱, media_id: {res.get('media_id')}")
            return 0
        return exc.errcode
    except WeChatError as exc:
        print(f"❌ {exc}")
        return exc.errcode


def existing_draft_titles(client: WeChatMPClient) -> set:
    """获取草稿箱里已有的标题集合（用于跳过，避免重复入库）。"""
    try:
        data = client.draft_batchget(no_content=1, count=20)
    except WeChatError:
        return set()
    titles = set()
    for item in data.get("item", []):
        for ni in item.get("content", {}).get("news_item", []):
            raw = ni.get("title", "")
            try:
                raw = json.loads(f'"{raw}"')
            except Exception:
                pass
            titles.add(raw)
    return titles


def draft_media_map(client: WeChatMPClient) -> dict:
    """返回 {标题: media_id}，用于定位已存在的草稿。"""
    mapping = {}
    try:
        data = client.draft_batchget(no_content=1, count=20)
    except WeChatError:
        return mapping
    for item in data.get("item", []):
        mid = item.get("media_id", "")
        for ni in item.get("content", {}).get("news_item", []):
            raw = ni.get("title", "")
            try:
                raw = json.loads(f'"{raw}"')
            except Exception:
                pass
            mapping[raw] = mid
    return mapping


PUBLISHED_PATH = ROOT / "data" / "published.json"


def load_published() -> set[str]:
    """已发布文章的选题 ID 集合。

    为什么需要：已发布的文章如果还留在本地 md 里，
    下次 sync 会把它们**重新建成草稿**（草稿箱清空后必然发生），
    导致后台出现一堆已发过的文章的草稿，容易被误发。
    """
    if not PUBLISHED_PATH.exists():
        return set()
    try:
        return set(json.loads(PUBLISHED_PATH.read_text(encoding="utf-8")).keys())
    except Exception:
        return set()


def cmd_mark_published(bank: dict, topic_ids: list[str], date_str: str = "") -> int:
    """把文章标记为「已发布」。

    背景：草稿箱清空后，已发布的文章如果还在本地 md 里，
    下次 sync 会重新建草稿。本命令把它们登记进 data/published.json，
    sync 就会跳过。

    用法：
        python wechat_mp/pipeline.py mark-published --topic T002 T012
    """
    pub_path = ROOT / "data" / "published.json"
    try:
        pub = json.loads(pub_path.read_text(encoding="utf-8")) if pub_path.exists() else {}
    except Exception:
        pub = {}

    today = date_str or __import__("datetime").date.today().isoformat()
    for tid in topic_ids:
        t = next((x for x in bank["topics"] if x["id"] == tid), None)
        if not t:
            print(f"-> {tid}  ❌ 选题库里没有这个 ID")
            continue
        pub[tid] = {"title": t["title"], "published_at": today}
        t["published"] = True
        t["published_at"] = today
        print(f"-> {tid}  ✅ 标记已发布  {t['title'][:30]}")

    pub_path.parent.mkdir(parents=True, exist_ok=True)
    pub_path.write_text(json.dumps(pub, ensure_ascii=False, indent=2), encoding="utf-8")
    # 同步回选题库
    bank_path = ROOT / "strategy" / "topic_bank.json"
    bank_path.write_text(json.dumps(bank, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n已发布清单 -> {pub_path.relative_to(ROOT)}  共 {len(pub)} 篇")
    return 0


def cmd_sync(bank: dict, stage: str, digest_map: dict) -> int:
    """把本地最新的 md + 封面原地同步到草稿箱（draft/update）。

    - 草稿已存在 -> draft_update（不产生重复草稿）
    - 草稿不存在 -> draft_add
    """
    topics = [t for t in bank["topics"] if t["stage"] == stage]
    client = WeChatMPClient()
    media_map = draft_media_map(client)
    settings = get_account_settings()

    updated = added = skipped = 0
    published = load_published()
    for t in topics:
        tid = topic_id(t)
        if tid in published or t.get("published"):
            print(f"-> {tid}  ⏭ 已发布，跳过")
            skipped += 1
            continue
        md_path = ARTICLES / f"{tid}.md"
        html_path = ARTICLES / f"{tid}.html"
        src_path = html_path if html_path.exists() else md_path
        cover_path = COVERS / f"{tid}.jpg"
        if not src_path.exists() or not cover_path.exists():
            print(f"-> {tid}  ⏭ 缺正文或封面，跳过")
            skipped += 1
            continue

        raw = src_path.read_text(encoding="utf-8", errors="ignore")
        is_html = src_path.suffix.lower() in (".html", ".htm")
        content_html, layout_digest, src_kind = build_content_html(tid, raw, is_html)

        digest = digest_map.get(tid) or layout_digest or extract_digest(content_html)
        try:
            article = build_article(
                client, t["title"], content_html, str(cover_path),
                author=settings.get("author", "炼金"),
                digest=digest,
                content_source_url=settings.get("content_source_url", ""),
            )
        except WeChatError as exc:
            print(f"-> {tid}  ❌ 构造失败: {exc}")
            continue

        mid = media_map.get(t["title"])
        try:
            if mid:
                client.draft_update(
                    mid, 0, article,
                    title=t["title"], author=article["author"],
                    digest=article["digest"], content=content_html,
                )
                print(f"-> {tid}  ✅ 已更新草稿 ({mid}) [{src_kind}] {t['title'][:26]}")
                updated += 1
            else:
                res = client.draft_add(
                    [article], title=t["title"], author=article["author"],
                    digest=article["digest"], content=content_html)
                print(f"-> {tid}  ✅ 新建草稿 ({res.get('media_id')}) [{src_kind}] {t['title'][:26]}")
                added += 1
        except WeChatError as exc:
            print(f"-> {tid}  ❌ 同步失败: {exc}")

    print(f"\n更新 {updated} / 新建 {added} / 跳过 {skipped}")
    return 0


def cmd_batch(bank: dict, stage: str, draft: bool) -> int:
    topics = [t for t in bank["topics"] if t["stage"] == stage]
    ready, missing = [], []
    for t in topics:
        body = (ARTICLES / f"{topic_id(t)}.md").exists() or (ARTICLES / f"{topic_id(t)}.html").exists()
        cover = (COVERS / f"{topic_id(t)}.jpg").exists()
        (ready if (body and cover) else missing).append(t)

    print(f"\n就绪 {len(ready)} 篇 / 缺件 {len(missing)} 篇\n")
    for t in missing:
        body = (ARTICLES / f"{t['id']}.md").exists() or (ARTICLES / f"{t['id']}.html").exists()
        cover = (COVERS / f"{t['id']}.jpg").exists()
        lack = []
        if not body:
            lack.append("正文")
        if not cover:
            lack.append("封面")
        print(f"  ⬜ {t['id']}  缺 {'+'.join(lack)}  {t['title'][:32]}")
    print()

    if not ready:
        print("没有可发布的文章。先运行 new 生成骨架并补齐正文与封面。")
        return 1

    ok = 0
    skipped = 0
    client = WeChatMPClient()
    existing = existing_draft_titles(client) if draft else set()

    for t in ready:
        if draft and t["title"] in existing:
            print(f"-> {t['id']} {t['title'][:30]}  ⏭ 草稿已存在，跳过")
            skipped += 1
            continue
        print(f"-> {t['id']} {t['title'][:30]}")
        rc = cmd_publish(t, draft=draft, publish=False, cover="", thumb="")
        if rc == 0:
            ok += 1
            existing.add(t["title"])
        else:
            print(f"   跳过（错误码 {rc}）")
            break
    print(f"\n完成 {ok}/{len(ready)} 篇" + (f"，跳过已存在 {skipped} 篇" if skipped else ""))
    return 0


def topic_id(t: dict) -> str:
    return t["id"]


def main() -> int:
    ap = argparse.ArgumentParser(description="AlchemyIQ 内容流水线")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="列出选题")
    p_list.add_argument("--stage", default="", help="S1/S2/S3")
    p_list.add_argument("--pillar", default="", help="P1-P5")

    p_new = sub.add_parser("new", help="生成文章骨架")
    p_new.add_argument("--topic", required=True)

    p_cal = sub.add_parser("calendar", help="生成排期表")
    p_cal.add_argument("--stage", default="S1")
    p_cal.add_argument("--weeks", type=int, default=4)

    p_pub = sub.add_parser("publish", help="发布/存草稿")
    p_pub.add_argument("--topic", required=True)
    p_pub.add_argument("--draft", action="store_true")
    p_pub.add_argument("--publish", action="store_true")
    p_pub.add_argument("--cover", default="")
    p_pub.add_argument("--thumb-media-id", default="")

    p_bat = sub.add_parser("batch", help="批量发送草稿")
    p_bat.add_argument("--stage", default="S1")
    p_bat.add_argument("--draft", action="store_true")

    p_mp = sub.add_parser("mark-published", help="把已发布的文章登记进已发布清单（sync 会跳过）")
    p_mp.add_argument("--topic", nargs="+", required=True, help="选题 ID，可多个")
    p_mp.add_argument("--date", default="", help="发布日期 YYYY-MM-DD，默认今天")

    p_sync = sub.add_parser("sync", help="把本地最新正文/封面/摘要同步到草稿箱（draft/update）")
    p_sync.add_argument("--stage", default="S1")
    p_sync.add_argument("--digest-file", default=str(STRATEGY / "digests.json"))

    args = ap.parse_args()
    bank = load_bank()

    if args.cmd == "list":
        cmd_list(bank, args.stage, args.pillar)
        return 0
    if args.cmd == "new":
        cmd_new(bank, find_topic(bank, args.topic))
        return 0
    if args.cmd == "calendar":
        cmd_calendar(bank, args.stage, args.weeks)
        return 0
    if args.cmd == "publish":
        t = find_topic(bank, args.topic)
        if not args.draft and not args.publish:
            args.draft = True
        return cmd_publish(t, args.draft, args.publish, args.cover, args.thumb_media_id)
    if args.cmd == "batch":
        return cmd_batch(bank, args.stage, args.draft)
    if args.cmd == "mark-published":
        return cmd_mark_published(bank, args.topic, args.date)
    if args.cmd == "sync":
        digests = {}
        try:
            digests = json.loads(Path(args.digest_file).read_text(encoding="utf-8"))
        except Exception:
            print(f"(未找到摘要配置 {args.digest_file}，将自动从正文提取)")
        return cmd_sync(bank, args.stage, digests)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
