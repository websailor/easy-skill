# easy-skill

WorkBuddy Skills 集合仓库，收录实用 AI Agent 技能包。

## 目前已收录

| Skill | 说明 | 状态 |
|-------|------|------|
| [zhihu-collection-fetcher](./zhihu-collection-fetcher) | 知乎收藏夹全量抓取 → Obsidian 库 | ✅ 可用 |

## 使用方法

### 方式一：SkillHub 安装（推荐）
在 WorkBuddy 的 Skill 市场搜索对应 Skill 名称，一键安装。

### 方式二：本地安装
将对应 skill 目录复制到 WorkBuddy skills 路径：
```
C:\Users\<你的用户名>\.workbuddy\skills\
```

## 开发规范

每个 skill 遵循 WorkBuddy Skill 标准结构：
```
skill-name/
├── SKILL.md              # Skill 描述与 Agent 触发清单
├── _skillhub_meta.json   # 元数据（名称/版本/作者）
├── requirements.txt      # Python 依赖（如有）
└── scripts/             # 可执行脚本
```
