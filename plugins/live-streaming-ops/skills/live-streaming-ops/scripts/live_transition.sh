#!/usr/bin/env bash
# live_transition.sh — 生成过品话术（从A产品过渡到B产品）
# 用法: live_transition.sh --from "A产品" --to "B产品" [--style 温暖|激情|专业] [-o transition.md]

set -euo pipefail

usage() {
  cat >&2 <<'EOF'
Usage:
  live_transition.sh --from "A产品" --to "B产品" [options]

Options:
  --from    上一个产品名称 (必需)
  --to      下一个产品名称 (必需)
  --style   话术风格: 温暖 | 激情 | 专业 (默认 温暖)
  -o, --output 输出文件 (默认 stdout)

Examples:
  live_transition.sh --from "精华液" --to "面霜" -o transition.md
  live_transition.sh --from "储能项目分析" --to "氢能投资机会" --style 专业 -o transition.md
EOF
  exit 2
}

from_prod=""
to_prod=""
style="温暖"
output=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --from) from_prod="${2:-}"; shift 2 ;;
    --to) to_prod="${2:-}"; shift 2 ;;
    --style)
      style="${2:-}"
      if [[ ! "$style" =~ ^(温暖|激情|专业)$ ]]; then
        echo "Error: --style must be 温暖, 激情, or 专业" >&2; exit 1
      fi
      shift 2 ;;
    -o|--output) output="${2:-}"; shift 2 ;;
    -h|--help) usage ;;
    -*)
      echo "Unknown option: $1" >&2; usage ;;
    ;;
    *) echo "Unknown arg: $1" >&2; usage ;;
  esac
done

if [[ -z "$from_prod" ]]; then echo "Error: missing --from" >&2; exit 1; fi
if [[ -z "$to_prod" ]]; then echo "Error: missing --to" >&2; exit 1; fi

# 过品话术的核心：先收尾上一个产品，再自然引入下一个，制造"递进"或"升级"的感觉
cat <<MARKDOWN
# 🔀 过品话术：从 "${from_prod}" → "${to_prod}"

**上一个产品**: ${from_prod}
**下一个产品**: ${to_prod}
**风格**: ${style}
**生成时间**: $(date '+%Y-%m-%d %H:%M')

---

## 1. 上一个产品收尾话术（30-60秒）

### A. 回顾价值 + 自然收尾

$(if [[ "$style" == "温暖" ]]; then
cat <<TPL
"好了好了，${from_prod}我们就聊到这里。最后再强调一遍——[核心卖点1] 和 [核心卖点2]，真的非常适合[目标人群]。

还没下单的姐妹抓紧了，我们链接随时可能下架！

好，我们稍微休息30秒，喝口水，接下来要讲的内容会更精彩——"
TPL
elif [[ "$style" == "激情" ]]; then
cat <<TPL
"${from_prod}！抢到就是赚到！没抢到的等会儿回来还有机会！

好！重点来了——接下来这个品，我敢说你等了半天就是在等它！${to_prod}！"

[示意场控：切换绿幕/背景图]
TPL
else
cat <<TPL
"好的，${from_prod}的核心要点就这些。如果有进一步的问题，欢迎直播后私信咨询。

我们接着来看下一个话题——${to_prod}。

相比之下，这个项目的特点是……"
TPL
fi)

---

## 2. 过渡连接话术（自然引入）

### 经典递进型

"刚才是[基础/入门级]产品，接下来是[进阶/高阶版]——"

"前面我们解决了"怎么选"的问题，接下来要讲的是"怎么用/怎么落地"——"

### 关联递进型

"刚才说的是 ${from_prod} 的A面，现在来讲B面——"

"这两个产品是黄金搭档！先用 ${from_prod} 打底，再用 ${to_prod} 收尾，效果翻倍！"

### 人群精准型

"${from_prod} 适合[人群A]，但如果你觉得[痛点B]还没解决，那接下来这个 ${to_prod} 就是为你准备的。"

---

## 3. 下一个产品开场钩子（制造期待）

| 类型 | 话术 |
|------|------|
| 痛点钩子 | "很多人问我：用了 ${from_prod} 之后，后面该用什么？答案就是——${to_prod}。" |
| 升级钩子 | "如果说 ${from_prod} 是80分，那 ${to_prod} 就是95分——差距在哪里？" |
| 对比钩子 | "${from_prod} 和 ${to_prod} 到底有什么区别？来看——" |

---

## 4. 节奏提示

| 时间 | 动作 |
|------|------|
| 收尾阶段 | 不要拖沓，给出清晰的下单/行动指令 |
| 过渡阶段 | 停顿1-2秒，让观众意识到"换品了" |
| 开场钩子 | 抛出一个问题或悬念，吊住观众注意力 |

---

## 5. 过品话术模板（可直接用）

\`\`\`
"好，关于 ${from_prod} 我们就讲到这里。

还没下单的赶紧，${from_prod} 是我们今天的[低价/限量]款，卖完就没有了！

好了休息一下——接下来，${to_prod}，这可是今天的重头戏！

[停顿，等互动] 

来，公屏打"来了"让我知道你们准备好了！"
\`\`\`

MARKDOWN

if [[ -n "$output" ]]; then
  echo "Written to: $output"
fi
