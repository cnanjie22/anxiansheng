# -*- coding: utf-8 -*-
"""
主题配置示例 —— 复制到你的项目目录，改成自己的即可。
★ 只改 Theme(...) 里的参数，模板逻辑一行都不用动 ★

用法：
    from theme_example import THEME
    from brand_engine import T1, T2, T3, T4
    T1("照片.jpg", "竖排主标题", "竖排副标", ["条目1","条目2","条目3"],
       "成品.jpg", THEME, "成品图")
"""
import os, sys

# 让 brand_engine 可被直接 import
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from brand_engine import Theme


# ============================================================
# ① 示例：某某大学 × 某某企业 · 校企联合实训基地
# ============================================================
THEME = Theme(
    # --- 机构信息 ---
    school="某某大学",
    school_en="SOME UNIVERSITY",
    college="某某学院",
    partner="某某企业",
    kicker="校企联合实训基地",
    footer_cn="某某大学 × 某某企业 · 某城市",
    footer_en="SOME UNIVERSITY  x  PARTNER LAB",

    # --- 配色（暖、沉稳、有分量）---
    ink="#2B1A12",        # 浅底上的主字
    brown="#6B3A26",      # 大面积底 / 侧栏
    brown_d="#4A2517",    # 深色底条
    gold="#C9964A",       # 结构色：logo / 分割线 / 圆点
    gold_l="#E5C07B",     # 深底上的主字
    cream="#F5EDE0",      # 正文底
    cream_d="#E4D5BE",    # 信息块底
    accent="#8C2B1E",     # 强调红
    accent2="#3F5B3A",    # 差异绿（阶梯末块）

    # --- 自制徽章（★ 绝不能画校徽 ★）---
    badge_letter="H",     # 首字母
    badge_mark="paw",     # 品类符号
)


# ============================================================
# ② 换项目示例：某职业院校 × 某科技公司 · 智能制造实训基地
# ============================================================
THEME_EXAMPLE_2 = Theme(
    school="某职业学院",
    school_en="SOME VOCATIONAL COLLEGE",
    college="智能制造学院",
    partner="某科技有限公司",
    kicker="产教融合实训基地",
    footer_cn="某职业学院 × 某科技有限公司 · 石家庄",
    footer_en="SOME VOCATIONAL COLLEGE  x  SOME TECH CO., LTD.",

    # 换行业时改色相，但角色分工不变：
    # 底色 / 深底 / 强调 / 主金 / 浅金 / 正文底 / 信息块底 / 差异色 / 主字墨
    ink="#1F2328",
    brown="#2F4550",      # 冷调深蓝灰
    brown_d="#1E2C33",
    gold="#C9A227",
    gold_l="#E8CE7A",
    cream="#F0F2F3",
    cream_d="#DCE0E2",
    accent="#B03A2E",
    accent2="#2E7D6B",

    badge_letter="S",
    badge_mark="gear",
)
