# Open Source Skills · 开源技能集

[![CI](https://github.com/cnanjie22/anxiansheng/actions/workflows/ci.yml/badge.svg)](https://github.com/cnanjie22/anxiansheng/actions/workflows/ci.yml)

<img src="./assets/avatar-256.png" width="88" align="right" alt="anxiansheng">

把实战经验，做成 AI Agent 能直接执行的技能包。

> 这个人是干什么的？
> 做过短视频和直播运营，熟悉用 AI 工具提效。
> 所以这里的每个技能，都是**真实业务里跑出来的**，不是拍脑袋写的文档。

---

## 插件列表

| 插件 | 解决什么 | 技术栈 |
|---|---|---|
| [直播运营作战手册](./plugins/live-streaming-ops) | 直播脚本、黄金3秒话术、数据复盘、互动策略、冷启动起号、B端招商 | 零依赖 Python |
| [小红书视觉风格包](./plugins/xhs-school-brand-kit) | 对标拆解、批量封面出图、违禁词自检 | Pillow |
| [公众号发稿流水线](./plugins/wechat-mp-publisher) | md 转微信排版、封面配图、草稿箱同步 | requests |


三个插件均通过官方 validator 校验，CI 覆盖脚本冒烟测试（`.github/workflows/ci.yml`，Python 3.8 / 3.10 / 3.12 矩阵）。

---

## 安装

### Codex 插件市场

```bash
/plugin marketplace add cnanjie22/anxiansheng
/plugin install live-streaming-ops
```

### 手动安装

```bash
git clone https://github.com/cnanjie22/anxiansheng.git
cp -r anxiansheng/plugins/live-streaming-ops/skills/live-streaming-ops ~/.codex/skills/
```

技能目录：

| 平台 | 路径 |
|---|---|
| Codex | `~/.codex/skills/` |
| Claude Code | `~/.claude/skills/` |
| Cursor | `.cursor/rules/` 或 `.claude/skills/` |

---

## 为什么做这个

**技能（Skill）和提示词（Prompt）的区别**：提示词是一次性的，技能是可被 AI 自主发现、组合、复用的工作流单元。

一份好的 SKILL.md 要满足：
1. `description` 精准描述**何时触发**（这决定 AI 会不会用对）
2. 正文给决策树，不是给知识点罗列
3. 细节拆到 `references/`，按需加载，不占上下文
4. 能跑的脚本放 `scripts/`，不靠 AI 现场手搓

这套结构就是我在自己工作流里用的，开放出来给同样在做直播/短视频/内容运营的人。

---

## 仓库结构

```
anxiansheng/
├── .agents/plugins/
│   └── marketplace.json        # 市场源清单
└── plugins/
    └── live-streaming-ops/
        ├── .codex-plugin/
        │   └── plugin.json      # 插件清单（界面元数据）
        └── skills/
            └── live-streaming-ops/
                ├── SKILL.md      # 技能主文件
                ├── agents/openai.yaml
                ├── references/   # 细分领域文档
                └── scripts/      # 可执行工具
```

---

## 贡献

PR 之前先看各插件 README 的贡献说明。基本要求：

- 脚本**只用标准库**（或明确写清依赖），别人克隆下来就能跑
- 不提交任何密钥、token、内部文档链接
- 实测数据必须标来源和抓取日期；没有数据就写"我没量"

---

## License

各插件独立授权，当前均为 [MIT](./plugins/live-streaming-ops/LICENSE)。

---

## Star / Issue

如果哪个技能帮到你，点个 Star 让我知道该往哪深挖。
遇到问题直接提 issue，附上你的输入命令和实际输出。
