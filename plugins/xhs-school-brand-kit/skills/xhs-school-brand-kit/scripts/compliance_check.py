# -*- coding: utf-8 -*-
"""
校企联合账号合规自检
=================================================================
查「会发布到平台上的内容」是否触碰红线。

★ 核心设计（决定这份工具有没有用）★
  不能简单 grep 违禁词：
    ① 「禁用词清单」本身含"官方""速冲"，直接 grep 满屏误报
    ② 「最后」「第一步」在正常中文里极常见
    ③ 检查器自己的源码也含这些词，会自我误报

  判定原则——「出现位置」决定「是不是违规」：
    违规 = 这句话是要给人看的（发布文案）
    不违规 = 这句话是在讲规则（清单/对照表/说明/自检项）
  实现：
    · 识别「规则性语句」特征并跳过：
        - 以 - 开头且整行是词组罗列（"官方""速冲""最后名额"）
        - 含「无」「没有」「不用」「不能」「不是」等否定/约束标记
        - 自检清单行（"5. [ ] 无「…」"）
        - 表格左列是违禁词的对照表
        - 反引号包裹的示例
    · 只对「纯文案行」报警：不含规则性措辞、不是清单、不是对照表左列
    · RISK 级只在完整短语命中时提示，单字级不报
    · 排除检查器自身与通用库的「禁用词说明」

用法：
    python compliance_check.py --root <项目目录>
    python compliance_check.py --root <项目目录> --warn
"""
import argparse, pathlib, re, sys


# ============ 违禁词库 ============
# ============================================================
# 机构相关关键词
# ★ 改成你自己的机构名，否则"对标方豁免"判断会失效 ★
#   BENCHMARK_KEYS —— 对标方（表中引用它属于研究对比，不算违规）
#   OUR_SIDE_KEYS  —— 我方标识（同行出现它，说明这一列是我们自己的合规表述）
# ============================================================
BENCHMARK_KEYS = ["浙大", "浙江大学"]
OUR_SIDE_KEYS = ["校企联合", "我们", "联合", "产教融合"]
HARD = {
    "官方课程": "不能宣称官方课程",
    "官方授权": "不能宣称官方授权",
    "速冲": "不能用催促型营销词",
    "最后名额": "不能用稀缺性逼单",
    "名额有限": "不能用稀缺性逼单",
    "包就业": "不能承诺就业结果",
    "考证必过": "不能承诺考证结果",
    "轻松月入": "不能承诺收入",
    "月入过万": "不能承诺收入",
    "稳赚": "不能承诺收益",
    "零风险": "不能承诺收益",
    "包治": "不能宣称疗效",
    "替代药物": "不能宣称替代药物",
    "兽医推荐": "不能冒用专业背书",
    "包你": "不能承诺结果",
}

# 疗效类：只在"宣称"语境下才算违规（教学语境讲知识是允许的）
MEDICAL_CONTEXT = {"治疗": "不能宣称疗效", "消炎": "不能宣称疗效"}
MEDICAL_ALLOW = ["不能", "不讲", "不说", "无", "没有", "禁", "不宣称",
                  "替代药物", "教", "讲", "知识", "误区", "辟谣", "风险", "规范"]

# RISK：完整短语
RISK = {
    "官方": "确认是否真有官方授权",
    "最好": "绝对化用语（广告法风险）",
    "最佳": "绝对化用语（广告法风险）",
    "最低价": "绝对化用语（广告法风险）",
    "第一品牌": "绝对化用语（广告法风险）",
    "全国第一": "绝对化用语（广告法风险）",
    "唯一": "绝对化用语（广告法风险）",
    "顶级": "绝对化用语（广告法风险）",
    "最强": "绝对化用语（广告法风险）",
    "国家级": "需资质证明",
}

OTHERS = ["浙大", "浙江大学"]


# ============ 语境识别 ============
RULE_MARKERS = [
    "禁用", "违禁", "不能说", "不能写", "不能承诺", "不能宣称", "不能蹭",
    "不能冒用", "替换为", "替换成", "改写为", "改为", "改写成", "对照",
    "红线", "不得", "禁止", "不要", "不用", "别用", "避免", "慎用",
    "核验", "换成", "命中", "扫描", "自检", "检查项", "风险点",
    "没有", "无「", "无「", "不写", "不是官方", "非官方", "自曝",
]
SKIP_PREFIX = [
    "- ❌", "- ⚠️", "- ✅", "- [ ]", "- [x]", "| ❌", "| ⚠️", "| 禁用",
    "❌", "⚠️", "✅", "> ⚠️", "> ✅", "□ ", "5. [ ]", "6. [ ]", "7. [ ]",
]
BACKTICK = re.compile(r"`[^`]*`")
# 引用/分析语境：出现这些词说明这行在「引用别人 / 对比分析」而非「写自己的文案」
QUOTE_MARKERS = ["对标", "竞品", "同构", "对标参考", "对标方", "拆解",
                 "浙大", "浙江大学", "参考借鉴", "结构 =", "换成我们",
                 "差异", "对照", "模仿", "借鉴", "他们", "对方"]
# 自检清单：形如 "5. [ ] 无「…」"
CHECKLIST = re.compile(r"^\s*\d+\.\s*\[[ xX]?\]\s*")


def _rule_line(s: str) -> bool:
    """判断这行是不是在「讲规则 / 做引用分析」而不是「写要发布的文案」"""
    if any(s.startswith(p) for p in SKIP_PREFIX):
        return True
    # 引用分析语境：整行提到对标方 / 对标结构 → 是研究笔记
    if any(k in s for k in QUOTE_MARKERS):
        return True
    if CHECKLIST.match(s):
        return True
    if any(k in s for k in RULE_MARKERS):
        return True
    # 表格左列命中违禁词 = 对照表
    if s.startswith("|"):
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) >= 2 and any(w in cells[0] for w in list(HARD) + list(RISK)):
            return True
        # 表格里引用了对标方 → 研究对照
        if any("浙大" in c or "浙江大学" in c for c in cells):
            return True
        # ★ 对照表：违禁词出现在"对标方那一列"，我们那列是合规表述
        #   识别特征——同行出现我们侧标识（校企联合/我们/联合）
        ours = ("校企联合", "我们", "联合", "产教融合", "港嘉", "农大")
        if any(any(k in c for k in ours) for c in cells):
            return True
    # 整行是引号包裹的词组罗列（"报名""招生""名额有限""速冲"）
    stripped = s.lstrip("- ").strip()
    if stripped and stripped.count('"') >= 2 and stripped.count('"') % 2 == 0:
        inner = stripped.replace('"', ' ')
        if len(inner.strip()) <= 40 and any(w in inner for w in list(HARD) + list(RISK)):
            return True
    return False


def scan_lines(lines, words, medical=False):
    hits = []
    for ln_no, line in enumerate(lines, 1):
        s = line.strip()
        if not s or _rule_line(s):
            continue
        clean = BACKTICK.sub("", line)
        for w, why in words.items():
            if w not in clean:
                continue
            if medical and any(a in clean for a in MEDICAL_ALLOW):
                continue
            hits.append((ln_no, w, why, clean.strip()[:80]))
    return hits


def scan_doc(path: pathlib.Path):
    text = path.read_text(encoding="utf-8")
    head = text[:600]
    is_internal = any(k in path.name or k in head
                      for k in ["对标", "拆解", "差异表", "红线", "手册"])
    lines = text.split("\n")

    # 对标拆解文档整篇都是引用竞品原文做研究，豁免 HARD / OTHERS
    if "拆解" in path.name or "对标" in path.name:
        return [], [], [], True
    hard = scan_lines(lines, HARD)
    hard += scan_lines(lines, MEDICAL_CONTEXT, medical=True)
    risk = [] if is_internal else scan_lines(lines, RISK)
    others = [] if is_internal else scan_lines(lines, {w: "不得蹭对标方名义" for w in OTHERS})
    return hard, risk, others, is_internal


def scan_cover_scripts(root: pathlib.Path):
    """只扫 render_*.py —— 那里是真正传给模板的文案。
    通用库/检查器源码里的违禁词是「说明」，不是文案。"""
    strings = set()
    pat = re.compile(r'"([^"\n]*[\u4e00-\u9fff][^"\n]*)"')
    pat2 = re.compile(r"'([^'\n]*[\u4e00-\u9fff][^'\n]*)'")
    for f in root.rglob("render*.py"):
        if "__pycache__" in str(f):
            continue
        try:
            txt = f.read_text(encoding="utf-8")
        except Exception:
            continue
        for m in list(pat.finditer(txt)) + list(pat2.finditer(txt)):
            s = m.group(1)
            if 3 <= len(s) <= 60 and "\\n" not in s:
                strings.add(s)
    return strings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--warn", action="store_true", help="RISK 级也判定为失败")
    args = ap.parse_args()
    root = pathlib.Path(args.root)

    print("=" * 66)
    print(f"合规自检 · {root.name}")
    print("=" * 66)
    failed = False

    for f in sorted(root.glob("*.md")):
        hard, risk, others, is_internal = scan_doc(f)
        if hard or others:
            failed = True
            print(f"HIT  {f.name}")
            for ln, w, why, txt in hard + others:
                print(f"     L{ln}  「{w}」 {why}")
                print(f"          {txt}")
        elif risk:
            if args.warn:
                failed = True
            print(f"{'HIT ' if args.warn else 'WARN'} {f.name}（{len(risk)} 处需人工确认）")
            for ln, w, why, txt in risk:
                print(f"     L{ln}  「{w}」 {why}")
                print(f"          {txt}")
        else:
            print(f"OK   {f.name}" + ("（内部分析文档）" if is_internal else ""))

    print("-" * 66)
    cover_strings = scan_cover_scripts(root)
    words = dict(HARD); words.update(RISK)
    hits = []
    for s in sorted(cover_strings):
        for w, why in words.items():
            if w in s:
                hits.append((w, why, s))
    if hits:
        failed = True
        print(f"HIT  封面渲染文案（{len(cover_strings)} 条中命中）")
        for w, why, s in hits:
            print(f"     「{w}」 {why}")
            print(f"          {s}")
    else:
        print(f"OK   封面渲染文案（扫描 {len(cover_strings)} 条，0 处违禁）")

    print("-" * 66)
    bad = []
    for f in root.rglob("*"):
        if f.is_file() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            if f.parent.name.startswith("_"):
                continue
            for w in list(HARD) + OTHERS:
                if w in f.stem:
                    bad.append((f.name, w))
    if bad:
        failed = True
        print("HIT  成品图文件名含违禁词")
        for n, w in bad:
            print(f"     {n}  「{w}」")
    else:
        print("OK   成品图文件名")

    print("-" * 66)
    print("人工确认项（工具无法自动判定，需人核对）：")
    print("  □ 未使用校徽 / 学校注册标识（只用文字版联合标识 + 自制徽章）")
    print("  □ 背书身份（如「双创导师」「认证」「协会推荐」）均有书面依据")
    print("  □ 素材为 AI 生成时已勾选平台的 AI 生成标识")
    print("  □ 涉及食品功效/营养声称的表述已按广告法与食品法规复核")
    print("  □ 版权：照片/字体/音乐均有商用授权")
    print("=" * 66)

    if failed:
        print("结论：存在需处理项")
        sys.exit(1)
    print("结论：自动检查全部通过")


if __name__ == "__main__":
    main()
