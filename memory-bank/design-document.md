# HandNote2TeX Design Document

文件路径：`memory-bank/design-document.md`  
产品名称：**HandNote2TeX**  
中文名：**手写数学笔记结构化转换工具**  
文档版本：v0.4  
文档状态：MVP 开发确认版  
更新时间：2026-07-05  

---

## 1. 产品概述

### 1.1 一句话描述

**HandNote2TeX** 是一个基于多模态 OCR 与 LaTeX 自动编译修复流程的手写数学笔记结构化工具。用户上传手写图片或 PDF 后，系统自动识别数学笔记内容，生成忠实转写版 LaTeX 源码，并编译为可下载 PDF。

### 1.2 产品定位

HandNote2TeX 不是普通 OCR 工具，而是一个面向数学、统计、机器学习、物理等课程场景的 **多模态文档智能工具**。

它要解决的问题不是单纯“识别文字”，而是完成完整链路：

```text
手写图片 / PDF
    ↓
页面拆分与预处理
    ↓
DeepSeek-OCR 识别
    ↓
结构化 JSON
    ↓
忠实转写 Markdown
    ↓
LaTeX 源码
    ↓
XeLaTeX 编译 PDF
    ↓
编译错误自动修复
    ↓
多格式导出
```

### 1.3 核心价值

1. 将手写笔记转为可编辑文本；
2. 将数学公式转为 LaTeX；
3. 将图片或 PDF 转为结构化 JSON；
4. 自动生成学术风格 LaTeX 源码；
5. 自动编译为 PDF；
6. 编译失败时自动读取 log 并修复；
7. 保存中间文件，方便 debug 和后续迭代；
8. 支持未来扩展增强整理版、逐块编辑器、多模型 provider 等功能。

---

## 2. 背景与问题

### 2.1 用户背景

数学、统计、计算机、物理、机器学习等课程中，学生经常使用手写方式记录课堂笔记、公式推导和习题解答。手写方式灵活快速，但后续整理、复习和分享成本很高。

### 2.2 现有痛点

1. **手写笔记不便检索**  
   手写内容无法像电子文档一样搜索、复制和重组。

2. **数学公式转 LaTeX 成本高**  
   数学笔记中公式密集，手动输入 LaTeX 很慢，且容易出错。

3. **普通 OCR 不擅长数学结构**  
   普通 OCR 对上下标、分式、积分、矩阵、多行推导等结构识别较弱。

4. **直接让大模型生成 LaTeX 不稳定**  
   大模型可以理解图像内容，但直接输出完整 LaTeX 时，经常出现无法编译的问题。

5. **缺少端到端闭环工具**  
   现有工具多停留在 OCR 或公式识别层，没有把“识别、结构化、排版、编译、修复、导出”串成完整工作流。

### 2.3 产品机会

本项目希望通过 **DeepSeek-OCR + 结构化中间表示 + LaTeX 模板 + 自动编译修复 Agent** 的方式，构建一个可用于真实学习场景的端到端工具。

---

## 3. 目标用户

### 3.1 核心用户

1. 数学、统计、计算机、物理等专业学生；
2. 经常使用 LaTeX 写作业、报告或课程笔记的用户；
3. 需要将课堂手写笔记整理为电子版的学生；
4. 需要将扫描版笔记或手写 PDF 转为可编辑文档的用户；
5. 教师、助教或课程资料整理者。

### 3.2 典型使用场景

#### 场景一：课堂笔记电子化

用户拍摄一页或多页手写课堂笔记，上传到系统后，自动得到 LaTeX 源码和 PDF。

#### 场景二：数学推导转 LaTeX

用户将手写公式推导上传，系统识别多行公式，转为 `align*` 等 LaTeX 环境。

#### 场景三：复习资料整理

用户将考试复习手写笔记扫描为 PDF，系统生成忠实转写版 PDF，方便打印、分享和归档。

#### 场景四：作业草稿转电子版

用户先手写数学作业，再通过系统转为 LaTeX 初稿，后续人工微调后提交。

---

## 4. 已确认产品与技术决策

| 决策项 | 最终方案 |
|---|---|
| 产品名称 | HandNote2TeX |
| 中文名 | 手写数学笔记结构化转换工具 |
| OCR 模型 | `deepseek-ai/DeepSeek-OCR` |
| 模型调用方式 | 通过 SiliconFlow API 调用 |
| 本地 GPU | 不依赖本地 GPU |
| 用户电脑 GPU 情况 | Intel Iris Xe Graphics |
| 本地部署 OCR | MVP 不做 |
| 输入格式 | 图片、PDF |
| PDF 页数上限 | MVP 限制为 5 页 |
| 文件大小上限 | MVP 限制为 20MB |
| PDF 处理方式 | 后端先拆页为图片，再逐页识别 |
| 输出模式 | MVP 第一版只做忠实转写 |
| 增强整理版 | 放到后续版本 |
| 语言策略 | 根据手写笔记自动判断语言 |
| 中英混合默认模板 | 中文模板 |
| LaTeX 编译方式 | 统一使用 XeLaTeX |
| 编译命令 | `latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex` |
| 编译失败处理 | 自动修复 |
| 自动修复次数 | 最多连续修复 3 次 |
| 修复失败策略 | 停止自动修复，等待用户确认 |
| 不确定识别内容 | 使用红色 `TODO` 标记 |
| 前端框架 | React + Vite |
| 后端框架 | FastAPI |
| 数据存储 | 本地 `storage/` 文件夹 |
| 数据库 | MVP 不使用数据库 |
| API Key 管理 | 使用 `.env` 文件 |
| 前端编辑器 | MVP 不做逐块编辑器 |
| 右侧结果区 | Tab 切换 |
| Docker | v0.1 不强制，v0.2 加入一键启动 |

---

## 5. 产品目标

### 5.1 MVP 目标

MVP 版本要完成一个可演示、可运行、可复现的端到端闭环：

```text
上传图片或 PDF
    ↓
PDF 拆页
    ↓
图片预处理
    ↓
调用 SiliconFlow DeepSeek-OCR
    ↓
保存 OCR 原始结果
    ↓
整理为结构化 JSON
    ↓
生成忠实转写 Markdown
    ↓
生成 LaTeX 源码
    ↓
XeLaTeX 编译 PDF
    ↓
失败时自动修复，最多 3 轮
    ↓
导出所有结果文件
```

### 5.2 MVP 必须实现

1. 支持上传单张图片；
2. 支持上传 PDF；
3. PDF 最多 5 页；
4. 单个文件最大 20MB；
5. PDF 自动拆页；
6. 页面图片基础预处理；
7. 逐页调用 SiliconFlow DeepSeek-OCR；
8. 保存 `ocr_raw.json`；
9. 生成 `structured.json`；
10. 生成 `faithful.md`；
11. 生成 `main.tex`；
12. 使用 XeLaTeX 编译 `output.pdf`；
13. 编译失败后自动修复，最多 3 次；
14. 保存 `compile.log`；
15. 保存 `repair_history.json`；
16. 生成 `export.zip`；
17. 前端展示页面预览、识别结果、LaTeX 源码、编译日志和导出文件；
18. 提供一键转换按钮；
19. 保留调试按钮：识别、生成 LaTeX、编译、修复、导出。

### 5.3 MVP 不做

1. 不做增强解释版；
2. 不主动补充笔记中没有的知识；
3. 不做逐块编辑器；
4. 不做用户登录；
5. 不做数据库；
6. 不做历史文档管理；
7. 不做 DOCX 导出；
8. 不做 Overleaf 同步；
9. 不做复杂图形语义重绘；
10. 不做复杂表格完全还原；
11. 不做大规模批量 PDF 处理；
12. 不做移动端 App。

---

## 6. 核心功能需求

## 6.1 文件上传

### 6.1.1 功能描述

用户可以上传一个图片文件或一个 PDF 文件。系统根据文件类型进入不同处理流程。

### 6.1.2 支持格式

图片格式：

```text
png
jpg
jpeg
webp
```

文档格式：

```text
pdf
```

### 6.1.3 上传限制

1. 单次只允许上传 1 个文件；
2. 单个文件最大 20MB；
3. PDF 最多 5 页；
4. 超过限制时，前端和后端都需要提示错误；
5. 不允许空文件；
6. 不允许不支持的文件类型。

### 6.1.4 处理逻辑

1. 用户选择文件；
2. 前端做基础校验；
3. 前端上传到后端；
4. 后端生成 `job_id`；
5. 后端创建任务目录；
6. 后端保存原始文件；
7. 后端返回任务基本信息。

### 6.1.5 任务目录示例

```text
backend/storage/{job_id}/
├── input/
│   └── original.pdf
├── pages/
├── ocr/
├── outputs/
├── logs/
└── repair/
```

---

## 6.2 PDF 拆页与图片预处理

### 6.2.1 功能描述

如果用户上传 PDF，系统需要先将 PDF 拆分为逐页图片，再对每页图片进行预处理。

### 6.2.2 PDF 拆页规则

1. PDF 页数不能超过 5 页；
2. 每页转换为 PNG；
3. 建议使用 200–300 DPI；
4. 每页图片保存到 `pages/` 目录；
5. 每页生成独立 `page_id`。

### 6.2.3 图片预处理

MVP 做基础预处理即可：

1. 灰度化；
2. 自动旋转矫正；
3. 提高对比度；
4. 去除多余边缘；
5. 控制图片大小，避免 API 输入过大；
6. 保存预处理图片。

### 6.2.4 推荐实现

PDF 转图片：

```text
PyMuPDF
```

图片处理：

```text
Pillow
OpenCV
```

### 6.2.5 输出文件

```text
backend/storage/{job_id}/pages/page_001.png
backend/storage/{job_id}/pages/page_001_processed.png
backend/storage/{job_id}/pages/page_002.png
backend/storage/{job_id}/pages/page_002_processed.png
```

---

## 6.3 DeepSeek-OCR 识别

### 6.3.1 功能描述

系统通过 SiliconFlow API 调用 `deepseek-ai/DeepSeek-OCR`，对每页图片进行识别。

### 6.3.2 调用方式

1. API Key 存在 `backend/.env`；
2. 后端读取环境变量；
3. 图片可以通过 base64 或本地临时可访问路径传给模型；
4. 每页单独调用；
5. 所有原始输出都保存。

### 6.3.3 `.env.example`

```env
SILICONFLOW_API_KEY=your_siliconflow_api_key_here
SILICONFLOW_BASE_URL=https://api.siliconflow.cn/v1
SILICONFLOW_OCR_MODEL=deepseek-ai/DeepSeek-OCR
SILICONFLOW_REPAIR_MODEL=deepseek-ai/DeepSeek-V3
```

具体模型 ID 以 SiliconFlow 平台实际可用模型名称为准。

### 6.3.4 识别目标

OCR 结果需要尽量包含：

1. 普通文本；
2. 中文或英文文字；
3. 行内公式；
4. 展示公式；
5. 多行推导；
6. 标题；
7. 小标题；
8. 编号；
9. 简单列表；
10. 简单表格；
11. 不确定识别内容；
12. 页面语言判断。

### 6.3.5 OCR Prompt 原则

OCR prompt 应明确要求模型：

1. 忠实转写；
2. 不主动补充原图中没有的内容；
3. 数学公式尽量用 LaTeX；
4. 保留页面顺序；
5. 保留推导步骤；
6. 对不确定内容做标记；
7. 不解释、不扩写；
8. 输出结构化结果或接近结构化的 Markdown。

### 6.3.6 原始输出保存

每页 OCR 原始结果保存为：

```text
backend/storage/{job_id}/ocr/page_001_raw.json
backend/storage/{job_id}/ocr/page_002_raw.json
```

聚合结果保存为：

```text
backend/storage/{job_id}/ocr_raw.json
```

---

## 6.4 结构化 JSON 生成

### 6.4.1 功能描述

系统将 OCR 原始结果整理为统一的 `structured.json`，作为后续 Markdown、LaTeX、PDF 生成的中间层。

### 6.4.2 为什么需要结构化 JSON

不要让模型直接生成最终 LaTeX。原因是：

1. 直接生成 LaTeX 不稳定；
2. 难以定位错误；
3. 难以做多模板导出；
4. 难以后续加逐块编辑；
5. 难以保存不确定项；
6. 难以区分文字、公式和推导步骤。

### 6.4.3 Document Schema

```json
{
  "document_id": "doc_001",
  "job_id": "job_001",
  "title": "Untitled Notes",
  "language": "zh",
  "mode": "faithful",
  "pages": [],
  "uncertain_items": [],
  "metadata": {
    "source_type": "pdf",
    "page_count": 3,
    "created_at": "2026-07-05T00:00:00"
  }
}
```

### 6.4.4 Page Schema

```json
{
  "page_id": "page_001",
  "page_number": 1,
  "original_image_path": "storage/job_001/pages/page_001.png",
  "processed_image_path": "storage/job_001/pages/page_001_processed.png",
  "blocks": []
}
```

### 6.4.5 Block Schema

```json
{
  "block_id": "block_001",
  "type": "display_math",
  "content": "",
  "latex": "\\frac{\\alpha_0}{\\alpha_1}=\\frac{\\pi_0}{\\pi_1}\\cdot\\frac{m_0(x)}{m_1(x)}",
  "confidence": null,
  "uncertain": false,
  "bbox": null
}
```

### 6.4.6 Block 类型

MVP 支持：

```text
heading
paragraph
inline_math
display_math
derivation_step
list
table_simple
unknown
```

### 6.4.7 不确定项 Schema

```json
{
  "page_number": 1,
  "block_id": "block_003",
  "issue": "unclear symbol",
  "candidates": ["\\alpha", "a"],
  "raw_text": "unclear original text"
}
```

---

## 6.5 语言自动判断

### 6.5.1 功能描述

系统根据 OCR 结果自动判断笔记主要语言，并选择合适模板。

### 6.5.2 支持语言

1. 中文；
2. 英文；
3. 中英混合。

### 6.5.3 判断策略

1. 统计中文字符数量；
2. 统计英文字符数量；
3. 如果中文占比较高，使用中文模板；
4. 如果英文占比较高，使用英文模板；
5. 如果中英混合且无法明确判断，默认使用中文模板。

### 6.5.4 模板策略

| 内容语言 | 模板 |
|---|---|
| 中文 | 中文 XeLaTeX 模板 |
| 英文 | 英文 XeLaTeX 模板 |
| 中英混合 | 中文 XeLaTeX 模板 |

---

## 6.6 忠实转写 Markdown 生成

### 6.6.1 功能描述

系统根据 `structured.json` 生成 `faithful.md`。

### 6.6.2 忠实转写原则

1. 保留原笔记内容顺序；
2. 保留标题、段落、公式和推导步骤；
3. 不主动补充解释；
4. 不主动修正数学逻辑；
5. 不改变公式含义；
6. 对不确定内容用 `TODO` 标记；
7. 不做增强整理；
8. 不添加课外知识。

### 6.6.3 Markdown 示例

```markdown
# 贝叶斯假设检验

考虑两个假设 $H_0$ 和 $H_1$。

$$
\frac{\alpha_0}{\alpha_1}
=
\frac{\pi_0}{\pi_1}
\cdot
\frac{m_0(x)}{m_1(x)}
$$

> TODO: page 1 block 3 has unclear symbol, maybe $\alpha$ or $a$.
```

---

## 6.7 LaTeX 生成

### 6.7.1 功能描述

系统根据 `structured.json` 生成完整 `main.tex`。

### 6.7.2 编译方式

MVP 统一使用 XeLaTeX，因此中文、英文、中英混合内容都使用：

```bash
latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
```

### 6.7.3 模板文件

```text
backend/templates/zh_notes.tex.j2
backend/templates/en_notes.tex.j2
```

### 6.7.4 中文模板基础包

```latex
\documentclass[11pt]{article}

\usepackage{amsmath}
\usepackage{amssymb}
\usepackage{amsthm}
\usepackage{mathtools}
\usepackage{geometry}
\usepackage{hyperref}
\usepackage{xcolor}
\usepackage{xeCJK}

\geometry{margin=1in}
```

### 6.7.5 英文模板基础包

```latex
\documentclass[11pt]{article}

\usepackage{amsmath}
\usepackage{amssymb}
\usepackage{amsthm}
\usepackage{mathtools}
\usepackage{geometry}
\usepackage{hyperref}
\usepackage{xcolor}

\geometry{margin=1in}
```

### 6.7.6 LaTeX 生成规则

1. 普通文本必须转义 LaTeX 特殊字符；
2. 数学公式不做普通文本转义；
3. 展示公式默认使用 `\[...\]`；
4. 多行推导默认使用 `align*`；
5. 标题使用 `\section*{}` 或 `\subsection*{}`；
6. 不确定内容使用红色 `TODO`；
7. 不删除原始内容；
8. 优先保证文档可编译。

### 6.7.7 不确定项 LaTeX 示例

```latex
\textcolor{red}{TODO: unclear symbol, maybe $\alpha$ or $a$.}
```

---

## 6.8 LaTeX 编译

### 6.8.1 功能描述

后端调用本地 LaTeX 编译器，将 `main.tex` 编译为 `output.pdf`。

### 6.8.2 编译命令

```bash
latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
```

### 6.8.3 输入文件

```text
backend/storage/{job_id}/outputs/main.tex
```

### 6.8.4 输出文件

```text
backend/storage/{job_id}/outputs/output.pdf
backend/storage/{job_id}/logs/compile.log
```

### 6.8.5 编译状态

系统需要返回：

1. `success`：是否成功；
2. `pdf_path`：PDF 路径；
3. `log_path`：日志路径；
4. `error_summary`：错误摘要；
5. `duration`：编译耗时；
6. `repair_rounds`：修复轮数。

---

## 6.9 编译错误自动修复

### 6.9.1 功能描述

当 LaTeX 编译失败时，系统自动读取 `compile.log`，调用 LLM 修复 LaTeX，最多连续修复 3 次。

### 6.9.2 修复流程

```text
第一次编译失败
    ↓
读取 compile.log
    ↓
提取错误摘要
    ↓
调用修复模型
    ↓
生成最小修改后的 main.tex
    ↓
重新编译
    ↓
如果仍失败，继续修复
    ↓
最多 3 次
    ↓
仍失败则停止，等待用户确认
```

### 6.9.3 修复模型

MVP 通过 SiliconFlow 调用文本模型进行修复。默认环境变量：

```env
SILICONFLOW_REPAIR_MODEL=deepseek-ai/DeepSeek-V3
```

具体模型可以替换为 SiliconFlow 上可用且适合代码修复的模型。

### 6.9.4 修复原则

自动修复只能处理：

1. LaTeX 语法错误；
2. 缺失花括号；
3. 数学环境未闭合；
4. 特殊字符未转义；
5. 缺少宏包；
6. 中文编译环境错误；
7. `align*` 环境格式错误；
8. 未定义命令；
9. 表格列数不一致等编译问题。

自动修复不能：

1. 删除原始识别内容；
2. 改写数学推导；
3. 改变数学含义；
4. 添加额外解释；
5. 把忠实转写版改成增强整理版；
6. 为了编译成功而大段省略内容。

### 6.9.5 修复历史保存

保存文件：

```text
backend/storage/{job_id}/repair/repair_history.json
```

示例结构：

```json
{
  "job_id": "job_001",
  "attempts": [
    {
      "round": 1,
      "success": false,
      "error_summary": "Missing $ inserted.",
      "model": "deepseek-ai/DeepSeek-V3",
      "changed_files": ["main.tex"]
    }
  ],
  "final_status": "failed_after_3_attempts"
}
```

---

## 6.10 导出 ZIP

### 6.10.1 功能描述

系统将当前任务所有关键结果打包为 `export.zip`。

### 6.10.2 导出内容

```text
ocr_raw.json
structured.json
faithful.md
main.tex
output.pdf
compile.log
repair_history.json
```

如果 PDF 编译失败，仍然允许导出已有文件。

### 6.10.3 导出路径

```text
backend/storage/{job_id}/outputs/export.zip
```

---

## 7. 用户使用路径

## 7.1 主路径：一键转换

```text
用户进入首页
    ↓
上传图片或 PDF
    ↓
系统校验文件大小和页数
    ↓
用户点击“开始转换”
    ↓
系统自动完成：
    - PDF 拆页
    - 图片预处理
    - OCR 识别
    - 结构化 JSON
    - Markdown 生成
    - LaTeX 生成
    - PDF 编译
    - 自动修复
    - ZIP 导出
    ↓
用户查看结果
    ↓
用户下载 PDF / LaTeX / ZIP
```

## 7.2 调试路径

MVP 需要保留单独调试按钮，方便开发和展示：

```text
上传文件
    ↓
点击“识别”
    ↓
点击“生成 LaTeX”
    ↓
点击“编译”
    ↓
如果失败，点击“修复”
    ↓
点击“导出”
```

虽然主流程是一键转换，但调试按钮可以帮助定位问题。

---

## 8. 前端需求

## 8.1 技术栈

```text
React
Vite
TypeScript
普通 CSS 或 CSS Modules
```

### 8.2 页面布局

```text
顶部：产品名称 + 上传入口 + 当前任务状态

左侧：页面缩略图列表

中间：当前页图片 / PDF 页面预览

右侧：Tab 结果区

底部：主操作按钮 + 编译状态 + 导出入口
```

## 8.3 主要组件

```text
UploadPanel.tsx
PagePreview.tsx
ResultTabs.tsx
CompileLog.tsx
ExportPanel.tsx
StatusBadge.tsx
```

## 8.4 右侧 Tab

右侧结果区使用 Tab 切换。

```text
Tab 1：识别结果
Tab 2：LaTeX 源码
Tab 3：编译日志
Tab 4：导出文件
```

### Tab 1：识别结果

展示：

1. OCR 后的忠实转写内容；
2. 页面顺序；
3. 文本；
4. 公式；
5. 不确定项。

### Tab 2：LaTeX 源码

展示：

1. `main.tex` 内容；
2. MVP 阶段只读展示；
3. 后续版本可支持编辑。

### Tab 3：编译日志

展示：

1. 编译成功 / 失败；
2. 错误摘要；
3. 自动修复轮次；
4. 当前修复状态；
5. 最终失败原因。

### Tab 4：导出文件

展示下载按钮：

1. 下载 `.tex`；
2. 下载 `.pdf`；
3. 下载 `.json`；
4. 下载 `.md`；
5. 下载 `.log`；
6. 下载 `.zip`。

## 8.5 主按钮

主按钮名称：

```text
开始转换
```

点击后自动执行完整流程。

## 8.6 调试按钮

保留以下调试按钮：

```text
识别
生成 LaTeX
编译 PDF
自动修复
导出 ZIP
```

## 8.7 状态展示

需要展示任务状态：

```text
uploaded
preprocessing
recognizing
structuring
generating_latex
compiling
repairing
exporting
completed
failed
```

---

## 9. 后端需求

## 9.1 技术栈

```text
FastAPI
Pydantic
Python-dotenv
PyMuPDF
Pillow
OpenCV
Jinja2
Requests 或 OpenAI-compatible SDK
latexmk
zipfile
```

## 9.2 后端目录结构

```text
backend/
├── main.py
├── requirements.txt
├── .env.example
├── api/
│   ├── upload.py
│   ├── convert.py
│   ├── recognize.py
│   ├── latex.py
│   ├── compile.py
│   ├── repair.py
│   └── export.py
├── services/
│   ├── pdf_service.py
│   ├── image_service.py
│   ├── siliconflow_service.py
│   ├── structure_service.py
│   ├── language_service.py
│   ├── markdown_service.py
│   ├── latex_service.py
│   ├── compile_service.py
│   ├── repair_service.py
│   └── export_service.py
├── schemas/
│   ├── job.py
│   ├── page.py
│   ├── block.py
│   └── document.py
├── templates/
│   ├── zh_notes.tex.j2
│   └── en_notes.tex.j2
└── storage/
```

## 9.3 API 设计

### 9.3.1 上传文件

```http
POST /api/upload
```

请求：

```text
multipart/form-data
file: image/pdf
```

返回：

```json
{
  "job_id": "job_001",
  "input_type": "pdf",
  "page_count": 3,
  "status": "uploaded"
}
```

### 9.3.2 一键转换

```http
POST /api/convert/{job_id}
```

功能：

1. 预处理；
2. OCR；
3. 结构化；
4. Markdown；
5. LaTeX；
6. 编译；
7. 自动修复；
8. 导出。

返回：

```json
{
  "job_id": "job_001",
  "status": "completed",
  "success": true,
  "outputs": {
    "pdf": "/api/files/job_001/output.pdf",
    "tex": "/api/files/job_001/main.tex",
    "zip": "/api/files/job_001/export.zip"
  }
}
```

### 9.3.3 单独识别

```http
POST /api/recognize/{job_id}
```

返回：

```json
{
  "job_id": "job_001",
  "status": "recognized",
  "ocr_raw_path": "storage/job_001/ocr_raw.json",
  "structured_path": "storage/job_001/structured.json"
}
```

### 9.3.4 生成 LaTeX

```http
POST /api/latex/{job_id}
```

返回：

```json
{
  "job_id": "job_001",
  "tex_path": "storage/job_001/outputs/main.tex",
  "markdown_path": "storage/job_001/outputs/faithful.md"
}
```

### 9.3.5 编译 PDF

```http
POST /api/compile/{job_id}
```

返回：

```json
{
  "job_id": "job_001",
  "success": true,
  "pdf_path": "storage/job_001/outputs/output.pdf",
  "log_path": "storage/job_001/logs/compile.log"
}
```

### 9.3.6 自动修复

```http
POST /api/repair/{job_id}
```

返回：

```json
{
  "job_id": "job_001",
  "success": true,
  "repair_rounds": 1,
  "final_compile_success": true
}
```

### 9.3.7 导出 ZIP

```http
GET /api/export/{job_id}
```

返回：

```json
{
  "job_id": "job_001",
  "zip_path": "storage/job_001/outputs/export.zip"
}
```

### 9.3.8 获取文件

```http
GET /api/files/{job_id}/{filename}
```

用于下载 PDF、LaTeX、Markdown、JSON、ZIP 等结果文件。

---

## 10. 数据与文件存储

## 10.1 存储策略

MVP 不使用数据库，所有数据保存在本地文件夹：

```text
backend/storage/{job_id}/
```

## 10.2 任务目录结构

```text
backend/storage/{job_id}/
├── input/
│   └── original.pdf
├── pages/
│   ├── page_001.png
│   ├── page_001_processed.png
│   ├── page_002.png
│   └── page_002_processed.png
├── ocr/
│   ├── page_001_raw.json
│   └── page_002_raw.json
├── outputs/
│   ├── ocr_raw.json
│   ├── structured.json
│   ├── faithful.md
│   ├── main.tex
│   ├── output.pdf
│   └── export.zip
├── logs/
│   └── compile.log
└── repair/
    └── repair_history.json
```

## 10.3 文件保留策略

MVP 阶段默认保留所有任务文件。后续版本可以加入：

1. 自动清理 24 小时前任务；
2. 用户手动删除任务；
3. 历史任务列表；
4. 数据库索引。

---

## 11. 错误处理

## 11.1 上传错误

可能错误：

1. 文件为空；
2. 文件格式不支持；
3. 文件超过 20MB；
4. PDF 超过 5 页；
5. 文件损坏。

处理方式：

1. 前端显示明确错误；
2. 后端返回错误码和错误信息；
3. 不创建无效任务。

## 11.2 OCR 错误

可能错误：

1. SiliconFlow API Key 缺失；
2. API 调用失败；
3. 模型返回空结果；
4. 单页识别超时；
5. 网络错误。

处理方式：

1. 保存失败页码；
2. 允许重试；
3. 返回错误摘要；
4. 不直接丢弃已完成页面。

## 11.3 LaTeX 生成错误

可能错误：

1. OCR 输出结构不完整；
2. 数学公式格式异常；
3. 文本转义失败；
4. 模板渲染失败。

处理方式：

1. 使用 fallback 模板；
2. 对异常 block 标记 `unknown`；
3. 生成红色 TODO；
4. 尽量保证 `main.tex` 生成成功。

## 11.4 编译错误

处理方式：

1. 保存 `compile.log`；
2. 提取错误摘要；
3. 自动修复最多 3 次；
4. 失败后停止；
5. 前端展示失败原因；
6. 允许用户导出当前文件。

---

## 12. 成功指标

### 12.1 MVP 功能成功标准

1. 用户可以上传图片；
2. 用户可以上传 5 页以内 PDF；
3. 系统可以将 PDF 拆页；
4. 系统可以逐页调用 DeepSeek-OCR；
5. 系统可以保存 OCR 原始输出；
6. 系统可以生成结构化 JSON；
7. 系统可以生成忠实转写 Markdown；
8. 系统可以生成 LaTeX；
9. 系统可以编译 PDF；
10. 系统可以自动修复编译错误；
11. 系统可以导出 ZIP；
12. 前端可以展示关键结果。

### 12.2 建议量化指标

| 指标 | MVP 目标 |
|---|---|
| PDF 页数 | 稳定支持 5 页 |
| 文件大小 | 稳定支持 20MB |
| 单页识别时间 | 60 秒以内 |
| 简单笔记首次编译成功率 | ≥ 70% |
| 自动修复后编译成功率 | ≥ 85% |
| ZIP 导出成功率 | ≥ 95% |
| 端到端流程 | 一键完成 |
| 用户手动操作 | 上传后 1 次点击启动主流程 |

---

## 13. 风险与应对

## 13.1 手写公式识别不准

风险：

复杂手写公式、潦草符号、矩阵、积分、上下标可能被识别错误。

应对：

1. 保存 OCR 原始结果；
2. 不确定内容用红色 TODO；
3. 前端展示识别结果；
4. 后续加入局部重新识别；
5. 后续加入备用 OCR provider。

## 13.2 PDF 质量差

风险：

用户上传拍照 PDF、倾斜扫描件、低清晰度页面。

应对：

1. 做基础图像预处理；
2. 提示用户上传清晰文件；
3. 对失败页码进行提示；
4. 后续加入手动裁剪功能。

## 13.3 LaTeX 编译失败

风险：

模型输出的公式或文本可能包含非法 LaTeX。

应对：

1. 模板化生成；
2. 文本和数学公式分离；
3. 特殊字符自动转义；
4. 自动读取 log 修复；
5. 最多修复 3 轮；
6. 失败后保留文件供用户下载。

## 13.4 API 成本与限流

风险：

PDF 多页会产生多次模型调用，可能带来成本或限流问题。

应对：

1. MVP 限制 PDF 最多 5 页；
2. 限制文件大小 20MB；
3. 页面低并发处理；
4. 失败重试；
5. 后续加入缓存机制。

## 13.5 环境配置复杂

风险：

LaTeX 编译环境安装复杂，尤其是 TeX Live 和 XeLaTeX。

应对：

1. v0.1 先在本地跑通；
2. README 写清楚环境依赖；
3. v0.2 加入 Docker 一键启动；
4. Docker 中预装 TeX Live、latexmk、Python 依赖。

---

## 14. 版本规划

## 14.1 v0.1 — 端到端 MVP

目标：完成从上传到 PDF 导出的完整闭环。

功能：

1. 图片 / PDF 上传；
2. PDF 最多 5 页；
3. 文件最大 20MB；
4. PDF 拆页；
5. 图片预处理；
6. SiliconFlow DeepSeek-OCR 调用；
7. OCR 原始结果保存；
8. 结构化 JSON；
9. 忠实转写 Markdown；
10. LaTeX 生成；
11. XeLaTeX 编译；
12. 自动修复最多 3 次；
13. ZIP 导出；
14. React + Vite 前端；
15. FastAPI 后端；
16. 本地文件存储。

## 14.2 v0.2 — 可用型版本

目标：提升稳定性和复现能力。

功能：

1. Docker 一键启动；
2. 更清晰的错误提示；
3. 修复历史可视化；
4. OCR 重试机制；
5. 识别结果更美观展示；
6. 增强整理版初步支持；
7. 中英模板优化；
8. 更完整的 README 和 demo 数据。

## 14.3 v0.3 — 体验增强版本

目标：提升人工校对和交互体验。

功能：

1. 简单 LaTeX 编辑；
2. 局部重新识别；
3. 不确定项高亮；
4. 页面区域裁剪；
5. 多模板选择；
6. 右侧实时预览；
7. 测试样例集；
8. 识别质量评估。

## 14.4 v1.0 — 完整产品版本

目标：形成完整作品集项目。

功能：

1. 完整 Web 工作台；
2. 多 provider fallback；
3. 支持更多页 PDF；
4. 忠实版与增强版双版本导出；
5. 稳定的 LaTeX 修复 Agent；
6. 用户可编辑结构化 blocks；
7. 项目演示视频；
8. 完整技术报告；
9. 可部署 demo；
10. 面向 AI 产品经理/工程岗位的项目包装。

---

## 15. 推荐开发顺序

### Step 1：项目骨架

1. 创建 React + Vite 前端；
2. 创建 FastAPI 后端；
3. 建立目录结构；
4. 配置 `.env.example`；
5. 配置 CORS；
6. 写 README 初版。

### Step 2：上传与文件存储

1. 实现 `/api/upload`；
2. 保存原始文件；
3. 生成 `job_id`；
4. 校验文件类型、大小和 PDF 页数；
5. 返回任务信息。

### Step 3：PDF 拆页与预处理

1. 使用 PyMuPDF 拆页；
2. 保存每页 PNG；
3. 图片基础预处理；
4. 前端显示页面缩略图。

### Step 4：Mock OCR

1. 不急着接 SiliconFlow；
2. 先用 mock OCR 结果；
3. 跑通结构化、LaTeX、编译、导出流程。

### Step 5：LaTeX 生成与编译

1. 实现 Jinja2 模板；
2. 生成 `main.tex`；
3. 调用 `latexmk`；
4. 保存 `compile.log`；
5. 返回编译状态。

### Step 6：自动修复

1. 编译失败后读取 log；
2. 调用修复模型；
3. 修改 `main.tex`；
4. 重新编译；
5. 保存 `repair_history.json`。

### Step 7：接入 SiliconFlow

1. 实现 `siliconflow_service.py`；
2. 调用 DeepSeek-OCR；
3. 保存 OCR 原始输出；
4. 替换 mock OCR。

### Step 8：前端完善

1. 一键转换按钮；
2. 调试按钮；
3. Tab 展示；
4. 下载按钮；
5. 状态展示；
6. 错误提示。

---

## 16. Codex 开发提示词

### 16.1 第一轮提示词：生成项目骨架

```text
Create a full-stack MVP project named HandNote2TeX.

Use React + Vite for the frontend and FastAPI for the backend.

The product converts handwritten math notes from images or PDFs into faithful LaTeX source and a compilable PDF.

MVP requirements:
1. Support uploading one image or one PDF.
2. PDF limit: maximum 5 pages.
3. File size limit: 20MB.
4. Convert PDF pages into images.
5. Store all job files under backend/storage/{job_id}/.
6. Use SiliconFlow API to call deepseek-ai/DeepSeek-OCR.
7. Store API keys in backend/.env.
8. Save OCR raw output as ocr_raw.json.
9. Convert OCR output into structured.json.
10. Generate faithful.md.
11. Generate main.tex using Jinja2 templates.
12. Use XeLaTeX through latexmk:
   latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
13. If compilation fails, automatically repair LaTeX using an LLM provider, up to 3 attempts.
14. Save compile.log and repair_history.json.
15. Export all output files as export.zip.
16. Frontend should have:
   - upload panel
   - page preview
   - one-click "Start Conversion" button
   - debug buttons for recognize / generate LaTeX / compile / repair / export
   - right-side tabs: Recognition Result, LaTeX Source, Compile Log, Export Files

Do not implement user login, database, block editor, enhanced explanation mode, DOCX export, or Overleaf sync.

Generate a clean project structure, minimal working code, environment examples, and README setup instructions.
```

### 16.2 第二轮提示词：先做 Mock 流程

```text
Before integrating SiliconFlow, implement a mock OCR provider.

The mock OCR provider should return a structured handwritten math note with:
- one heading
- one paragraph
- one display math block
- one derivation step
- one uncertain item

Use this mock output to generate structured.json, faithful.md, main.tex, compile PDF, and export ZIP.

Make sure the full one-click conversion flow works end to end without external API calls.
```

### 16.3 第三轮提示词：接入 SiliconFlow

```text
Implement SiliconFlow OCR provider.

Requirements:
1. Read SILICONFLOW_API_KEY, SILICONFLOW_BASE_URL, and SILICONFLOW_OCR_MODEL from backend/.env.
2. Send each processed page image to the OCR model.
3. Save the raw response for each page.
4. Merge page OCR outputs into ocr_raw.json.
5. Convert OCR outputs into the existing structured.json schema.
6. Add robust error handling for missing API key, API failure, timeout, empty response, and invalid JSON.
7. Keep the mock provider available for local testing.
```

### 16.4 第四轮提示词：实现自动修复

```text
Implement LaTeX repair service.

When compilation fails:
1. Read main.tex and compile.log.
2. Extract a concise error summary.
3. Call the repair LLM provider through SiliconFlow.
4. Ask the model to make minimal LaTeX-only fixes.
5. Do not allow mathematical meaning changes.
6. Recompile after each repair.
7. Stop after 3 failed attempts.
8. Save all attempts to repair_history.json.
9. Return final status to frontend.
```

---

## 17. README 需要包含的内容

README 至少需要包含：

1. 产品简介；
2. 功能列表；
3. 技术栈；
4. 项目目录；
5. 环境要求；
6. 后端启动方式；
7. 前端启动方式；
8. `.env` 配置说明；
9. LaTeX 环境安装说明；
10. SiliconFlow API Key 配置；
11. Mock OCR 测试方式；
12. 常见问题；
13. 后续规划。

---

## 18. 后续可扩展方向

### 18.1 增强整理版

在忠实转写基础上：

1. 添加小标题；
2. 补充公式解释；
3. 标注推导跳步；
4. 统一 notation；
5. 生成复习笔记版。

### 18.2 逐块编辑器

支持：

1. 按 block 修改文字；
2. 修改公式；
3. 调整 block 顺序；
4. 标记不确定项已确认；
5. 局部重新识别。

### 18.3 多模型 Provider

支持：

1. DeepSeek-OCR；
2. Qwen-OCR；
3. GLM-OCR；
4. PaddleOCR；
5. 本地公式识别模型；
6. Mathpix 等可选 provider。

### 18.4 多格式导出

支持：

1. DOCX；
2. HTML；
3. Typst；
4. Overleaf zip；
5. Anki cards；
6. Cheatsheet PDF。

### 18.5 项目作品集包装

可以包装为：

> A multimodal document intelligence system with an agentic LaTeX compilation and repair loop.

突出能力：

1. 多模态 OCR；
2. 文档结构化；
3. LaTeX 自动生成；
4. 编译错误自动修复；
5. 可插拔模型架构；
6. 端到端产品工作流；
7. React + FastAPI 全栈实现。

---

## 19. 附录：关键命名约定

### 19.1 文件命名

```text
ocr_raw.json
structured.json
faithful.md
main.tex
output.pdf
compile.log
repair_history.json
export.zip
```

### 19.2 状态命名

```text
uploaded
preprocessing
recognizing
structuring
generating_markdown
generating_latex
compiling
repairing
exporting
completed
failed
```

### 19.3 模板命名

```text
zh_notes.tex.j2
en_notes.tex.j2
```

### 19.4 服务命名

```text
pdf_service.py
image_service.py
siliconflow_service.py
structure_service.py
language_service.py
markdown_service.py
latex_service.py
compile_service.py
repair_service.py
export_service.py
```

---

## 20. 当前最终结论

HandNote2TeX 的 MVP 应优先追求 **端到端流程跑通**，而不是一开始追求复杂编辑能力或完美识别准确率。

第一阶段最重要的是完成：

```text
PDF / 图片上传
    ↓
DeepSeek-OCR 识别
    ↓
结构化 JSON
    ↓
忠实转写 LaTeX
    ↓
XeLaTeX 编译 PDF
    ↓
自动修复 3 次
    ↓
ZIP 导出
```

只要这个闭环稳定跑通，项目就已经具备很好的展示价值和后续扩展空间。
