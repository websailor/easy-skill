---
name: zhihu-collection-fetcher
description: "知乎收藏夹全量抓取：API 列表 + Playwright 正文下载 + Obsidian Vault 写入，一句话搞定。"
version: "1.0.0"
user-invocable: true
argument-hint: "收藏夹 URL 或 ID，可选：Vault 路径、--list-only"
allowed-tools: Read, Write, Edit, Bash, Glob
---

# 知乎收藏夹抓取

## 功能介绍

本 Skill 提供**知乎收藏夹全量内容抓取**能力，将你在知乎上精心整理的收藏夹一键转换为本地 Obsidian 知识库。

**核心价值：**
- 📦 **全量备份**：通过知乎官方 API 分页抓取收藏夹完整列表，不漏一条
- 🌐 **正文下载**：基于 Playwright 真实浏览器渲染，获取完整 HTML 正文（含图片）
- 📁 **Obsidian 原生格式**：自动转换为标准 Markdown + YAML frontmatter，直接放入 Vault 即用
- 🔄 **断点续传**：重复运行自动跳过已下载条目，可随时中断恢复
- 🖼 **图片本地化**：自动下载文章内图片到 `.assets/images/`，替换为本地相对路径
- 🔐 **Cookie 安全管理**：通过 Playwright persistent context 导出真实 z_c0 token，不上传第三方

**适用场景：**
- 将知乎收藏夹作为个人知识库素材，定期同步到 Obsidian
- 备份重要收藏夹内容，防止因收藏夹被删/知乎账号异常导致内容丢失
- 批量分析收藏夹内容（配合下游 LLM 处理 pipeline）
- 多收藏夹统一归档，每个收藏夹独立目录管理

**技术亮点：**
- 三级降级策略：API 列表 → Playwright 正文 → 图片 URL 回退
- 登录态复用：与 `知乎抓取.skill` 共享 `chrome_user_data`，一次登录多处生效
- Cookie 独立导出：`export_cookies.py` 从浏览器 profile 提取真实 cookie，避免硬编码
- 结构化元数据：每篇回答独立 JSON 原始备份，方便二次处理

---

## 一句话用法

```
python fetch.py <收藏夹URL或ID> [Vault路径] [--list-only]
```

**示例：**
```
python fetch.py 32063177
python fetch.py https://www.zhihu.com/collection/32063177
python fetch.py 32063177 F:\Obsidian\我的知识库
python fetch.py 32063177 --list-only   # 只抓列表，不下载正文
```

---

## 首次使用流程

### Step 1: 安装依赖

```bash
cd scripts/
pip install -r requirements.txt
playwright install chromium
```

### Step 2: 登录知乎（一次性）

```bash
python zhihu_login_save.py
```

浏览器弹出，手动扫码登录知乎。登录成功后自动保存 cookie。

> **注意**：`zhihu_login_save.py` 来自 [知乎抓取.skill](https://www.codebuddy.cn/docs/workbuddy/skills/zhihu-fetcher)。若未安装，请先安装 `知乎抓取.skill`。

### Step 3: 导出真实 Cookie

```bash
python export_cookies.py
```

这一步从浏览器 profile 提取真实 z_c0 token，保存到 `zhihu_cookies_real.json`。**每周运行一次**以保持 cookie 新鲜。

### Step 4: 抓取收藏夹

```bash
python fetch.py <收藏夹URL或ID> [Vault路径]
```

Done. 自动完成全部流程。

---

## 输出结构

```
<Vault>/
├── .assets/images/          # 本地图片（835 张等）
├── 112267656_张三.md        # 文件名: answer_id_作者名.md
├── 26849139_李四.md
└── 收藏夹_<id>_列表.json    # 元数据备份
```

**每篇文件 frontmatter 字段：**

```yaml
---
title: "文章标题"
uid: zhihu-coll-112267656
collection: "收藏夹_32063177"
author: "张三"
author_url: "https://www.zhihu.com/people/xxx"
source: "https://www.zhihu.com/collection/32063177"
采集时间: 2026-05-12
原始链接: https://www.zhihu.com/question/xxx/answer/xxx
赞同: 788
created: "2016-07-20"
tags: ["知乎收藏", "收藏夹:收藏夹_32063177", "作者:张三"]
---

# 文章标题

> 作者: [张三](https://...) | 赞同: 788 | [原文链接](https://...)
正文...
```

---

## 脚本说明

| 脚本 | 作用 |
|------|------|
| `fetch.py` | **主入口**，完整 pipeline |
| `export_cookies.py` | 从浏览器 profile 导出真实 cookie（用于 API 调用）|
| `requirements.txt` | 依赖声明 |

> `zhihu_login_save.py`（扫码登录）和 `fetch_zhihu_batch.py`（批量下载内核）来自 `知乎抓取.skill`，两个 skill 配合使用。

---

## 已知限制

1. **Cookie 有效期**：知乎 z_c0 token 通常 1-2 周过期，过期后 `fetch.py` 会报 HTTP 401，重新运行 `export_cookies.py` 即可
2. **匿名回答**：作者显示"匿名用户"，无法获取作者 URL
3. **图片 404**：知乎部分图片 URL 会过期降级，脚本会自动回退到原始 URL
4. **断点续传**：重复运行 `fetch.py` 会跳过已下载的条目（raw JSON 存在则跳过）

---

## 安全说明

- Cookie 仅用于访问用户本人的知乎账号，不会上传到任何第三方服务器
- Cookie 存储在本地 `OPENCLAW_WORKSPACE/zhihu_cookies_real.json`
- 建议定期重新导出 cookie，减少 token 泄露窗口期

---

## 触发条件

当用户提到以下任意场景时激活本技能：

- 粘贴知乎收藏夹 URL 并要求下载
- "抓取这个收藏夹"、"下载知乎收藏夹"
- "把收藏夹同步到 Obsidian"
- "知乎收藏夹备份"、"批量下载知乎收藏"

---

## Agent 执行清单

```
□ 用户提供收藏夹 URL 或 ID
□ 确认 zhihu_cookies_real.json 存在且未过期
  → 不存在或疑似过期: 先运行 export_cookies.py
□ 执行: python fetch.py <id> [vault]
□ 完成检查: 报告 .md 数量、图片数量、Vault 路径
□ 如需处理多个收藏夹: 循环调用，每次改 id
```
