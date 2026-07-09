# 运行指南

## 🚀 一键启动（推荐）

双击项目根目录的 **`启动.bat`**，自动检查 Neo4j → 启动 Flask → 打开前端页面。

## 📋 手动启动

### 前置条件
- Neo4j 数据库已启动（端口 7687）
- Python 虚拟环境 `.venv` 已配置

### 方式一：只用 standalone 前端（最简单）

```bash
# 终端 1：启动 Flask 后端
.venv\Scripts\python BackEnd\main.py

# 然后双击打开 standalone_full.html 即可
```

### 方式二：完整 Web 版（Flask + Django）

```bash
# 终端 1：Flask API 后端（端口 5000）
.venv\Scripts\python BackEnd\main.py

# 终端 2：Django Web 前端（端口 8012）
.venv\Scripts\python Online_Learning\manage.py runserver 127.0.0.1:8012
```

## 🌐 访问地址

| 入口 | 地址 |
|---|---|
| standalone 离线版 | 双击 `standalone.html`（优先调 API，断网回退本地） |
| standalone 全功能版 | 双击 `standalone_full.html`（含大纲入库） |
| Django 网页版 | http://127.0.0.1:8012/graph/ |
| Flask API 文档 | http://127.0.0.1:5000/path/plan?target_course=编译原理和技术 |

## 📡 API 端点

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/path/courses` | 所有课程列表 |
| GET | `/path/plan?target_course=XX` | 学习路径规划 |
| GET | `/path/entry_courses` | 入口课程 |
| GET | `/path/validate` | 图谱完整性检查 |
| POST | `/path/clear_cache` | 清除规划器缓存 |
| POST | `/syllabus/upload` | 上传大纲文件 |
| POST | `/syllabus/analyze` | AI 解析大纲 |
| POST | `/syllabus/import` | 大纲入库 Neo4j |

## ⚠️ 常见问题

- **页面显示"离线模式"** → Flask 后端未启动（端口 5000）
- **路径规划返回空** → Neo4j 未启动或数据未导入
- **大纲入库失败** → 检查 DeepSeek API Key 配置
