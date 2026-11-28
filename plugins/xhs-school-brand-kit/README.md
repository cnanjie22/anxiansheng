# 小红书视觉风格包 · Xiaohongshu Brand Kit

一套可迁移的小红书账号打法：**对标拆解 → 定视觉主题 → 写封面文案 → 批量出图 → 合规自检**。

引擎已通用化 —— 换项目只改配色和机构名，模板逻辑一行不动。

---

## 解决什么问题

做小红书最费时间的不是写文案，是**把封面一张张做出来**。

这个技能把整套流程固化成：

- 4 套封面模板（竖排大字 / 横版标题 / 标签卡 / 卡片墙）
- 一份主题配置表（改 8 个色值 + 机构名，换整套视觉）
- 一个违禁词检查器（小红书广告法红线，自动扫）

---

## 安装

<details open>
<summary><b>方式一：Codex 插件市场（推荐）</b></summary>

```bash
/plugin marketplace add cnanjie22/anxiansheng
/plugin install xhs-school-brand-kit
```

</details>

<details>
<summary><b>方式二：手动克隆</b></summary>

```bash
git clone https://github.com/cnanjie22/anxiansheng.git
cp -r anxiansheng/plugins/xhs-school-brand-kit/skills/xhs-school-brand-kit ~/.codex/skills/
```

</details>

**依赖**：Python 3.8+ 与 `Pillow`（`pip install Pillow`）

---

## 用法

### 1. 配置主题

复制 `assets/theme_example.py` 到你的项目目录，改成自己的：

```python
from theme_example import THEME
```

只改这些，模板逻辑不用动：

| 参数 | 含义 |
| :--- | :--- |
| `school` / `school_en` | 机构中文名 / 英文名 |
| `college` / `partner` | 学院或企业方 |
| `kicker` | 副标（如"产教融合实训基地"） |
| `footer_cn` / `footer_en` | 底部机构条 |
| `ink` `brown` `gold` `cream` `accent` `accent2` | 配色 |
| `badge_letter` / `badge_mark` | 自制徽章 |

配色规则见 `references/visual-system.md`。整体调子 = **暖、沉稳、有分量**；禁止高饱和红、荧光色、渐变紫蓝、纯黑。

### 2. 出图

4 套模板，按内容选：

| 模板 | 适合 |
| :--- | :--- |
| `T1` | 竖排大字 + 侧栏，强视觉冲击 |
| `T2` | 横版标题 + 徽章 + 倒计时感 |
| `T3` | 标题 + 标签卡，适合清单/干货类 |
| `T4` | 卡片墙，适合多模块罗列 |

```python
from brand_engine import T1, T2, T3, T4

T1("照片.jpg", "竖排主标题", "竖排副标",
   ["条目1", "条目2", "条目3"],
   "成品.jpg", THEME, "成品图")
```

### 3. 合规自检

```bash
python scripts/compliance_check.py --root <你的项目目录>
```

自动扫描 Markdown / 封面渲染文案 / 成品图文件名里的违禁词，并给出人工确认清单。

> ⚠️ 首次使用请先改 `scripts/compliance_check.py` 顶部的 `BENCHMARK_KEYS`（对标方名称）和 `OUR_SIDE_KEYS`（我方标识），否则"对标方豁免"判断不生效。

---

## 目录结构

```
xhs-school-brand-kit/
├── SKILL.md                       # 五步工作流 + 决策说明
├── agents/openai.yaml
├── assets/
│   ├── brand_engine.py            # 渲染引擎（4 套模板）
│   └── theme_example.py           # 主题配置示例
├── references/
│   ├── benchmark-analysis.md      # 对标账号拆解方法
│   ├── visual-system.md           # 视觉基因 + 配色规则 + 文案公式
│   └── compliance-redlines.md     # 违禁词红线清单
└── scripts/
    └── compliance_check.py        # 合规自检器
```

---

## 设计原则

1. **对标要抓真数据** —— 读主页 `__INITIAL_STATE__` 拿真实粉丝/点赞数，不靠感觉
2. **能抄方法，不能抄东西** —— 后者通常是合规风险
3. **先合规再出图** —— 封面文案先过红线检查
4. **模板与配置分离** —— 换项目不改一行模板逻辑

---

## License

[MIT](LICENSE)

---

## 相关

- [直播运营作战手册](../live-streaming-ops) —— 直播脚本、话术、数据复盘、起号
