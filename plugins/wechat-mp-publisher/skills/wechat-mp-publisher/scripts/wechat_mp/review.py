# -*- coding: utf-8 -*-
"""
数据复盘：拉取公众号阅读/分享/粉丝数据，生成周报，并按选题 ID 归因。

用法:
    # 拉取最近 7 天数据（需 IP 白名单）
    python wechat_mp/review.py

    # 自定义日期区间
    python wechat_mp/review.py --begin 2026-11-19 --end 2026-11-25

    # 无 API 权限时，从手动记录 CSV 生成复盘
    python wechat_mp/review.py --csv data/manual_stats.csv

    # 只做归因分析，不拉数据
    python wechat_mp/review.py --analyze-only
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from wechat_mp.client import (
    ApiUnauthorizedError,
    IPNotWhitelistedError,
    WeChatError,
    WeChatMPClient,
)

ROOT = Path(__file__).resolve().parent.parent
STRATEGY = ROOT / "strategy"
DATA_DIR = ROOT / "data"
REPORT_DIR = DATA_DIR / "reports"


# ---------------------------------------------------------------- 工具
def load_topic_bank() -> dict:
    path = STRATEGY / "topic_bank.json"
    if not path.exists():
        print("❌ 找不到选题库: strategy/topic_bank.json，请先运行 strategy/build_bank.py")
        raise SystemExit(1)
    return json.loads(path.read_text(encoding="utf-8"))


def read_manual_csv(path: Path) -> list[dict]:
    """读取手动统计 CSV。列: date,topic_id,title,reads,shares,follows,source"""
    if not path.exists():
        print(f"❌ 找不到 CSV: {path}")
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def write_manual_csv_header(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["date", "topic_id", "title", "pillar", "reads", "shares", "follows", "source"])
        print(f"✅ 已创建手动统计表: {path}")


# ---------------------------------------------------------------- 拉取 API 数据
def fetch_api_data(begin: str, end: str) -> dict:
    """从微信 API 拉取统计区间数据。返回统一结构。"""
    client = WeChatMPClient()
    data: dict = {"begin": begin, "end": end, "source": "api"}

    data["article_total"] = client.get_article_total(begin, end)
    data["article_read_total"] = client.get_article_read_total(begin, end)
    data["share_timeline"] = client.get_share_timeline(begin, end)
    data["user_cumulate"] = client.get_user_cumulate(begin, end)
    return data


def summarize_api(data: dict) -> dict:
    """把 API 返回压成关键指标。"""
    def items(d: dict) -> list[dict]:
        return d.get("list", []) if isinstance(d, dict) else []

    at = items(data.get("article_total", {}))
    art = items(data.get("article_read_total", {}))
    st = items(data.get("share_timeline", {}))
    uc = items(data.get("user_cumulate", {}))

    summary = {
        "reads_total": sum(i.get("total_read", 0) for i in at),
        "shares_total": sum(i.get("share_count", 0) for i in st),
        "share_people_total": sum(i.get("share_user", 0) for i in st),
        "follows_total": sum(i.get("cumulate_user", 0) for i in uc),
        "read_source": {i.get("source"): i.get("total_read", 0) for i in art},
        "per_day": [],
    }
    by_day = {i.get("ref_date"): i for i in at}
    for d in sorted(by_day):
        summary["per_day"].append({"date": d, "reads": by_day[d].get("total_read", 0)})
    return summary


# ---------------------------------------------------------------- 归因分析
def analyze(bank: dict, rows: list[dict]) -> dict:
    """按选题 ID / 支柱 / 标题公式 做归因。"""
    topics = {t["id"]: t for t in bank["topics"]}
    pillar_name = {p["id"]: p["name"] for p in bank["pillars"]}

    per_topic: dict = {}
    for r in rows:
        tid = (r.get("topic_id") or "").strip()
        if not tid or tid not in topics:
            continue
        t = topics[tid]
        rec = per_topic.setdefault(tid, {
            "title": t["title"], "pillar": t["pillar"], "pillar_name": pillar_name.get(t["pillar"], ""),
            "type": t["type"], "reads": 0, "shares": 0, "follows": 0, "hits": 0,
        })
        rec["hits"] += 1
        for k in ("reads", "shares", "follows"):
            try:
                rec[k] += int(float(r.get(k) or 0))
            except (TypeError, ValueError):
                pass

    for rec in per_topic.values():
        rec["share_rate"] = round(rec["shares"] / rec["reads"] * 100, 1) if rec["reads"] else 0.0
        rec["follow_rate"] = round(rec["follows"] / rec["reads"] * 100, 2) if rec["reads"] else 0.0

    by_pillar: dict = {}
    for rec in per_topic.values():
        b = by_pillar.setdefault(rec["pillar"], {"name": rec["pillar_name"], "articles": 0,
                                                "reads": 0, "shares": 0, "follows": 0})
        b["articles"] += 1
        b["reads"] += rec["reads"]
        b["shares"] += rec["shares"]
        b["follows"] += rec["follows"]
    for b in by_pillar.values():
        b["avg_reads"] = round(b["reads"] / b["articles"]) if b["articles"] else 0
        b["share_rate"] = round(b["shares"] / b["reads"] * 100, 1) if b["reads"] else 0.0

    ranked = sorted(per_topic.values(), key=lambda x: x["reads"], reverse=True)
    return {"per_topic": per_topic, "by_pillar": by_pillar, "ranked": ranked}


def build_suggestions(result: dict) -> list[str]:
    """按 §5.3 迭代规则生成可执行建议。"""
    tips: list[str] = []
    by_pillar = result["by_pillar"]
    ranked = result["ranked"]
    if not ranked:
        return ["暂无足够数据（需至少 1 篇带 topic_id 的记录）"]

    if len(by_pillar) >= 2:
        worst = min(by_pillar.values(), key=lambda x: x["avg_reads"])
        best = max(by_pillar.values(), key=lambda x: x["avg_reads"])
        tips.append(f"✅ 表现最好：{best['name']}（均读 {best['avg_reads']}）→ 下周可加到 2-3 篇")
        tips.append(f"⚠️ 表现最弱：{worst['name']}（均读 {worst['avg_reads']}）→ 若连续 2 周垫底则减半")

    for rec in ranked:
        if rec["reads"] and rec["share_rate"] < 5:
            tips.append(f"🔧 {rec['title'][:28]}… 分享率仅 {rec['share_rate']}% → 检查「转发钩子」与「可复制成品」")
        if rec["reads"] >= 500 and rec["follow_rate"] < 0.5:
            tips.append(f"🔧 {rec['title'][:28]}… 阅读高但关注低 → 检查文末钩子与关注引导")

    top = ranked[0]
    tips.append(f"🏆 本期最佳：{top['title'][:40]}（读 {top['reads']} / 分享 {top['shares']}）→ 下周写「兄弟篇」")
    return tips


# ---------------------------------------------------------------- 报告
def render_report(bank: dict, summary: dict, result: dict, suggestions: list[str],
                  period: str, source: str) -> str:
    L: list[str] = []
    L.append("=" * 66)
    L.append(f"  AlchemyIQ 炼金智术 · 数据复盘  ({period})")
    L.append("=" * 66)
    L.append(f"数据来源: {source}")
    L.append("")

    L.append("【核心指标】")
    L.append(f"  总阅读      : {summary.get('reads_total', 0):,}")
    L.append(f"  总分享次数  : {summary.get('shares_total', 0):,}")
    L.append(f"  总分享人数  : {summary.get('share_people_total', 0):,}")
    L.append(f"  净增关注    : {summary.get('follows_total', 0):,}")
    rs = summary.get("read_source") or {}
    if rs:
        L.append("  阅读来源分布:")
        total = sum(rs.values()) or 1
        for k, v in sorted(rs.items(), key=lambda x: -x[1]):
            L.append(f"     - {k:<14} {v:>8,}  ({v/total*100:.1f}%)")
    L.append("")

    L.append("【按支柱归因】")
    L.append(f"  {'支柱':<12}{'篇数':>5}{'总阅读':>10}{'均读':>8}{'分享率':>9}{'涨粉':>7}")
    for pid, b in sorted(result["by_pillar"].items()):
        L.append(f"  {b['name']:<12}{b['articles']:>5}{b['reads']:>10,}{b['avg_reads']:>8,}"
                 f"{b['share_rate']:>8.1f}%{b['follows']:>7,}")
    L.append("")

    L.append("【单篇排行 Top 10】")
    L.append(f"  {'ID':<7}{'阅读':>8}{'分享':>7}{'涨粉':>7}{'分享率':>9}  标题")
    for rec in result["ranked"][:10]:
        L.append(f"  {next((k for k, v in result['per_topic'].items() if v is rec), ''):<7}"
                 f"{rec['reads']:>8,}{rec['shares']:>7,}{rec['follows']:>7,}"
                 f"{rec['share_rate']:>8.1f}%  {rec['title'][:34]}")
    L.append("")

    L.append("【下周动作】")
    for t in suggestions:
        L.append(f"  {t}")
    L.append("")
    L.append("=" * 66)
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description="公众号数据复盘与选题归因")
    ap.add_argument("--begin", default="", help="开始日期 YYYY-MM-DD")
    ap.add_argument("--end", default="", help="结束日期 YYYY-MM-DD")
    ap.add_argument("--csv", default="", help="从手动统计 CSV 读取（API 不可用时）")
    ap.add_argument("--analyze-only", action="store_true", help="不拉数据，仅用已有 CSV 归因")
    ap.add_argument("--out", default="", help="报告输出路径")
    args = ap.parse_args()

    end = args.end or date.today().isoformat()
    begin = args.begin or (date.fromisoformat(end) - timedelta(days=7)).isoformat()
    period = f"{begin} ~ {end}"

    bank = load_topic_bank()
    write_manual_csv_header(DATA_DIR / "manual_stats.csv")

    rows: list[dict] = []
    summary: dict = {}
    source = "手动 CSV"

    csv_path = Path(args.csv) if args.csv else (DATA_DIR / "manual_stats.csv")
    if args.csv or args.analyze_only:
        rows = read_manual_csv(csv_path)
        summary = {
            "reads_total": sum(int(float(r.get("reads") or 0)) for r in rows),
            "shares_total": sum(int(float(r.get("shares") or 0)) for r in rows),
            "share_people_total": 0,
            "follows_total": sum(int(float(r.get("follows") or 0)) for r in rows),
            "read_source": {},
        }
    else:
        try:
            print(f"-> 拉取 {period} 数据 ...")
            data = fetch_api_data(begin, end)
            summary = summarize_api(data)
            # API 按天聚合，需按文章粒度归因 → 有 CSV 时合并
            rows = read_manual_csv(csv_path)
            if rows:
                summary["reads_total"] = max(summary["reads_total"], sum(
                    int(float(r.get("reads") or 0)) for r in rows))
            source = "微信 API"
        except IPNotWhitelistedError as exc:
            print(f"❌ {exc.errmsg}")
            print(f"⛔ {exc.hint}")
            print("\n💡 降级方案：后台手动记录数据到 data/manual_stats.csv，"
                  "然后运行: python wechat_mp/review.py --csv data/manual_stats.csv")
            return 40164
        except ApiUnauthorizedError as exc:
            # 当前账号（订阅号）无 datacube 统计接口权限，属预期情况，自动降级到 CSV
            print(f"⚠️  {exc.errmsg}")
            print(f"⛔ {exc.hint}")
            print("\n💡 自动降级到手动统计模式（data/manual_stats.csv）。")
            rows = read_manual_csv(csv_path)
            summary = {
                "reads_total": sum(int(float(r.get("reads") or 0)) for r in rows),
                "shares_total": sum(int(float(r.get("shares") or 0)) for r in rows),
                "share_people_total": 0,
                "follows_total": sum(int(float(r.get("follows") or 0)) for r in rows),
                "read_source": {},
            }
            source = "手动 CSV（API 无权限）"
        except WeChatError as exc:
            print(f"❌ {exc}")
            return exc.errcode

    result = analyze(bank, rows)
    suggestions = build_suggestions(result)

    report = render_report(bank, summary, result, suggestions, period, source)
    print()
    print(report)

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    out = Path(args.out) if args.out else REPORT_DIR / f"review_{begin}_{end}.txt"
    out.write_text(report, encoding="utf-8")
    print(f"✅ 报告已保存: {out}")

    # 同时保存机器可读结果，便于选题库回写
    (REPORT_DIR / f"review_{begin}_{end}.json").write_text(
        json.dumps({"period": period, "source": source, "summary": summary,
                    "analysis": result, "suggestions": suggestions},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
