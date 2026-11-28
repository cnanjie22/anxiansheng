#!/usr/bin/env python3
"""
live_replay_analysis.py — 直播复盘分析脚本
输入: 直播在线人数曲线 (JSON) + GMV数据 (JSON)
输出: 改进建议报告 (Markdown)

用法:
  python3 live_replay_analysis.py \
    --viewers '{"timestamps":["09:00","09:05","09:10"...], "counts":[100,150,200...]}' \
    --gmv '{"total":50000, "conversion_rate":2.5, "avg_order_value":299, "refund_rate":1.2}' \
    --product "产品/主题名称" \
    -o replay_report.md
"""

import sys
import json
import argparse
from datetime import datetime


def parse_viewers(viewers_str):
    """解析在线人数数据"""
    try:
        data = json.loads(viewers_str)
        timestamps = data.get("timestamps", [])
        counts = data.get("counts", [])
        return list(zip(timestamps, counts))
    except (json.JSONDecodeError, TypeError):
        # 支持简化格式: "100,150,200" (每5分钟一个数据点)
        counts = [int(x.strip()) for x in viewers_str.split(",")]
        return [(f"{i*5:02d}:00", c) for i, c in enumerate(counts)]


def parse_gmv(gmv_str):
    """解析GMV数据"""
    try:
        return json.loads(gmv_str)
    except json.JSONDecodeError:
        # 支持简化格式: total,conversion_rate,avg_order_value,refund_rate
        parts = [float(x.strip()) for x in gmv_str.split(",")]
        keys = ["total", "conversion_rate", "avg_order_value", "refund_rate"]
        return dict(zip(keys, parts))


def analyze_retention(viewers_data):
    """分析观众留存"""
    if not viewers_data:
        return {"peak": 0, "avg": 0, "retention_rate": 0}

    counts = [c for _, c in viewers_data]
    peak = max(counts) if counts else 0
    avg = sum(counts) / len(counts) if counts else 0
    start = counts[0] if counts else 0
    end = counts[-1] if counts else 0
    retention_rate = (end / start * 100) if start > 0 else 0

    return {
        "peak": peak,
        "avg": round(avg, 1),
        "start": start,
        "end": end,
        "retention_rate": round(retention_rate, 1)
    }


def detect_drops(viewers_data):
    """检测观众掉线点"""
    drops = []
    for i in range(1, len(viewers_data)):
        prev_ts, prev_count = viewers_data[i-1]
        curr_ts, curr_count = viewers_data[i]
        if prev_count > 0:
            drop_rate = (prev_count - curr_count) / prev_count * 100
            if drop_rate > 15:  # 超过15%的掉线
                drops.append({
                    "timestamp": curr_ts,
                    "from": prev_count,
                    "to": curr_count,
                    "drop_rate": round(drop_rate, 1)
                })
    return drops


def analyze_gmv(gmv_data):
    """分析GMV数据"""
    total = gmv_data.get("total", 0)
    cvr = gmv_data.get("conversion_rate", 0)
    aov = gmv_data.get("avg_order_value", 0)
    refund = gmv_data.get("refund_rate", 0)

    analysis = {}

    # 转化率评估
    if cvr < 1:
        analysis["cvr_score"] = "❌ 偏低"
        analysis["cvr_advice"] = "转化率低于1%，建议优化话术、增加信任背书、强化逼单环节"
    elif cvr < 2:
        analysis["cvr_score"] = "⚠️ 一般"
        analysis["cvr_advice"] = "转化率2-3%，有提升空间，注意引流精准度"
    elif cvr < 5:
        analysis["cvr_score"] = "✅ 良好"
        analysis["cvr_advice"] = "转化率处于健康区间，持续优化话术"
    else:
        analysis["cvr_score"] = "🌟 优秀"
        analysis["cvr_advice"] = "转化率5%以上，表现优秀，注意维护产品口碑"

    # 客单价评估
    if aov > 0:
        analysis["aov"] = aov

    # 退款率评估
    if refund > 3:
        analysis["refund_score"] = "❌ 偏高"
        analysis["refund_advice"] = "退款率超过3%，需关注产品质量和话术准确性"
    else:
        analysis["refund_score"] = "✅ 正常"
        analysis["refund_advice"] = "退款率在合理范围内"

    return {
        "total": total,
        "conversion_rate": cvr,
        "avg_order_value": aov,
        "refund_rate": refund,
        **analysis
    }


def generate_report(product, viewers_data, gmv_data, output_file):
    """生成复盘报告"""
    retention = analyze_retention(viewers_data)
    drops = detect_drops(viewers_data)
    gmv = analyze_gmv(gmv_data)

    report = f"""# 📊 直播复盘分析报告

**产品/主题**: {product}
**复盘时间**: {datetime.now().strftime('%Y-%m-%d %H:%M')}
**数据类型**: 在线人数曲线 + GMV数据

---

## 一、核心数据概览

### 在线人数
| 指标 | 数值 |
|------|------|
| 起始在线 | {retention.get('start', 'N/A')} 人 |
| 峰值在线 | {retention.get('peak', 'N/A')} 人 |
| 平均在线 | {retention.get('avg', 'N/A')} 人 |
| 结束时在线 | {retention.get('end', 'N/A')} 人 |
| 留存率 | {retention.get('retention_rate', 'N/A')}% |

### GMV数据
| 指标 | 数值 |
|------|------|
| 总GMV | ¥{gmv.get('total', 0):,.0f} |
| 转化率 | {gmv.get('conversion_rate', 0):.2f}% ({gmv.get('cvr_score', '')}) |
| 平均客单价 | ¥{gmv.get('avg_order_value', 0):,.0f} |
| 退款率 | {gmv.get('refund_rate', 0):.2f}% ({gmv.get('refund_score', '')}) |

---

## 二、在线人数分析

### 走势评估
"""

    # 分析人数走势
    if not viewers_data:
        report += "> 数据不足，无法分析走势。\n"
    elif retention['retention_rate'] > 80:
        report += "> ✅ **走势稳健**：结束在线人数占起始在线人数80%以上，观众粘性较强。\n"
    elif retention['retention_rate'] > 50:
        report += "> ⚠️ **走势一般**：有掉线情况，建议分析掉线节点优化话术。\n"
    else:
        report += "> ❌ **走势较差**：掉线严重，建议从引流精准度、话术吸引力方面复盘。\n"

    if drops:
        report += "\n### ⚠️ 掉线节点分析\n\n| 时间点 | 从(人) | 到(人) | 掉线率 |\n|--------|--------|--------|--------|\n"
        for d in drops[:5]:  # 最多列5个
            report += f"| {d['timestamp']} | {d['from']} | {d['to']} | {d['drop_rate']}% |\n"
        report += "\n**可能原因与改进建议：**\n"
        for d in drops[:3]:
            report += f"- {d['timestamp']} 掉线率{d['drop_rate']}%：建议检查此时段的话术/内容是否有变化，是否涉及过品或逼单\n"
    else:
        report += "\n> ✅ **无明显掉线节点**：人数下降较为平缓，无突降现象。\n"

    report += f"""

## 三、GMV分析 & 改进建议

### 转化率分析
{gmv.get('cvr_advice', '数据不足')}

### 客单价分析
"""
    if gmv.get('avg_order_value', 0) > 0:
        report += f"- 当前平均客单价 ¥{gmv['avg_order_value']:,.0f}\n"
        if gmv['avg_order_value'] < 200:
            report += "- 💡 建议通过组合套餐、满减等策略提升客单价\n"
        else:
            report += "- 💡 客单价表现良好，可维持当前策略\n"

    if gmv.get('refund_advice'):
        report += f"\n### 退款率分析\n{gmv['refund_advice']}\n"

    report += """

## 四、综合改进建议

### 🔴 紧急优化（本次直播立即改进）
"""
    priority_issues = []

    if retention['retention_rate'] < 50:
        priority_issues.append("**留存率过低**：优化开场话术，提升前5分钟留存")
    if gmv.get('conversion_rate', 0) < 1:
        priority_issues.append("**转化率过低**：重新审视话术结构，增加信任背书和限时优惠")
    if len(drops) > 3:
        priority_issues.append("**多次掉线**：逐一分析掉线节点，排查话术/节奏问题")

    if priority_issues:
        for issue in priority_issues:
            report += f"- {issue}\n"
    else:
        report += "- 数据整体健康，持续优化即可\n"

    report += """

### 🟡 中期优化（下次直播改进）
"""
    suggestions = []
    if retention['avg'] < 200:
        suggestions.append("**引流优化**：场观偏低，建议加强预热短视频和站外引流")
    if gmv.get('total', 0) < 10000:
        suggestions.append("**货盘优化**：GMV偏低，考虑调整产品组合，增加高转化引流款")
    if drops:
        suggestions.append("**节奏优化**：分析掉线节点对应的直播环节，调整内容节奏")

    if suggestions:
        for s in suggestions:
            report += f"- {s}\n"
    else:
        report += "- 各项指标正常，可关注细节优化\n"

    report += """

### 🟢 长期优化（账号层面）
- 优化直播封面和标题，提升自然流量的点击率
- 固定直播时间和频率，培养粉丝观看习惯
- 持续优化话术库，建立爆款话术模板

---

## 五、关键指标目标参考

| 指标 | C端引流直播目标 | B端招商直播目标 |
|------|---------------|----------------|
| 场观 | >500 | >200 |
| 平均停留 | >2min | >3min |
| 互动率 | >3% | >1% |
| 引流转化 | >1% | >2% |
| 退款率 | <3% | <1% |

*本报告仅供参考，实际改进需结合账号阶段和目标综合判断。*
"""

    if output_file:
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"Report written to: {output_file}")
    else:
        print(report)


def main():
    parser = argparse.ArgumentParser(description="直播复盘分析工具")
    parser.add_argument("--viewers", required=True, help="在线人数数据 JSON或CSV")
    parser.add_argument("--gmv", required=True, help="GMV数据 JSON或CSV")
    parser.add_argument("--product", default="通用直播", help="直播产品/主题")
    parser.add_argument("-o", "--output", help="输出文件路径")
    args = parser.parse_args()

    viewers_data = parse_viewers(args.viewers)
    gmv_data = parse_gmv(args.gmv)

    generate_report(args.product, viewers_data, gmv_data, args.output)


if __name__ == "__main__":
    main()
