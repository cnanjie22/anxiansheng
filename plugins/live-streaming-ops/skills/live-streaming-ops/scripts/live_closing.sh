#!/usr/bin/env bash
# live_closing.sh — 生成逼单/结束话术
# 用法: live_closing.sh --discount "5折" [--product "产品名"] [--style 温暖|激情|专业] [-o closing.md]

set -euo pipefail

usage() {
  cat >&2 <<'EOF'
Usage:
  live_closing.sh --discount "优惠信息" [options]

Options:
  --discount  折扣信息，如 "5折"、"立减200"、"买二送一" (必需)
  --product   产品名称 (默认 "本场主推产品")
  --style     话术风格: 温暖 | 激情 | 专业 (默认 温暖)
  --next-live 下场直播时间/主题 (可选)
  -o, --output 输出文件 (默认 stdout)

Examples:
  live_closing.sh --discount "5折限量" --product "精华液" -o closing.md
  live_closing.sh --discount "立减300" --next-live "明晚8点 氢能专场" --style 专业 -o closing.md
EOF
  exit 2
}

discount=""
product="本场主推产品"
style="温暖"
next_live=""
output=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --discount) discount="${2:-}"; shift 2 ;;
    --product) product="${2:-}"; shift 2 ;;
    --style)
      style="${2:-}"
      if [[ ! "$style" =~ ^(温暖|激情|专业)$ ]]; then
        echo "Error: --style must be 温暖, 激情, or 专业" >&2; exit 1
      fi
      shift 2 ;;
    --next-live) next_live="${2:-}"; shift 2 ;;
    -o|--output) output="${2:-}"; shift 2 ;;
    -h|--help) usage ;;
    -*)
      echo "Unknown option: $1" >&2; usage ;;
    ;;
    *) echo "Unknown arg: $1" >&2; usage ;;
  esac
done

if [[ -z "$discount" ]]; then echo "Error: missing --discount" >&2; exit 1; fi

cat <<MARKDOWN
# 🎯 逼单/结束话术

**产品**: ${product}
**优惠**: ${discount}
**风格**: ${style}
**下场直播**: ${next_live:-待定}
**生成时间**: $(date '+%Y-%m-%d %H:%M')

---

## 一、逼单话术（催单环节）

### 核心催单策略

| 策略 | 话术方向 | 适用场景 |
|------|----------|----------|
| 稀缺性 | "仅剩XX件"、"库存不足" | 限量秒杀 |
| 紧迫感 | "今晚恢复原价"、"活动仅限今天" | 限时折扣 |
| 价值锚点 | "原价XX，现价XX，省了XX元" | 价值感强产品 |
| 社交证明 | "已经有XX人下单" | 热卖产品 |

---

### 逼单话术模板

#### 1. 价格锚点型
$(if [[ "$style" == "温暖" ]]; then
cat <<TPL
"来来来，最后给大家算一笔账。

${product} 日常价 XX 元，今天直播间专属价 XX 元，领完券再减XX元，到手只要 XX 元。

这相当于打了 ${discount}，比双十一还便宜！"
TPL
elif [[ "$style" == "激情" ]]; then
cat <<TPL
"不要走开不要走开！

${product} 今日直播间 —— ${discount}！已经XXX人下单！

我告诉你们，这个价格在线下根本不可能有！错过今天再等一年！"
TPL
else
cat <<TPL
"${product} 的定价策略是这样的：日常定价 XX 元，直播间专属优惠 XX 元，叠加 ${discount} 权益后，实际到手 XX 元。

对比市场同类产品，我们的溢价幅度在 XX% 以内。"
TPL
fi)

#### 2. 稀缺紧迫型
$(if [[ "$style" == "温暖" ]]; then
cat <<TPL
"最后3分钟！这波 ${discount} 的 ${product}，库存只剩 XX 件了！

想要的姐妹抓紧下单，晚了就没了——"
TPL
elif [[ "$style" == "激情" ]]; then
cat <<TPL
"最后！最后！最后！

3！2！1！上链接！${discount}！

库存XX件！抢到的扣"抢到"！"
TPL
else
cat <<TPL
"优惠 ${discount} 的 ${product} 库存有限，预计将在 XX:XX 前后售罄。

建议有明确需求的观众尽快下单，避免错过。"
TPL
fi)

#### 3. 组合催单型
"还没下单的宝贝，链接我放在左下角了！

今天是 ${discount}，明天恢复原价！不要犹豫——早买早享受！"

---

## 二、收尾引流话术

### A. 引流私域/粉丝群

$(if [[ "$style" == "温暖" ]]; then
cat <<TPL
"今天没买够的姐妹，欢迎加入我们的粉丝群，群里有专属优惠券，还有下期直播剧透～

点击直播间的【加入粉丝群】按钮就可以啦！"
TPL
elif [[ "$style" == "激情" ]]; then
cat <<TPL
"家人们！想第一时间知道下次直播什么时候？加入粉丝群，群公告里有答案！

还有XX位专属福利，先到先得！"
TPL
else
cat <<TPL
"后续我们会在粉丝群内同步直播回放链接和本期内容摘要。

有意向的观众可以点击【私信】，我们的工作人员会尽快联系您。"
TPL
fi)

### B. 下场直播预告

$(if [[ -n "$next_live" ]]; then
cat <<TPL
"最后剧透一下——下场直播时间是 ${next_live}！

到时候我会讲……[一句话剧透]，感兴趣的先点关注，不见不散！"
TPL
else
cat <<TPL
"下期直播预告：关注后会在第一时间收到通知。

有什么想听的主题，可以在评论区告诉我！"
TPL
fi)

---

## 三、完整收尾话术示例

\`\`\`
好了各位家人，今天的直播就接近尾声了。

最后再给大家三分钟时间下单 —— ${product}，${discount}！

链接在左下角，点击就能直接购买。

[重复核心卖点，30秒]

好，时间到。我们今天的直播就到这里结束了。

感谢大家今天的陪伴，[温暖/激情/专业告别语]

下场直播 ${next_live:-时间待定}，不见不散！

拜拜～ 🎉
\`\`\`

---

## 四、逼单禁忌

| ❌ 禁忌 | ✅ 正确做法 |
|--------|------------|
| 反复催促不下单 | 给出明确时间节点，一次性讲清利益 |
| 贬低竞品 | 强调自身优势，不提竞品名称 |
| 虚假库存 | 真实报库存，已售罄就告知售罄 |
| B端用C端话术 | 专业严谨，用数据说话 |

MARKDOWN

if [[ -n "$output" ]]; then
  echo "Written to: $output"
fi
