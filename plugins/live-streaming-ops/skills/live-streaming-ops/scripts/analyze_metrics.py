#!/usr/bin/env python3
"""
直播数据复盘模板生成脚本
用法: python3 analyze_metrics.py --uv 1000 --peak 200 --avg 80 --gmv 5000 --duration 60
"""

import argparse

BENCHMARKS = {
    "b2b": {
        "uv": {"合格": 500, "优秀": 2000},
        "停留": {"合格": 120, "优秀": 240},  # 秒
        "互动率": {"合格": 0.03, "优秀": 0.08},
        "转化率": {"合格": 0.01, "优秀": 0.03},
    },
    "c2c": {
        "uv": {"合格": 500, "优秀": 3000},
        "停留": {"合格": 60, "优秀": 120},
        "互动率": {"合格": 0.05, "优秀": 0.10},
        "转化率": {"合格": 0.03, "优秀": 0.08},
    }
}

def get_rating(value, benchmark, higher_is_better=True):
    if higher_is_better:
        if value >= benchmark["优秀"]:
            return "✅ 优秀"
        elif value >= benchmark["合格"]:
            return "🟡 合格"
        else:
            return "❌ 需优化"
    else:
        if value <= benchmark["优秀"]:
            return "✅ 优秀"
        elif value <= benchmark["合格"]:
            return "🟡 合格"
        else:
            return "❌ 需优化"

def analyze_livestream(uv, peak, avg_online, gmV, duration, type_="b2b", comments=0, likes=0, new_follows=0, avg_stay=None):
    bench = BENCHMARKS.get(type_, BENCHMARKS["b2b"])
    
    # 计算指标
    # 平均停留时长(秒)：优先用平台实测值，否则用 平均在线/场观 估算，无实测时回落为整场时长
    if avg_stay is not None:
        stay_rate = avg_stay
    elif uv > 0:
        stay_rate = (avg_online / uv) * (duration * 60)
    else:
        stay_rate = duration * 60
    互动率 = (comments + likes) / uv if uv > 0 else 0
    转粉率 = new_follows / uv if uv > 0 else 0
    uv_value = gmV / uv if uv > 0 else 0
    
    report = f"""
╔══════════════════════════════════════════════════════╗
║              直播数据复盘报告                        ║
╠══════════════════════════════════════════════════════╣
║ 【基础数据】                                         ║
║   场观(UV): {uv}                                      ║
║   峰值在线: {peak}                                    ║
║   平均在线: {avg_online}                               ║
║   直播时长: {duration}分钟                             ║
║   GMV: {gmV}元                                        ║
╠══════════════════════════════════════════════════════╣
║ 【核心指标】           数值      评级                 ║
║   停留时长          {stay_rate:.0f}秒   {get_rating(stay_rate, bench["停留"])}    ║
║   互动率            {互动率:.1%}    {get_rating(互动率, bench["互动率"])}     ║
║   转粉率            {转粉率:.1%}    {get_rating(转粉率, bench["互动率"])}     ║
║   UV价值            {uv_value:.2f}元   {'✅ 优秀' if uv_value > 1 else '🟡 合格' if uv_value > 0.5 else '❌ 需优化'}     ║
╠══════════════════════════════════════════════════════╣
║ 【改进建议】                                         ║
"""
    
    # 生成改进建议
    suggestions = []
    if stay_rate < bench["停留"]["合格"]:
        suggestions.append("• 优化开场话术，增强前30秒吸引力")
        suggestions.append("• 增加干货/福利，减少纯产品讲解")
    if 互动率 < bench["互动率"]["合格"]:
        suggestions.append("• 增加互动频次，每1-2分钟引导一次")
        suggestions.append("• 设计福袋/红包，提升参与感")
    if 转粉率 < bench["互动率"]["合格"]:
        suggestions.append("• 优化关注引导话术，明确价值点")
        suggestions.append("• 在人气高峰时做关注引导")
    if uv_value < 0.5:
        suggestions.append("• 优化选品，提升高客单价产品比例")
        suggestions.append("• 强化价格锚点，增加组合套餐")
    
    if not suggestions:
        suggestions.append("• 数据表现良好，维持当前策略")
    
    for s in suggestions:
        report += f"║   {s:<47}║\n"
    
    report += "╚══════════════════════════════════════════════════════╝"
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="直播数据复盘")
    parser.add_argument("--uv", type=int, required=True, help="场观人数")
    parser.add_argument("--peak", type=int, required=True, help="峰值在线")
    parser.add_argument("--avg", type=int, required=True, help="平均在线")
    parser.add_argument("--gmv", type=int, default=0, help="GMV")
    parser.add_argument("--duration", type=int, required=True, help="直播时长(分钟)")
    parser.add_argument("--type", choices=["b2b", "c2c"], default="b2b", help="直播类型")
    parser.add_argument("--comments", type=int, default=0, help="评论数")
    parser.add_argument("--likes", type=int, default=0, help="点赞数")
    parser.add_argument("--follows", type=int, default=0, help="新增关注")
    parser.add_argument("--avg-stay", type=int, default=None, help="平均停留时长(秒)，平台实测值；不给则按平均在线/场观估算")
    
    args = parser.parse_args()
    print(analyze_livestream(
        args.uv, args.peak, args.avg, args.gmv, args.duration,
        args.type, args.comments, args.likes, args.follows, args.avg_stay
    ))
