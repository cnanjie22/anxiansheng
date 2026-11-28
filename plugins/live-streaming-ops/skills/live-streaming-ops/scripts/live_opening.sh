#!/usr/bin/env bash
# live_opening.sh — 生成直播开场话术
# 用法: live_opening.sh --product "产品名" --style "温暖|激情|专业" [--duration 60] [-o opening.md]

set -euo pipefail

usage() {
  cat >&2 <<'EOF'
Usage:
  live_opening.sh --product "产品/话题名" --style "温暖|激情|专业" [options]

Options:
  --product  产品/话题名称 (必需)
  --style   话术风格: 温暖 | 激情 | 专业 (必需)
  --duration 预估直播时长 分钟 (默认 60)
  -o, --output 输出文件 (默认 stdout)

Examples:
  live_opening.sh --product "储能项目投资" --style "专业" --duration 45 -o opening.md
  live_opening.sh --product "护肤套装" --style "温暖" -o opening.md
EOF
  exit 2
}

product=""
style=""
duration="60"
output=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --product) product="${2:-}"; shift 2 ;;
    --style)
      style="${2:-}"
      if [[ ! "$style" =~ ^(温暖|激情|专业)$ ]]; then
        echo "Error: --style must be 温暖, 激情, or 专业" >&2; exit 1
      fi
      shift 2 ;;
    --duration) duration="${2:-}"; shift 2 ;;
    -o|--output) output="${2:-}"; shift 2 ;;
    -h|--help) usage ;;
    -*)
      echo "Unknown option: $1" >&2; usage ;;
    ;;
    *) echo "Unknown arg: $1" >&2; usage ;;
  esac
done

if [[ -z "$product" ]]; then echo "Error: missing --product" >&2; exit 1; fi
if [[ -z "$style" ]]; then echo "Error: missing --style" >&2; exit 1; fi

# 根据风格选择话术模板
case "$style" in
  温暖)
    greeting="大家好呀，欢迎来到今天的直播间！💕"
    warm="我是你们的老朋友，今天特别开心能和大家见面。"
    preview="今天我们要聊的是——${product}，这可是我准备了很久的干货内容！"
    cta="大家可以把"已关注"打在评论区，先点亮小红心，方便回来找我们～"
    interaction="今天准备了超多福利，先剧透一点点：大家最期待什么？"
    ;;
  激情)
    greeting="各位直播间的家人们！今天这场直播绝对炸裂！🔥🔥🔥"
    warm="不要走开！今天${product}的内容，价值绝对超出你们想象！"
    preview="今天重点讲什么？先把眼睛瞪大——${product}，听完你会感谢我的！"
    cta="先点关注！不点关注的等会儿找不到我了！"
    interaction="来，公屏刷起来！"想要"刷起来，让我知道你们在！"
    ;;
  专业)
    greeting="各位好，欢迎来到今天的直播。"
    warm="我是本次直播的主讲，今天我们来深入探讨——${product}。"
    preview="今天的内容分三个部分，时长约${duration}分钟，我会尽量讲得深入一些。"
    cta="建议先关注，方便回看内容要点。"
    interaction="如果在听的过程中有任何问题，可以随时发在评论区，我会尽量解答。"
    ;;
esac

cat <<MARKDOWN
# 🎬 直播开场话术

**产品/话题**: ${product}
**风格**: ${style}
**预估时长**: ${duration} 分钟
**生成时间**: $(date '+%Y-%m-%d %H:%M')

---

## 1. 暖场开场（0-30秒）

${greeting}

${warm}

---

## 2. 内容预告（30秒-1分钟）

${preview}

> 本场内容结构预告：
> - 核心知识点梳理
> - 案例拆解
> - 互动答疑

---

## 3. 互动引导

${cta}

${interaction}

---

## 4. 话术要点提示

| 环节 | 要点 |
|------|------|
| 开场30秒 | 情绪要到位，和粉丝打招呼，唤醒沉睡粉丝 |
| 预告环节 | 制造悬念和期待感，不要一次性说完 |
| 互动引导 | 让粉丝动起来（评论/关注/点赞），提升初始互动数据 |
| 暖场完成 | 自然过渡到第一个内容环节，不要太生硬 |

---

## 5. B端直播特别提示（${style}风格）

$(if [[ "$style" == "专业" ]]; then
  cat <<'BMPT'
- 避免C端直播话术（如"家人们"），多用"各位""各位观众"
- 数据和案例要严谨，不要夸大
- 语速适中，给观众消化时间
- 引导私信转化时措辞要正式
BMPT
else
  cat <<'BMPT'
- B端直播同样需要暖场，但节奏可以稍快
- 尽早切入主题，B端决策者时间宝贵
- 制造专业感，但不冷漠
BMPT
fi)

MARKDOWN

if [[ -n "$output" ]]; then
  echo "Written to: $output"
fi
