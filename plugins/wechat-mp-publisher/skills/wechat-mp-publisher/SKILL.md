---
name: wechat-mp-publisher
description: 微信公众号的发文、排版与对标分析流水线。当用户提到"公众号发稿""改公众号排版""列表排版坏了""配图不够""对标账号排版参数""同步草稿箱""生成封面/正文配图""抓取公众号文章排版数据"时使用。封装 md 转微信 HTML 排版系统、Playwright 对标抓取器、封面/配图生成、草稿同步与回归测试。
---

# 公众号发文流水线

技能目录：`skills/wechat-mp-publisher/`

**这个 skill 解决的核心问题**：微信编辑器会静默剥离一部分 HTML/CSS 属性，
导致本地 Chrome 预览正常、后台预览散架。本 skill 把踩过的坑固化成
**代码 token + 回归测试**，不要凭直觉重写排版。

---

## 何时用 / 何时不用

**该用**：
- 写/改公众号文章正文（`strategy/articles/*.md`）并同步到草稿箱
- 排版坏了（列表散架 / 表格溢出 / 加粗不见 / 图裂）
- 要做对标账号的排版参数分析
- 生成封面图、正文配图

**不该用**：
- 需要 `freepublish` / `datacube` / `menu` API（**需要账号具备相应权限**，否则会报 48001）
- 后台人工操作（简介、菜单、自动回复）→ 走 `strategy/对标账号分析.md` §8

---

## 一、铁律（违反必出事）

1. **已发布的文章不能被重新建成草稿**。改内容一律走 `sync`（`draft_update` 原地更新）。
   **绝不能重复调 `draft/add`** —— 会产生重复草稿。
2. **改完 md 必须重跑 5 个测试再 sync**。
3. **改标题必须重跑字节校验**（≤64 字节，中文 3 字节）。
4. **凭证绝不提交、绝不打印**。优先用环境变量 `WECHAT_APPID` / `WECHAT_APPSECRET`；若使用 `公众号API.txt` 文件，它已被 `.gitignore` 排除。
5. **数字必须真实**。没数据就写「我没量」，不编。
6. **不虚构对标数据**。引用必须带来源 URL + 抓取日期。

---

## 二、排版系统（微信安全属性清单）

### 微信会剥离的属性（禁止使用）

| 属性 | 后果 | 替代 |
|---|---|---|
| `<ol>/<ul>/<li>` 的 list 语义 | 序号变裸文本、每项独占一段 | `<p>` + 自绘 marker |
| inline-block 上的 `height` | badge 塌成 0 高 → 内容被挤到下一行 | `padding` 撑高 |
| `text-indent` 负值（不加在 badge 内重置） | badge 里数字被挤出可视区 | badge 内加 `text-indent:0` |

### 当前 token（`wechat_mp/publish.py` 顶部）

```python
BRAND      = "#1A7F5A"   # 品牌绿，唯一强调色
BRAND_DARK = "#0E5C40"
BRAND_SOFT = "#EAF5F0"   # 浅品牌底（代码块/表头/加粗底）
INK        = "#1F2329"   # 正文墨色
INK_SUB    = "#5F6B7A"
RULE       = "#E3E6E8"
BODY_SIZE  = "16px"      # 正文字号（实测对标：量子位 16px、机器之心 15-17px）
BODY_LH    = "1.8"
PARA_GAP   = "18px"
```

### 列表项正确写法

```html
<!-- 有序：悬挂缩进 + padding 撑高 -->
<p style="margin:8px 0;font-size:16px;line-height:1.8;color:#1F2329;
          letter-spacing:.3px;padding-left:26px;text-indent:-26px;">
  <span style="display:inline-block;min-width:18px;padding:2px 6px;
               text-align:center;border-radius:4px;background:#1A7F5A;
               color:#FFFFFF;font-size:12px;line-height:1.4;font-weight:700;
               font-family:Arial,Helvetica,sans-serif;text-indent:0;
               margin-right:8px;vertical-align:middle;">1</span>
  正文内容
</p>
```

**三个关键点**：
1. badge 用 `padding:2px 6px` 不用 `height`
2. 列表项用 `padding-left:26px;text-indent:-26px`（悬挂缩进，续行对齐文字起点）
3. badge 内必须 `text-indent:0`（否则数字被负缩进挤出）

### 表格降级规则（375px 手机）

| 列数 | 字号 | 内边距 |
|---|---|---|
| 2 列 | 14px | 10px 12px |
| 3 列 | 13px | 8px 7px |
| 4 列 | 12px | 6px 5px |
| ≥5 列 | 12px | 5px 4px |

必须带 `max-width:100%` + `table-layout:fixed` + `overflow-wrap:anywhere`。

---

## 三、标准工作流

### A. 改文章正文

```powershell
# 1) 改 strategy/articles/T0XX.md
# 2) 跑全部回归测试（必须全绿）
python tests\test_encoding.py
python tests\test_layout.py
python tests\test_lists.py
python tests\test_figs.py
python tests\test_numbers.py

# 3) 本地 375px 预览（发稿前必做）
python strategy\preview.py --topic T025 --find "公式一" --len 1400 --out assets\preview\x.png

# 4) 同步草稿（不产生重复）
python wechat_mp\pipeline.py sync --stage S1
#    期望输出：更新 5 / 新建 0 / 跳过 6

# 5) 回读验证
python -c "..." # draft_batchget，确认草稿数与预期一致
```

### B. 生成配图 / 封面

```powershell
python strategy\make_figs.py                    # 全部正文配图
python strategy\make_cover3.py --all            # 全部封面（AI 生图，当前标准）
python strategy\make_cover3.py --topic T025     # 单篇封面
python strategy\make_cover2.py --all            # 纯代码兜底封面（无 AI 时用）
python strategy\upload_figs.py --force --only T025 T027   # 上传素材库
```

**封面规范（2026-11-27 起，强制）**：**零文字**。

- 微信信息流里文章标题已经压在封面上方，封面再写标题 = 二次废话，还挤掉主视觉。
- 封面只负责：在缩略图尺寸下让人认出「这是哪类内容」。
- 图形必须**从文章内容推导**，一个强主剪影 + 少量辅助元素，全图形化不出现文字/数字。
- 品牌识别用**左上角无字几何标记**（三角+内圆），不要写「炼金」文字角标。
- 配色仍是 2–3 色相渐变 + 1 点缀色（封面 ≠ 正文的单一强调色）。
- 加暗角 + 轻微噪点（微信压缩后渐变会出色带）。

5 篇的图形母题：

| 文章 | 内容 | 主剪影 |
|---|---|---|
| T001 | 周报自动化 | 定时器 → 齿轮 → 自动产出的报表 |
| T011 | 报价计算器 | 计算器面板 + 三根滑块 |
| T019 | 私活 800/11天 | 齿轮咬合 + 钱币 + 计时环 |
| T025 | 3 个公式算成本 | 三张因子卡 × 乘法 = 结果条 |
| T027 | 判断新模型 | 料斗 → 筛网 → 一颗成品宝石 |

`strategy/make_cover.py`（旧文字版）保留作回滚用，但**不要**用它生成新封面。

#### 两条路线（2026-11-27 实测 7 篇对标封面后的结论）

实抓 7 篇真实对标封面（`data/scraped/covers/`）后确认：
**专业号的封面是 AI 生图的**（电影感光影、材质、3D 质感字），
右上角再加一条**品牌绿斜切 ribbon**。PIL 画几何图形**永远做不到质感层**。

| 路线 | 生成器 | 适用 | 前置条件 |
|---|---|---|---|
| **AI 生图（推荐）** | `strategy/make_cover3.py` | 追质感、追专业感 | `mmx auth login --api-key sk-xxx` 或 `--recommend` |
| 纯代码（兜底） | `strategy/make_cover2.py` | 批量、需要精确可控图形 | 无（已加体积光/边缘光/景深/颗粒做质感补偿） |

`make_cover3.py` 的分工（**这是关键**）：
- **AI 生图** → 主视觉：光影 / 材质 / 景深 / 叙事
- **代码** → 2.35:1 精确裁切 + 品牌 ribbon + 统一色调，保证 5 篇系列感

**不要**让 AI 直接出成品封面：比例不可控（image-01 是 16:9，微信要 2.35:1）、
5 篇会各画各的没有系列感、而且 AI 画中文字必错。

```powershell
mmx auth login --api-key sk-xxxxx      # 或 mmx auth login --recommend --region=cn
python strategy/make_cover3.py --all
```

`make_cover3.py` 未登录时会**优雅降级**（报「mmx 未登录」并保留现有封面不被覆盖）。

#### 本机生图通道状态（2026-11-27 实测）

| 通道 | 状态 | 原因 |
|---|---|---|
| `mmx` CLI (MiniMax image-01) | ✅ **可用（当前主路线）** | 2026-11-27 已 `mmx auth login --api-key`，`mmx auth status` = api-key / region=cn，额度正常 |
| `image_gen` 内置工具 | 当前会话无权限 | 工具未挂载 |
| `image_gen` CLI (gpt-image-2) | ❌ | `OPENAI_API_KEY` 未设置 |
| `autoglm-generate-image` | ❌ | token 服务 `127.0.0.1:53699` 连接被拒 |

**2026-11-27 已用 mmx image-01 实际出图并上线 5 张封面**（`strategy/covers/`）。
生图命令（`--out` 直接落盘，不要解析 base64）：

```powershell
mmx image generate --prompt "<visual 描述>" --width 1536 --height 1024 `
    --out assets\cover_ai\T001_raw.jpg --non-interactive --quiet
```

`make_cover3.py` 已封装：生图 → 裁 2.35:1 → 统一色调 → 品牌 ribbon → 存 `strategy/covers/`。

**品牌角标规范（来自实测）**：右上角**绿色斜切 ribbon**（#1A7F5A）+ 无字几何标记。
不写字 —— AI 画的中文字必错，代码画的才可控。

**回归测试**：`python tests/test_covers.py` → 4 类断言（2026-11-27 重写为对实拍鲁棒的判据）：

| 断言 | 判据 | 实测基线 | 阈值 |
|---|---|---|---|
| 尺寸 | 900×383 | 全部命中 | 精确 |
| 真实影像 | 亮度分箱 / 边缘密度 / 局部方差 | 分箱 27–31·边缘密度 0.021–0.038·局部方差 39–132 | ≥20 / ≥0.018 / ≥25 |
| 角标无文字 | 角标内白色**连通域个数 == 1** | 全部 1 个 (270px, 28×25) | ==1 |
| 品牌 ribbon | 命中品牌绿 #1A7F5A 像素 | 4120–4327 | >800 |
| 5 篇各异 | 24×10 缩略图差异像素 | — | >12/240 |

⚠️ 旧判据（「相邻像素平均差 ≥3.0」判纹理、「角标强反差跳变 ≤12」）对实拍**不成立**：
T027 是暗调低对比实拍（相邻像素差仅 2.51），角标跳变 16–19 是斜切边 + 反锯齿的正常值。
**判据必须用对实拍鲁棒的量**：纹理用边缘密度/局部方差，文字用连通域个数。
已做负向验证：纯色块 / 角标塞字 / 尺寸错 三种破坏均被正确报 FAIL。

⚠️ 素材库 URL 必须 `https://`（`http://` 会被草稿接口当外链剥掉），
代码里已自动升级，但仍要确认 `assets/figs_map.json`。

### C. 对标账号排版分析

```powershell
# 单篇
python strategy\scrape_mp.py --url "https://mp.weixin.qq.com/s/xxx" --title "样本A"
# 批量
python strategy\scrape_mp.py --batch strategy\对标样本.txt --out data\scraped\xxx.json
```

用 Playwright 直连 Chromium，**不依赖** AutoGLM 扩展 / token 服务 / LLM key。
输出量化指标：段落数、字数、均/中位段长、短段占比、图片数、段/图比、
加粗率、主色、字号、对齐。分析我们自己的文章用**同一个** `analyze()`：

```python
from strategy.scrape_mp import analyze
from wechat_mp.publish import md_to_html, resolve_figmap
a = analyze(md_to_html(resolve_figmap(md_text)))
```

### D. 复盘归因

```powershell
python wechat_mp\review.py --csv data\manual_stats.csv
```

---

## 四、已知不可用（别浪费时间）

| 能力 | 状态 | 原因 |
|---|---|---|
| `autoglm-websearch` / `-generate-image` / `-open-link` / `-search-image` / `-deepresearch` | ❌ | 依赖本地 token 服务 `http://127.0.0.1:53699/get_token`，WinError 10061 |
| `autoglm-browser-agent` | ❌ | Chrome `Secure Preferences` 里扩展 `disable_reasons=8192`（被禁用），且还需 Claude Code 凭据 |
| `freepublish` / `datacube` / `menu` | ❌ | 需账号开通对应权限，否则报 48001 |
| 发布 | ⚠️ 手动 | `draft/add` → 后台手动群发 |

**替代方案已就位**：Playwright 抓取器替代 AutoGLM，全部实测可用。

---

## 五、实测排版基线（2026-11-27，7 篇真实文章）

| 指标 | 量子位 | 机器之心 | 我们 |
|---|---|---|---|
| 正文字号 | 16px | 15–17px | 16px ✅ |
| 中位段长 | 32–46 字 | 36–81 字 | 26–35 字 ✅ |
| 短段占比 | 40–65% | 31–51% | 57–75% ✅ |
| 加粗/百字 | 0.4–0.7 | 0.0–0.2 | 0.5–0.8 ✅ |
| **段/图比** | **6.3–9.7** | 5.2–27 | **39–96** ⚠️ |

**唯一硬短板是图文比**（差 5–10 倍）。但注意：量子位/机器之心是**资讯型**，
我们是**方法论型**，图密度不能直接对齐，否则变「配图凑数」。
每张图必须承载新信息（流程图/表格图/截图/对比图）。

数据文件：`data/scraped/baseline.json`（汇总）、`qbit.json`、`jxzh.json`、`ours.json`。

---

## 六、关键文件

| 文件 | 作用 |
|---|---|
| `wechat_mp/publish.py` | md→HTML 排版系统（token 在文件顶部） |
| `wechat_mp/pipeline.py` | new/sync/publish/list/calendar 流水线 |
| `wechat_mp/client.py` | API 封装（token 缓存、错误分类） |
| `wechat_mp/review.py` | 复盘归因 |
| `strategy/scrape_mp.py` | Playwright 对标抓取器 + `analyze()` |
| `strategy/make_figs.py` / `make_cover.py` | 配图 / 封面生成 |
| `strategy/upload_figs.py` | 素材库上传（`--force --only`） |
| `strategy/preview.py` | 375px 本地预览截图 |
| `strategy/articles/*.md` | 正文源文件 |
| `strategy/对标账号分析.md` | 对标矩阵 + 排版规范 + 实施状态 |
| `tests/test_*.py` | 5 个回归测试（编码/排版/列表/配图/数字） |

---

## 七、AI 内容流水线（正文配图 + LLM 排版）

> **核心原则：LLM 决定结构，代码决定样式。**
> 绝不让 LLM 直接吐 HTML —— 微信编辑器会不可预测地剥离 CSS，
> 「模型今天吐 height、明天吐 padding」的方案不可回归。

### 7.1 命令

```powershell
# 正文配图
python strategy/make_figs_ai.py --all              # 生成 10 张 AI 正文配图
python strategy/fig_review.py --all --strict       # 质量闸门
python strategy/fig_pipeline.py --all --rounds 3   # 生成→审→不过换 seed 重来
python strategy/upload_figs.py --no-apply --force  # 上传素材库，回写 figs_map.json

# LLM 排版
python strategy/llm_layout.py --all               # 生成 data/layout/{TID}.json
python strategy/preview_layout.py --all           # 375px 手机端预览截图

# 发布
python wechat_mp/pipeline.py sync --stage S1      # 更新 5 / 新建 0
```

### 7.2 配图闸门判据

| 判据 | 阈值 | 查什么 | 类型 |
|---|---|---|---|
| TEXT_QUALITY | ≥6 | AI 乱码文字 | VLM，采样 3 次取平均 |
| RENDER_QUALITY | ≥6 | 渲染穿帮 / 畸变 | VLM |
| COMPOSITION | ≥6 | 构图（大黑边 / 裁切） | VLM |
| CARRIES_INFO | 参考 | 语义贴合度 | VLM（**不影响 ok**） |
| LUMA | mean≥95 / dark≤62% | 整张图太暗 | **像素统计（硬判据）** |

**三个必须记住的坑**：

1. **CARRIES_INFO 不能硬卡**。问「主体能认出来吗」→ 误杀抽象隐喻图；
   问「有没有出现这句话的内容」→ 误杀空白报价单（被打 0 分）。
2. **VLM 查不出暗图**。暗图没乱码也没畸变，闸门全判合格，
   放进正文缩到 320px 就糊成黑块。必须靠 LUMA 像素判据兜底。
3. **提示词的氛围词直接决定成图明暗**。`cinematic` / `dark` / `volumetric light`
   会出暗图。`make_figs_ai.py` 的 `BRIGHT_SUFFIX` 是强制亮调约束。

### 7.3 AI 图 vs 代码图

| | `assets/figs/` + `assets/shots/` | `assets/figs_ai/` |
|---|---|---|
| 生成方式 | 代码画（PIL） | 大模型生图（mmx） |
| 画什么 | 流程图 / 公式 / 界面截图 | 场景 / 状态 / 隐喻 |
| 要能读数吗 | **要**（数字公式必须对） | 不要 |

**AI 绝不能替代代码图**（数字/公式/中文必错）；代码也画不出实拍质感。

### 7.4 正文来源优先级

```
data/layout/{TID}.json  （存在 -> layout_render 渲染）
  -> articles/{TID}.html
  -> md_to_html(articles/{TID}.md)
```

没有 layout.json 就自动退回旧路径，**排版失败不会丢稿**。

### 7.5 中文引号规范化

`layout_render.cn_quotes` 把 `"..."` → `「...」`。
**必须放在 HTML escape 之前** —— escape 会把 `"` 变成 `&quot;`，之后再匹配就找不到。
`code` 块走 `_code()` 不经过 `inline()`，代码里的引号安全。

### 7.6 关键文件

| 文件 | 作用 |
|---|---|
| `wechat_mp/layout_render.py` | 14 种块型渲染器 + design token + 引号规范化 |
| `wechat_mp/layout_pipeline.py` | layout.json → HTML，figs_map 索引 |
| `strategy/make_figs_ai.py` | 10 张 AI 正文图定义 + `BRIGHT_SUFFIX` + `lift_dark` |
| `strategy/fig_review.py` | VLM 三判据 + LUMA 客观判据 |
| `strategy/fig_pipeline.py` | 生成→审→重试编排 |
| `strategy/llm_layout.py` | LLM 排版决策 |
| `strategy/preview_layout.py` | 375px 手机端预览 |
| `data/layout/{TID}.json` | LLM 排版决策产物 |
| `assets/figs_map.json` | fig_key → 微信素材库 URL（16 张） |

### 7.7 草稿箱状态模型

> ⚠️ 旧约束「草稿总数恒为 5」**已作废**（2026-11-27 那 5 篇全部群发，草稿箱已清空为 0）。

```
data/published.json    已发布清单（选题 ID -> 发布信息）
        ↑ mark-published 写入
        ↓ sync 跳过清单里的文章 → 已发布的不会被重建草稿
```

| 场景 | sync 行为 |
|---|---|
| 已发布 | 跳过，不重建草稿 |
| 未发布 + 草稿存在 | `draft_update` 原地更新 |
| 未发布 + 草稿不存在 | `draft_add` 新建 |

**后台手动群发后必须跑**：

```powershell
python wechat_mp/pipeline.py mark-published --topic TXXX
```

不做的话，草稿箱清空后下次 `sync` 会把已发过的文章重新建成草稿（容易误发）。
