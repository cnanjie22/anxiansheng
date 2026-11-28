# 直播运营作战手册 · Live Streaming Ops Skill

把直播运营的实战经验，固化成 AI Agent 可直接调用的技能包。

不是又一份"直播运营方法论"文档 —— 是一套能被 Codex / Claude Code 等 AI 编码助手**直接执行**的
直播作战系统：给一句需求，它给你能上播的脚本、能算的指标、能诊断的问题清单。

```
直播能力 = 内容力 × 话术力 × 数据力 × 互动力
```

---

## 这个技能解决什么问题

新手做直播最常见的四个坑：

| 坑 | 表现 | 本技能怎么解决 |
|---|---|---|
| 不知道写什么 | 打开直播软件脑子空白 | 60 分钟脚本结构 + 选品/主题适配表 |
| 留不住人 | 开播 30 秒人跑光 | 黄金 3 秒话术模板 + 起号三句话法 |
| 不会复盘 | 播完只看成交额 | 三维度复盘法 + 异常诊断树 |
| 互动是干的 | 弹幕没人理 | 福袋公式 + 分阶段互动节奏 |

---

## 安装

<details open>
<summary><b>方式一：Codex 插件市场（推荐）</b></summary>

```bash
# 添加市场源
/plugin marketplace add cnanjie22/anxiansheng

# 安装
/plugin install live-streaming-ops
```

</details>

<details>
<summary><b>方式二：直接克隆到技能目录</b></summary>

本仓库是 monorepo，技能在 `plugins/live-streaming-ops/skills/live-streaming-ops/`：

```bash
git clone https://github.com/cnanjie22/anxiansheng.git
cp -r anxiansheng/plugins/live-streaming-ops/skills/live-streaming-ops ~/.codex/skills/
```

</details>

### 方式三：手动拷贝

把 `plugins/live-streaming-ops/skills/live-streaming-ops/` 整个目录复制到你的技能目录即可：

| 平台 | 路径 |
|---|---|
| Codex | `~/.codex/skills/` |
| Claude Code | `~/.claude/skills/` |
| Cursor | `.claude/skills/`（Cursor 支持 skills） |

<details>
<summary><b>方式四：从本地仓库开发</b></summary>

想改这个技能，直接克隆本仓库改：

```bash
git clone https://github.com/cnanjie22/anxiansheng.git
cd anxiansheng/plugins/live-streaming-ops/skills/live-streaming-ops
python scripts/generate_script.py --help
```

改完跑一遍 CI 校验（脚本冒烟测试 + frontmatter 检查）再提交 PR。

</details>

---

## 装上之后怎么用

### 1. 让 AI 帮你写脚本

```
用 $live-streaming-ops 帮我写一场 60 分钟的直播脚本，
产品是空气炸锅，售价 299 原价 499，核心卖点：可视窗口、免洗、涂层不粘
```

生成结果是一个分段 JSON：暖场 → 引流 → 留人 → 转化 → 逼单 → 循环，每段带时长和话术要点。

### 2. 让 AI 读你的数据做复盘

```
$live-streaming-ops 这是我昨晚的直播后台截图，帮我分析问题出在哪
```

AI 会按「数据层 → 内容层 → 转化层」三层定位，给出可执行动作，不是"要提升互动"这种废话。

### 3. 让 AI 设计冷启动起号

```
$live-streaming-ops 我是新号，粉丝 200，怎么做 30 天起号
```

### 4. 直接跑命令行工具

```bash
cd skills/live-streaming-ops/scripts

# 生成直播脚本（JSON）
python generate_script.py --product "空气炸锅" --category "家电" \
  --price 299 --original-price 499 --duration 60 \
  --points "可视窗口" "免洗" "不粘涂层" --output script.json

# 生成直播预告文案
python generate_preview.py --topic "空气炸锅专场" --date "2026-12-01" --time "20:00"

# 数据复盘（自动算指标 + 给改进建议）
python analyze_metrics.py --uv 1200 --peak 320 --avg 150 --gmv 8000 \
  --duration 60 --comments 90 --likes 240 --follows 30
```

`analyze_metrics.py` 支持 `--avg-stay` 传入平台实测的平均停留时长（秒）。
不给的话会按「平均在线 / 场观 × 场次时长」估算。

---

## 技能包含什么

```
live-streaming-ops/
├── SKILL.md                      # 主决策树：六模块 + 场景路由
├── agents/openai.yaml            # 界面元数据
├── references/
│   ├── live-script-full.md       # 完整脚本库（636 行）
│   ├── wanwan-1160.md            # 1160 条话术精选
│   ├── copywriting.md            #  copywriting 方法论 + 短视频口播模板
│   ├── interaction.md            # 互动策略、福袋设计、弹幕话术
│   ├── data-analysis.md          # 三维度复盘法 + 异常诊断
│   ├── live-metrics.md           # 指标体系与基线值
│   ├── anchor-training.md        # 主播训练与心态管理
│   ├── scripts.md                # 脚本速查模板
│   └── openclaw-live-scripts.md  # 场景化脚本
└── scripts/                      # 零依赖 Python 工具（仅标准库）
    ├── generate_script.py        # 直播脚本生成
    ├── generate_preview.py       # 预告文案生成
    ├── analyze_metrics.py        # 数据复盘报告
    ├── live_replay_analysis.py   # 录播数据深度分析
    └── *.sh                      # 开场/互动/过款/收尾 话术速查
```

**依赖：Python 3.8+，零第三方库。** 脚本只用标准库，克隆下来就能跑。

---

## 覆盖场景

- **C 端引流直播**（涨粉、带货）
- **B 端招商直播**（转化客户、专业咨询）
- **新号起号冷启动**
- **实体企业 / AI 服务推广直播**
- **短视频口播文案**（从直播延伸）

---

## 设计原则

1. **真实感高于一切技巧** —— 话术可以迭代，但人设塌了就完了
2. **数据不编造** —— 没有数据就说"我没量"，不虚构
3. **建议必须可执行** —— 每条建议都要能落到"下一场具体做什么"
4. **零依赖优先** —— 脚本只用标准库，别人克隆就能跑

---

## 贡献

欢迎提 issue 和 PR：

- **报 bug**：附上你的输入命令和实际输出
- **补场景**：如果你做的品类不在现有话术库里，把你的实战话术贴上来
- **改基线**：`analyze_metrics.py` 里的 `BENCHMARKS` 是经验值，如果你有更准的行业数据，欢迎 PR

贡献的直播话术，我会标明来源和适用条件。

---

## License

[MIT](LICENSE)

---

## 相关

- 小红书视觉风格包（`xhs-school-brand-kit`）：批量封面出图 + 合规自检
- 公众号发稿流水线（`wechat-mp-publisher`）：md → 微信 HTML 排版 + 草稿同步

以上插件同在一个 Codex 市场源里，一次添加全部可用。
