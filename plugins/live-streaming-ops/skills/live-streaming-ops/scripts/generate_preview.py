#!/usr/bin/env python3
"""
直播预告文生成脚本
用法: python3 generate_preview.py --topic "产品或主题名称" --date "2026-04-05"
"""

import argparse
from datetime import datetime

TEMPLATE_B2B = """【直播预告】{topic}

📅 时间：{date} {time}
🎯 直播主题：{topic}

🔥 今日看点：
{highlights}

💡 适合人群：
• 正在做{industry}项目的企业和投资人
• 关注本赛道的专业投资者
• 想找专业团队做项目咨询的朋友

🎁 直播间专属福利：
预约咨询享8折（仅限直播间名额）

👉 点击下方预约，直播开始前提醒你！
"""

TEMPLATE_C2C = """【直播预告】{topic}

⏰ {date} {time} 开播！

{intro}

🎁 今晚福利：
{福利描述}

👇 赶紧预约，直播前收到提醒！
"""

def generate_b2b_preview(topic, date, time="20:00", industry="行业"):
    highlights = [
        f"最新{industry}行业数据解读",
        f"典型项目案例拆解（投资规模/回报周期）",
        "专业咨询团队经验分享",
        "直播间专属咨询优惠"
    ]
    return TEMPLATE_B2B.format(
        topic=topic,
        date=date,
        time=time,
        industry=industry,
        highlights="\n".join([f"{i+1}. {h}" for i, h in enumerate(highlights)])
    )

def generate_c2c_preview(topic, date, time="20:00", intro="", 福利描述=""):
    return TEMPLATE_C2C.format(
        topic=topic,
        date=date,
        time=time,
        intro=intro or f"今晚聊聊{topic}，全程干货！",
        福利描述=福利描述 or "关注就送XXX"
    )

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="生成直播预告文")
    parser.add_argument("--topic", required=True, help="直播主题")
    parser.add_argument("--date", required=True, help="直播日期 YYYY-MM-DD")
    parser.add_argument("--time", default="20:00", help="直播时间")
    parser.add_argument("--type", choices=["b2b", "c2c"], default="b2b", help="直播类型")
    parser.add_argument("--industry", default="行业", help="行业类型")
    
    args = parser.parse_args()
    
    if args.type == "b2b":
        result = generate_b2b_preview(args.topic, args.date, args.time, args.industry)
    else:
        result = generate_c2c_preview(args.topic, args.date, args.time)
    
    print(result)
