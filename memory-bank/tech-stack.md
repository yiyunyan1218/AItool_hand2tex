# HandNote2TeX 技术栈推荐

本文基于同目录下的 [design-document.md](design-document.md) 总结 HandNote2TeX 的推荐技术栈。总体原则是：**MVP 优先跑通端到端闭环，技术选择保持简单，但关键链路要足够健壮、可调试、可替换**。

---

## 1. 总体结论

最适合当前项目的技术栈是：

```text
React + Vite + TypeScript
FastAPI + Pydantic
本地文件存储 storage/
PyMuPDF + Pillow + OpenCV
SiliconFlow API + DeepSeek-OCR
Jinja2 + XeLaTeX + latexmk
ZIP 导出
pytest + Mock OCR
```

MVP 阶段不建议引入数据库、登录系统、Celery、Redis、复杂编辑器、重型 UI 框架或本地 OCR 模型。当前产品的技术难点不在用户体系或大规模并发，而在：

1. 图片/PDF 到页面图片的稳定处理；
2. OCR 原始结果的保存与结构化；
3. Markdown/LaTeX 的可控生成；
4. XeLaTeX 编译失败后的自动修复；
5. 所有中间产物可追踪、可导出、可复现。

---

## 2. 推荐架构

```text
frontend/
  React + Vite + TypeScript
  上传、预览、状态展示、结果 Tabs、文件下载

backend/
  FastAPI
  文件校验、任务目录、PDF 拆页、图像预处理
  OCR 调用、结构化、Markdown/LaTeX 生成
  latexmk 编译、自动修复、ZIP 导出

backend/storage/{job_id}/
  保存原始文件、页面图片、OCR 原始输出、结构化 JSON
  保存 faithful.md、main.tex、output.pdf、compile.log、repair_history.json、export.zip
```

建议保持前后端分离，但部署和开发都以本地单机为主。这样最贴合 MVP 的目标：演示清楚、调试方便、依赖可控。

---

## 3. 前端技术栈

| 模块 | 推荐选择 | 原因 |
|---|---|---|
| 框架 | React | 生态成熟，适合做上传、预览、Tabs、状态面板 |
| 构建工具 | Vite | 启动快，配置少，适合课程/作品集项目 |
| 语言 | TypeScript | 约束 API 返回结构，减少状态字段写错 |
| 样式 | CSS Modules 或普通 CSS | 简单、可控，MVP 不需要 Tailwind/组件库 |
| 请求 | 原生 `fetch` 封装 | 依赖少，足够处理上传、轮询、下载 |
| 状态管理 | React hooks + 少量 context | 不引入 Redux/Zustand，避免过早复杂化 |
| 代码展示 | `<pre>` + CSS，后续可换语法高亮库 | MVP 只读展示 LaTeX 和 log，不需要 Monaco |

### 前端建议

1. 使用 TypeScript 定义 `JobStatus`、`UploadResponse`、`ConvertResponse`、`OutputFile` 等类型。
2. 上传前做基础校验：文件类型、大小、是否为空。
3. 后端仍必须重复校验，前端校验只负责更早给用户反馈。
4. 转换流程建议显示明确状态：`uploaded`、`preprocessing`、`recognizing`、`generating_latex`、`compiling`、`repairing`、`completed`、`failed`。
5. 结果区使用 Tabs：识别结果、LaTeX 源码、编译日志、导出文件。

---

## 4. 后端技术栈

| 模块 | 推荐选择 | 原因 |
|---|---|---|
| Web 框架 | FastAPI | 类型友好、接口清晰、适合文件上传和任务 API |
| 数据校验 | Pydantic | 定义 job、page、block、document schema |
| 配置管理 | `python-dotenv` + Pydantic Settings | 管理 SiliconFlow API Key、模型名、路径配置 |
| 文件上传 | FastAPI `UploadFile` | 原生支持 multipart |
| HTTP 调用 | `httpx` | 支持 timeout，后续可平滑切 async/retry |
| 模板渲染 | Jinja2 | 生成 `main.tex` 稳定、可维护 |
| ZIP 导出 | Python 标准库 `zipfile` | 无额外依赖，足够可靠 |
| 日志 | Python `logging` | 输出关键步骤和失败原因 |

### 后端建议

1. 每个任务使用独立 `job_id` 目录，避免文件互相污染。
2. 每一步都写入中间文件，方便 debug 和失败后导出。
3. API 返回结构要稳定，不直接暴露本地绝对路径。
4. 所有外部调用必须有 timeout、错误摘要和可重试入口。
5. LaTeX 编译用 `subprocess.run`，设置工作目录、超时和日志捕获。

---

## 5. 文档与图像处理

| 能力 | 推荐选择 | 说明 |
|---|---|---|
| PDF 拆页 | PyMuPDF | 安装和使用都比完整 Poppler 链路更轻 |
| 图片基础处理 | Pillow | 灰度、格式转换、尺寸控制足够方便 |
| 图像增强 | OpenCV | 用于对比度、去边、旋转矫正等增强处理 |
| 文件类型判断 | 后端 MIME + 后缀双校验 | 防止伪装文件 |
| PDF 页数限制 | PyMuPDF 读取页数 | MVP 严格限制 5 页 |

MVP 图片预处理不要做得太重。建议只做：

1. 转 PNG；
2. 控制最大边长；
3. 灰度化；
4. 适度增强对比度；
5. 保存原图和 processed 图。

复杂的版面分析、公式区域检测、手动裁剪可以放到 v0.3。

---

## 6. OCR 与 LLM 调用

| 用途 | 推荐选择 |
|---|---|
| OCR 模型 | SiliconFlow `deepseek-ai/DeepSeek-OCR` |
| 修复模型 | SiliconFlow 上兼容文本/代码修复的模型，例如 DeepSeek-V3 类模型 |
| 调用方式 | OpenAI-compatible HTTP API 或 `httpx` 直接请求 |
| 本地测试 | Mock OCR provider |

### Provider 设计

建议一开始就保留 provider 抽象，但不要做复杂插件系统：

```text
ocr_provider.py
  MockOCRProvider
  SiliconFlowOCRProvider

repair_provider.py
  MockRepairProvider
  SiliconFlowRepairProvider
```

这样可以先用 Mock OCR 跑通完整闭环，再接 SiliconFlow。这个顺序比一开始接真实 OCR 更稳，因为 LaTeX 生成、编译、修复、导出这些链路不应该被 API Key 或网络问题阻塞。

---

## 7. LaTeX 生成与编译

| 模块 | 推荐选择 | 原因 |
|---|---|---|
| LaTeX 模板 | Jinja2 `.tex.j2` | 模板清晰，便于中英模板分离 |
| 编译引擎 | XeLaTeX | 对中文和中英混排更友好 |
| 编译命令 | `latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex` | 自动处理多轮编译 |
| 中文支持 | `xeCJK` | 符合设计文档要求 |
| 数学支持 | `amsmath`、`amssymb`、`mathtools` | 覆盖常见数学笔记 |

### LaTeX 生成原则

1. 普通文本必须转义 LaTeX 特殊字符。
2. 数学公式不要按普通文本转义。
3. 展示公式优先使用 `\[...\]`。
4. 多行推导优先使用 `align*`。
5. 不确定内容用红色 `TODO`。
6. 编译失败后自动修复最多 3 轮。
7. 修复只能改 LaTeX 语法，不能改数学含义。

---

## 8. 存储方案

MVP 推荐继续使用本地文件系统，不使用数据库。

```text
backend/storage/{job_id}/
  input/
  pages/
  ocr/
  outputs/
  logs/
  repair/
```

### 为什么不使用数据库

1. MVP 没有用户登录和历史任务管理。
2. 所有关键数据天然就是文件：图片、JSON、Markdown、TeX、PDF、log、zip。
3. 文件目录更利于调试和演示。
4. 后续如果要加历史任务，只需要增加 SQLite 索引，不需要推翻现有结构。

### 可选增强

如果 v0.2 需要任务列表，可加 SQLite，只保存：

```text
job_id
filename
status
created_at
updated_at
error_summary
output_paths
```

但 v0.1 不建议加。

---

## 9. 任务执行与状态管理

MVP 最简单方案：

1. `/api/upload` 创建任务目录并返回 `job_id`；
2. `/api/convert/{job_id}` 执行完整转换；
3. 每一步更新 `job_status.json`；
4. 前端轮询 `/api/jobs/{job_id}` 获取状态；
5. 失败时保留已有文件，允许导出当前结果。

不建议 v0.1 引入 Celery、Redis 或消息队列。当前限制是单文件、最多 5 页 PDF，本地单机任务足够。

如果担心 HTTP 请求超时，可以使用 FastAPI `BackgroundTasks` 或线程池启动转换任务，再由前端轮询状态。这样仍然比 Celery 简单很多。

---

## 10. 测试技术栈

| 层级 | 推荐选择 |
|---|---|
| 后端单元测试 | pytest |
| API 测试 | FastAPI TestClient |
| Mock 数据 | 固定 Mock OCR JSON |
| LaTeX 生成测试 | 快照文件或字符串断言 |
| 前端测试 | MVP 可先不引入，后续用 Vitest |

优先测试这些点：

1. 文件类型和大小校验；
2. PDF 页数限制；
3. `structured.json` schema 生成；
4. Markdown 生成；
5. LaTeX 特殊字符转义；
6. `latexmk` 编译失败时能保存 `compile.log`；
7. 修复超过 3 次会停止；
8. ZIP 包包含所有预期文件。

---

## 11. 环境与部署

### v0.1 本地开发

| 模块 | 推荐 |
|---|---|
| Python | Python 3.11+ |
| Node.js | Node.js LTS |
| LaTeX | TeX Live 或 MiKTeX，必须包含 XeLaTeX 和 latexmk |
| API Key | `backend/.env` |
| 启动方式 | 前后端分别启动 |

### v0.2 可复现部署

v0.2 再加入 Docker Compose：

```text
docker-compose.yml
backend Dockerfile
frontend Dockerfile 或静态构建
预装 TeX Live / latexmk / Python 依赖
```

Docker 不建议作为 v0.1 的第一优先级，因为 TeX Live 镜像较大，会拖慢早期开发节奏。但到 v0.2，它非常适合解决环境配置复杂的问题。

---

## 12. 不建议在 MVP 引入的技术

| 技术 | 暂不推荐原因 |
|---|---|
| 数据库 | 没有登录和历史任务，文件系统更直接 |
| Redis/Celery | 当前任务规模小，引入后调试成本上升 |
| Kubernetes | 完全超出 MVP 需要 |
| 本地 OCR 模型 | 用户机器不依赖 GPU，部署成本高 |
| Monaco Editor | MVP 只读展示 LaTeX，不做编辑器 |
| Redux | 状态不复杂，React hooks 足够 |
| 大型 UI 组件库 | 会增加样式负担，普通 CSS 更可控 |
| 多 provider 复杂插件系统 | 可以保留接口，但不必做完整插件框架 |

---

## 13. 推荐依赖清单

### 后端 `requirements.txt`

```text
fastapi
uvicorn[standard]
pydantic
pydantic-settings
python-dotenv
python-multipart
httpx
PyMuPDF
Pillow
opencv-python
Jinja2
pytest
```

`zipfile`、`subprocess`、`pathlib`、`json`、`logging` 使用 Python 标准库即可。

### 前端 `package.json`

```text
react
react-dom
typescript
vite
@vitejs/plugin-react
```

可选：

```text
lucide-react
```

如果需要更好的代码高亮，后续再加轻量语法高亮库。MVP 不必先加。

---

## 14. 推荐开发顺序

1. 搭建 React + Vite + FastAPI 项目骨架。
2. 实现上传、文件校验、任务目录和 `job_status.json`。
3. 实现 PDF 拆页和图片预处理。
4. 实现 Mock OCR，先不接真实 API。
5. 从 Mock OCR 生成 `structured.json`。
6. 生成 `faithful.md` 和 `main.tex`。
7. 调用 `latexmk` 编译 PDF，保存 `compile.log`。
8. 实现 ZIP 导出。
9. 实现前端完整展示和下载。
10. 实现自动修复服务。
11. 最后接入 SiliconFlow DeepSeek-OCR。

这个顺序能最大程度降低风险：先保证本地闭环稳定，再把外部模型接进来。

---

## 15. 最终推荐

HandNote2TeX 的最佳 MVP 技术栈不是“更全”，而是“关键链路更稳”：

```text
React + Vite + TypeScript
FastAPI + Pydantic
PyMuPDF + Pillow + OpenCV
SiliconFlow DeepSeek-OCR
Jinja2 + XeLaTeX + latexmk
本地 storage/ 文件系统
Mock Provider + pytest
```

这套方案简单、清晰、可调试，并且和设计文档中的产品边界高度一致。它能支撑 v0.1 快速跑通端到端流程，也为 v0.2 的 Docker、SQLite 任务索引、多 provider fallback 和更强交互体验留下扩展空间。
