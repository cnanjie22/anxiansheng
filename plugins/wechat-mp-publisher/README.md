# 公众号发文流水线 · WeChat MP Publisher

把 Markdown 变成微信里**不会散架**的文章。

---

## 这个技能解决的核心问题

微信编辑器会**静默剥离**一部分 HTML/CSS 属性：
本地 Chrome 预览一切正常，后台预览列表散架、加粗消失、图裂开。

这个技能把踩过的坑固化成 **代码 token + 回归测试**，不要凭直觉重写排版。

---

## 安装

<details open>
<summary><b>方式一：Codex 插件市场（推荐）</b></summary>

```bash
/plugin marketplace add cnanjie22/anxiansheng
/plugin install wechat-mp-publisher
```

</details>

<details>
<summary><b>方式二：手动克隆</b></summary>

```bash
git clone https://github.com/cnanjie22/anxiansheng.git
cp -r anxiansheng/plugins/wechat-mp-publisher/skills/wechat-mp-publisher ~/.codex/skills/
```

</details>

**依赖**：`pip install requests`（发布/草稿同步需要；纯排版不需要联网）

---

## 配置凭证

**方式一（推荐）· 环境变量**

```bash
export WECHAT_APPID=wx1234567890abcdef
export WECHAT_APPSECRET=your_app_secret
```

**方式二 · 凭证文件**

在 `scripts/` 下放 `公众号API.txt`（已被 `.gitignore` 排除）：

```
AppID: wx1234567890abcdef
AppSecret: your_app_secret
```

> ⚠️ 凭证绝不提交、绝不打印。

---

## 常用命令

```bash
cd skills/wechat-mp-publisher/scripts

# 列出选题
python wechat_mp/pipeline.py list

# 生成文章骨架
python wechat_mp/pipeline.py new --title "标题"

# 生成排期表
python wechat_mp/pipeline.py calendar

# 同步到草稿箱（原地更新，不会重复建草稿）
python wechat_mp/pipeline.py sync

# 登记已发布文章（sync 会跳过这些）
python wechat_mp/pipeline.py mark-published
```

---

## 微信会剥离的属性（禁止使用）

| 属性 | 后果 | 替代方案 |
| :--- | :--- | :--- |
| `<ol>/<ul>/<li>` 的 list 语义 | 序号变裸文本、每项独占一段 | `<p>` + 自绘 marker |
| inline-block 上的 `height` | badge 塌成 0 高 → 内容被挤到下一行 | 用 `padding` 撑高 |
| `text-indent` 负值 | badge 里数字被挤出可视区 | badge 内重置 `text-indent:0` |

---

## 六条铁律

1. **已发布的文章不能被重新建成草稿** —— 改内容一律走 `sync`（原地更新）。重复调 `draft/add` 会产生重复草稿。
2. **改完 md 必须重跑测试再 sync**。
3. **改标题必须重跑字节校验**（≤64 字节，中文 3 字节）。
4. **凭证绝不提交、绝不打印**。
5. **数字必须真实** —— 没数据就写「我没量」，不编。
6. **不虚构对标数据** —— 引用必须带来源 URL + 抓取日期。

---

## 目录结构

```
wechat-mp-publisher/
├── SKILL.md
├── agents/openai.yaml
└── scripts/
    ├── wechat_mp/              # 核心模块
    │   ├── client.py           # 微信 API 封装
    │   ├── publish.py          # md → 微信安全 HTML
    │   ├── layout_render.py    # 排版渲染
    │   ├── layout_pipeline.py  # 排版编排
    │   ├── fig_placement.py    # 配图插入位置计算
    │   ├── pipeline.py         # 命令行入口
    │   ├── review.py           # 复盘
    │   ├── check.py            # 回归检查
    │   ├── config.py           # 配置与凭证
    │   └── credentials.py      # 凭证解析
    ├── config/                 # 账号配置（config.json 不入库）
    ├── data/                   # 缓存与状态
    └── strategy/
        ├── articles/           # Markdown 正文
        └── covers/             # 封面图
```

---

## API 权限说明

| 接口 | 可用性 |
| :--- | :--- |
| `draft/add` `draft/update` `draft/batchget` | ✅ 基础权限即可 |
| `material/batch_upload` | ✅ 上传永久素材 |
| `freepublish` / `datacube` / `menu` | ❌ 需账号开通对应权限，否则报 48001 |

---

## License

[MIT](LICENSE)

---

## 相关

- [直播运营作战手册](../live-streaming-ops)
- [小红书视觉风格包](../xhs-school-brand-kit)
