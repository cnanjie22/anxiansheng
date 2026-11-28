#!/usr/bin/env python3
"""
直播脚本生成工具 - 通用带货 / B端招商 / 专题分享
支持：C端引流直播脚本、B端招商直播脚本、专题分享脚本
"""

import sys
import json
import argparse
from datetime import datetime


def generate_script(product_name, category, price, original_price, 
                    target_duration=60, key_selling_points=None,
                    script_type="standard"):
    """生成直播脚本"""
    
    segments = []
    
    if script_type == "booth":
        # B端招商/路演直播
        segments = generate_booth_script(product_name, category, target_duration, key_selling_points)
    elif script_type == "topic":
        # 专题分享直播（行业分析/干货）
        segments = generate_topic_script(product_name, category, target_duration, key_selling_points)
    else:
        # 标准直播脚本
        segments = generate_standard_script(product_name, category, price, original_price, 
                                              target_duration, key_selling_points)
    
    return {
        "product": product_name,
        "category": category,
        "price": price,
        "original_price": original_price,
        "script_type": script_type,
        "target_duration": target_duration,
        "segments": segments,
        "generated_at": datetime.now().isoformat()
    }


def generate_standard_script(product_name, category, price, original_price, 
                               target_duration, key_selling_points):
    """标准直播脚本"""
    segments = []
    
    # 开场暖场
    segments.append({
        "time": "0-5min",
        "type": "开场暖场",
        "content": f"欢迎进入直播间的各位朋友！今天给大家带来{product_name}，先别走，有大福利！\n欢迎语 + 自我介绍\n今日内容预告\n互动引导（扣666）",
        "goal": "留人、拉互动",
        "key_words": ["欢迎", "扣666", "福利"]
    })
    
    # 引流过款
    segments.append({
        "time": "5-15min",
        "type": "引流过款",
        "content": f"来，先给大家看一下今天的{product_name}——\n【卖点】{' / '.join(key_selling_points or ['品质保障', '性价比高'])}\n【价格】原价{original_price}，今天直播间专属价{price}！",
        "goal": "建立价格锚点，拉互动",
        "key_words": ["价格", "福利", "扣要"]
    })
    
    # 主力过品
    duration_per_product = max(10, (target_duration - 30) // 3)
    main_start = 15
    for i, point in enumerate(key_selling_points or ['核心卖点讲解']):
        seg_start = main_start + i * duration_per_product
        segments.append({
            "time": f"{seg_start}-{seg_start+duration_per_product}min",
            "type": f"主力过品{i+1}",
            "content": f"来，重点说说这个——{point}\n【产品展示 + 讲解】\n【使用场景】\n【真实案例】",
            "goal": "深度讲解、促进下单",
            "key_words": [point, "案例", "场景"]
        })
    
    # 逼单环节
    seg_start = main_start + len(key_selling_points or ['']) * duration_per_product
    segments.append({
        "time": f"{seg_start}-{seg_start+5}min",
        "type": "逼单",
        "content": f"来！倒计时——10、9、8...\n今天库存就XX份，要的赶紧拍！\n拍了把单号打在评论区！",
        "goal": "促单、收单",
        "key_words": ["倒计时", "库存", "限时"]
    })
    
    # 收尾引流
    segments.append({
        "time": f"{target_duration-10}-{target_duration}min",
        "type": "收尾引流",
        "content": "感谢今天在场所有的朋友！下场直播预告：[内容]\n还没进粉丝群的赶紧进！\n关注公众号【炼金智术】，回复'直播'领资料包",
        "goal": "收尾、引流下播",
        "key_words": ["感谢", "下场预告", "粉丝群"]
    })
    
    return segments


def generate_booth_script(product_name, category, target_duration, key_selling_points):
    """B端招商/路演直播脚本"""
    segments = []
    
    # 开场
    segments.append({
        "time": "0-3min",
        "type": "开场",
        "content": f"欢迎各位企业家、投资人！\n今天这场直播，专门针对想了解{product_name}的朋友。\n先别走，文案有干货。",
        "goal": "筛选目标观众、留人",
        "key_words": ["企业家", "投资人", "干货"]
    })
    
    # 行业现状
    segments.append({
        "time": "3-15min",
        "type": "行业现状",
        "content": f"【{product_name}行业数据】\n- 市场规模统计\n- 政策支持力度\n- 发展趋势分析\n- 投资机会概览",
        "goal": "建立专业权威",
        "key_words": ["数据", "政策", "趋势", "机会"]
    })
    
    # 项目/案例拆解
    segments.append({
        "time": "15-30min",
        "type": "案例拆解",
        "content": f"【典型案例分析】\n案例背景介绍\n投资规模与回报\n我们的咨询视角\n避坑提示",
        "goal": "展示专业能力",
        "key_words": ["案例", "IRR", "回报", "避坑"]
    })
    
    # 服务/产品介绍
    segments.append({
        "time": "30-40min",
        "type": "服务介绍",
        "content": f"【我们能帮你做什么】\n咨询服务内容\n服务流程\n成功案例\n客户见证",
        "goal": "植入转化钩子",
        "key_words": ["咨询", "服务", "案例"]
    })
    
    # 限时福利
    segments.append({
        "time": "40-50min",
        "type": "限时福利",
        "content": f"【直播间专属福利】\n今天预约咨询，费用8折\n限量10个名额\n私信'预约'即可锁定",
        "goal": "催单转化",
        "key_words": ["限时", "折扣", "私信"]
    })
    
    # Q&A + 收尾
    segments.append({
        "time": "50-60min",
        "type": "Q&A + 收尾",
        "content": "【精选问题回答】\n【下场直播预告】\n【引导关注公众号】\n【感谢话术】",
        "goal": "收尾、引流公众号",
        "key_words": ["下场预告", "关注", "感谢"]
    })
    
    return segments


def generate_topic_script(product_name, category, target_duration, key_selling_points):
    """专题分享直播脚本（行业分析/干货输出）"""
    segments = []
    
    # 开场
    segments.append({
        "time": "0-3min",
        "type": "开场",
        "content": f"欢迎进来！今天聊{product_name}。\n不讲概念，讲项目、讲数据、讲机会。\n觉得有用的，扣666。",
        "goal": "建立期待、留人",
        "key_words": ["干货", "数据", "机会", "扣666"]
    })
    
    # 行业数据
    segments.append({
        "time": "3-12min",
        "type": "行业数据",
        "content": f"【{product_name}核心数据】\n市场规模与增速\n政策支持力度\n产业链产值\n关键成本趋势",
        "goal": "建立专业权威",
        "key_words": ["数据", "市场规模", "政策"]
    })
    
    # 深度分析
    duration_per_point = max(8, (target_duration - 30) // len(key_selling_points)
                              if key_selling_points else 10)
    seg_start = 12
    for i, point in enumerate(key_selling_points or ['投资机会', '风险提示']):
        segments.append({
            "time": f"{seg_start}-{seg_start+duration_per_point}min",
            "type": f"深度分析{i+1}",
            "content": f"【{point}】\n核心逻辑\n数据支撑\n真实案例\n判断标准",
            "goal": "输出干货价值",
            "key_words": [point, "逻辑", "案例"]
        })
        seg_start += duration_per_point
    
    # 互动问答
    segments.append({
        "time": f"{seg_start}-{seg_start+8}min",
        "type": "互动问答",
        "content": "【观众问题解答】\n精选3-5个典型问题\n引导私信深度咨询\n私信'问题'+具体描述",
        "goal": "拉互动、筛意向",
        "key_words": ["问题", "私信", "咨询"]
    })
    
    # 收尾引流
    segments.append({
        "time": f"{target_duration-5}-{target_duration}min",
        "type": "收尾引流",
        "content": "【下场预告】\n【公众号引流】关注【炼金智术】，回复'直播'领资料\n【粉丝群引流】",
        "goal": "引流私域",
        "key_words": ["关注", "粉丝群", "资料"]
    })
    
    return segments


def main():
    parser = argparse.ArgumentParser(description="生成直播脚本 - 通用带货 / B端招商 / 专题分享")
    parser.add_argument("--product", required=True, help="产品/主题名称")
    parser.add_argument("--category", default="通用", help="产品品类")
    parser.add_argument("--price", help="直播价格（B端可不填）")
    parser.add_argument("--original-price", help="原价（B端可不填）")
    parser.add_argument("--duration", type=int, default=60, help="目标时长(分钟)")
    parser.add_argument("--points", nargs="+", help="核心卖点/话题列表")
    parser.add_argument("--type", choices=["standard", "booth", "topic"], 
                        default="standard", help="脚本类型：standard=标准带货, booth=B端招商, topic=专题分享")
    parser.add_argument("--output", "-o", help="输出文件路径(JSON格式)")
    
    args = parser.parse_args()
    
    price = args.price or "面议"
    original_price = args.original_price or "面议"
    
    script = generate_script(
        product_name=args.product,
        category=args.category,
        price=price,
        original_price=original_price,
        target_duration=args.duration,
        key_selling_points=args.points,
        script_type=args.type
    )
    
    output = json.dumps(script, ensure_ascii=False, indent=2)
    
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(output)
        print(f"脚本已保存到: {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()
