# HandNote2TeX 架构说明

文件路径：`memory-bank/architecture.md`

本文是 HandNote2TeX 实现阶段的最新架构事实来源。写任何代码前必须先完整阅读本文和 `memory-bank/design-document.md`。每完成一个重大功能或里程碑后，必须更新本文。

## 1. 项目目标与 MVP 边界

HandNote2TeX 的 MVP 目标是跑通端到端闭环：上传图片或 PDF，拆页和预处理，调用 Mock 或 SiliconFlow DeepSeek-OCR，生成结构化 JSON、忠实转写 Markdown、LaTeX 源码，使用 XeLaTeX 编译 PDF，失败时最多自动修复 3 次，最后导出 ZIP。

MVP 不实现用户登录、数据库、历史任务管理、逐块编辑器、增强解释版、DOCX 导出、Overleaf 同步、移动端 App、大规模批量处理或本地 OCR 模型。

## 2. 前后端结构

前端使用 React + Vite + TypeScript，界面文案默认中文。主要页面区域包括顶部状态区、左侧页面列表、中间页面预览、右侧结果 Tabs、底部主操作区。右侧 Tabs 展示识别结果、LaTeX 源码、编译日志和导出文件。

后端使用 FastAPI + Pydantic，本地文件系统存储任务数据，不使用数据库。服务按职责拆分为上传、PDF、图像、OCR provider、结构化、语言判断、Markdown、LaTeX、编译、修复和导出。

## 3. 任务目录结构

每个任务使用唯一 `job_id`，所有任务文件保存在 `backend/storage/{job_id}/`。

```text
backend/storage/{job_id}/
├── job.json
├── input/
├── pages/
├── ocr/
├── outputs/
├── logs/
└── repair/
```

`input/` 保存原始上传文件。`pages/` 保存拆页和预处理图片。`ocr/` 保存每页 OCR 原始结果。`outputs/` 保存关键聚合产物。`logs/` 保存编译日志。`repair/` 保存修复历史。

## 4. job.json 契约

任务状态与元数据统一保存在 `backend/storage/{job_id}/job.json`，不得再创建独立 `job_status.json` 作为主契约。

`job.json` 至少保存 job_id、原始文件名、输入类型、页数、当前状态、创建时间、更新时间、错误摘要、修复轮次和输出路径。状态值覆盖 uploaded、preprocessing、recognizing、structuring、generating_markdown、generating_latex、compiling、repairing、exporting、completed、failed。

状态查询接口必须读取 `job.json`。上传、转换、失败、修复和导出流程都必须及时更新 `job.json`。

## 5. 输出文件位置

关键产物以 `backend/storage/{job_id}/outputs/` 为主：

```text
backend/storage/{job_id}/outputs/ocr_raw.json
backend/storage/{job_id}/outputs/structured.json
backend/storage/{job_id}/outputs/faithful.md
backend/storage/{job_id}/outputs/main.tex
backend/storage/{job_id}/outputs/output.pdf
backend/storage/{job_id}/outputs/export.zip
```

日志和修复历史保存在独立目录：

```text
backend/storage/{job_id}/logs/compile.log
backend/storage/{job_id}/repair/repair_history.json
```

如果 PDF 编译失败，仍允许导出已有文件。

## 6. 后台任务与轮询

一键转换必须使用后台任务执行。`POST /api/convert/{job_id}` 不应长时间阻塞等待 OCR 和 LaTeX 完成，而应快速返回任务信息。前端通过任务状态接口轮询 `job.json`，展示当前步骤、错误摘要和最终结果。

调试按钮仍保留，但每个按钮只执行对应阶段：识别、生成 LaTeX、编译 PDF、自动修复、导出 ZIP。调试路径和一键路径必须生成相同目录结构和产物命名。

## 7. 下载接口白名单

下载接口使用逻辑文件名白名单，不暴露任意相对路径。允许的 file key 至少包括：

```text
pdf
tex
zip
json
md
log
```

这些 file key 映射到当前任务的固定产物文件。未知 file key、路径穿越字符、其他任务文件和任意子路径访问都必须被拒绝。

## 8. OCR 与修复 Provider

必须同时保留 Mock provider 和真实 SiliconFlow provider。默认本地开发优先使用 Mock，以便在没有 API Key 和网络时测试完整流程。

接入真实 SiliconFlow 前，必须查阅官方文档，确认当前 OpenAI-compatible 图像请求格式、模型 ID、文本模型请求格式和鉴权方式。不得仅凭旧文档假设实现真实 OCR 或修复请求。

OCR 每页单独调用，所有页面级原始响应保存到 `ocr/`，聚合结果保存到 `outputs/ocr_raw.json`。外部 API 超时、空响应、无效 JSON、认证失败和限流都必须写入错误摘要，且不得丢弃已完成页面。

## 9. LaTeX 编译与自动修复

LaTeX 统一使用 XeLaTeX，通过 latexmk 编译 `outputs/main.tex` 并生成 `outputs/output.pdf`。编译日志保存到 `logs/compile.log`。

编译失败后读取 `main.tex` 和 `compile.log`，最多自动修复 3 次。修复只能处理 LaTeX 编译问题，不允许删除原始识别内容、改写数学含义、添加解释或把忠实转写改为增强整理版。所有修复尝试写入 `repair/repair_history.json`。

LaTeX 测试要求本机安装 XeLaTeX 和 latexmk。真实编译测试不得因缺少 latexmk 自动跳过；缺失环境应导致测试失败并提示安装要求。

## 10. 测试与验收样例

后端测试使用 pytest，优先覆盖上传校验、PDF 页数限制、任务目录和 `job.json`、Mock OCR、结构化 JSON、Markdown、LaTeX 生成、真实编译、修复轮次、下载白名单和 ZIP 导出。

人工验收样例由用户提供，统一放在 `samples/acceptance/`。至少需要一个图片样例和一个 5 页以内 PDF 样例。缺少验收样例时，验收测试必须明确失败并提示补充文件。

自动化测试不得依赖真实外部 API；真实 SiliconFlow 流程作为配置有效时的集成验收路径。

## 11. 当前文件职责

`backend/main.py` 是 FastAPI 应用入口，负责应用元信息、CORS、健康检查和路由装配。当前已注册上传路由、页面预览路由、识别路由、LaTeX 生成路由、PDF 编译路由和自动修复路由。`backend/requirements.txt` 固定后端 MVP 依赖。`backend/.env.example` 记录本地配置模板和 Mock provider 默认值。

`backend/api/` 保存 FastAPI 路由模块。`backend/api/upload.py` 实现 `POST /api/upload`，负责单文件上传、后端格式校验、大小校验、PDF 页数校验、原始文件保存和任务创建；有效上传后会立即调用页面处理服务生成 `pages/` 产物，无效上传不得创建有效任务。`backend/api/pages.py` 提供 `GET /api/jobs/{job_id}/pages`、`GET /api/jobs/{job_id}/pages/{page_number}/original` 和 `GET /api/jobs/{job_id}/pages/{page_number}/processed`，只读取当前任务目录下的固定页面文件。`backend/api/recognize.py` 提供 `POST /api/recognize/{job_id}`，执行当前阶段的 Mock OCR 和结构化生成调试入口。`backend/api/latex.py` 提供 `POST /api/latex/{job_id}`，从既有 `outputs/structured.json` 生成 `outputs/faithful.md` 和 `outputs/main.tex`。`backend/api/compile.py` 提供 `POST /api/compile/{job_id}`，执行真实 XeLaTeX/latexmk 编译并返回成功状态、PDF 路径、日志路径、错误摘要和耗时。`backend/api/repair.py` 提供 `POST /api/repair/{job_id}`，执行最多 3 轮 Mock LaTeX 修复、重编译和修复历史写入。

`backend/services/` 保存业务服务。`backend/services/job_store.py` 是当前任务目录和 `job.json` 的唯一读写入口，负责创建 `input`、`pages`、`ocr`、`outputs`、`logs`、`repair` 子目录，拒绝 unsafe `job_id`，并更新任务状态和输出路径。`backend/services/page_service.py` 负责将 PDF 渲染为按顺序编号的 PNG，将图片上传标准化为 `page_001.png`，并生成灰度、尺寸受控、对比度增强的 `page_###_processed.png`。`backend/services/ocr_provider.py` 定义 OCR provider 协议和 Mock provider，Mock provider 为每页返回固定数学笔记块，供无网络、无 API Key 的本地流程测试使用。`backend/services/structure_service.py` 将每页 OCR 块转换为统一 `StructuredDocument`，并把 unknown 或低置信度块收集为 uncertain items。`backend/services/language_service.py` 基于结构化文本判断文档语言，混合或无法判断时默认中文。`backend/services/recognition_service.py` 串联页面读取、OCR provider、原始结果保存、聚合结果保存、结构化 JSON 写入和 `job.json` 更新；若任务没有页面产物，会将任务标记为 failed。`backend/services/markdown_service.py` 将结构化文档忠实渲染为 Markdown，不添加解释，并把 unknown 或缺字段 block 转成可见 TODO。`backend/services/latex_service.py` 优先调用 Pandoc 将 `faithful.md` 内容转换为 LaTeX body，再套用现有 Jinja2 XeLaTeX 模板生成 `main.tex`；Pandoc 不可用或转换失败时，会记录 warning 并退回 legacy LaTeX renderer。`backend/services/generation_service.py` 读取 `outputs/structured.json`，按顺序写入 `outputs/faithful.md` 和 `outputs/main.tex`，其中 `main.tex` 的主输入是刚生成的 Markdown 文本，并把生成警告写入 `job.json.error_summary`。`backend/services/compile_service.py` 调用本机 `latexmk` 和 `xelatex` 编译 `outputs/main.tex`，成功时写入 `outputs/output.pdf`，失败时保留 `main.tex` 和已有输出文件，始终写入 `logs/compile.log` 并更新 `job.json` 的状态、错误摘要、输出路径和 `compile_duration_seconds`。`backend/services/repair_provider.py` 定义修复 provider 协议和 Mock 修复 provider；Mock provider 只做 LaTeX 层面的最小修复。`backend/services/repair_service.py` 读取 `outputs/main.tex` 和 `logs/compile.log`，最多尝试 3 轮修复，每轮写入 `repair/main_attempt_###.tex` 快照、重编译并记录 `repair/repair_history.json`；候选修复必须通过内容保留校验，否则立即拒绝并保留原始 `main.tex`。

`backend/schemas/` 保存 Pydantic schema。`backend/schemas/job.py` 定义任务状态、输入类型和任务元数据契约，并包含可选 `compile_duration_seconds` 记录最近一次编译耗时。`backend/schemas/page.py` 定义页面资产和页面列表响应。`backend/schemas/block.py` 定义 MVP 支持的结构化块类型、块内容和不确定项。`backend/schemas/document.py` 定义 `StructuredDocument`、页面集合、文档元数据和语言字段。`backend/templates/` 保存 LaTeX Jinja2 模板；`zh_notes.tex.j2` 包含 `xeCJK`，用于中文或中英混合内容，`en_notes.tex.j2` 用于英文内容。`backend/storage/` 是本地任务产物根目录，占位文件只用于保留空目录；真实上传任务保存在 `backend/storage/{job_id}/` 下。

`tests/test_job_store.py` 覆盖任务存储和 `job.json` 契约。`tests/test_upload_api.py` 覆盖上传接口的成功路径、空文件、多文件、未知格式、超大文件、PDF 页数限制和损坏 PDF。`tests/test_page_processing.py` 覆盖 PDF 拆页顺序、图片输入标准化、processed 图片可读性和尺寸限制、页面预览接口、缺失页面错误和不同任务之间的页面隔离。`tests/test_recognition.py` 覆盖 Mock OCR、本地无密钥识别、每页 raw OCR、聚合 `ocr_raw.json`、结构化 `structured.json`、不确定项、语言判断和无页面失败路径。`tests/test_generation.py` 覆盖忠实 Markdown、LaTeX 生成、文本转义、公式保持原样、异常 block TODO、生成警告和缺失 `structured.json` 失败路径。`tests/test_compile.py` 覆盖真实 latexmk/xelatex 工具可用性、成功编译、失败编译、缺失 `main.tex`、日志保存、错误摘要和已有输出保留；该测试不得因缺少 LaTeX 工具自动跳过。`tests/test_repair.py` 覆盖 Mock 修复成功后重编译、连续失败 3 轮停止、修复历史写入和大段删除内容的候选修复拒绝。

`frontend/package.json` 定义 Vite + React + TypeScript 项目脚本与依赖。`frontend/vite.config.ts` 配置 Vite 和 `/api` 到后端的开发代理。`frontend/tsconfig.json` 定义 TypeScript 检查规则。`frontend/index.html` 是前端 HTML 入口。

`frontend/src/main.tsx` 挂载 React 应用。`frontend/src/App.tsx` 是当前中文界面，展示后端健康状态、上传面板、客户端文件校验、上传状态、已创建任务信息、processed 页面预览、PDF 编译调试结果和自动修复调试结果。`frontend/src/api/client.ts` 封装健康检查、上传请求、页面列表请求、编译请求和自动修复请求。`frontend/src/styles.css` 提供当前页面布局、上传面板、页面预览、状态、错误提示、编译摘要、修复摘要和日志摘要样式。`frontend/src/vite-env.d.ts` 提供 Vite 类型引用。
## 12. Phase 9 Export And Download Architecture

`backend/api/export.py` exposes the Phase 9 export API surface. `GET /api/jobs/{job_id}/files` returns the current availability of whitelisted output files, `GET /api/files/{job_id}/{file_key}` streams a single file by logical key, and `POST /api/export/{job_id}` creates `outputs/export.zip`. This router converts missing jobs, unknown keys, and missing artifacts into explicit HTTP errors.

`backend/services/export_service.py` owns the download whitelist and ZIP contract. The only public download keys are `pdf`, `tex`, `zip`, `json`, `md`, and `log`, mapped to fixed paths under the current job directory. It resolves every path against `backend/storage/{job_id}/`, rejects traversal or path-like keys, and never accepts caller-supplied relative paths. ZIP export includes all existing artifacts among `ocr_raw.json`, `structured.json`, `faithful.md`, `main.tex`, `output.pdf`, `compile.log`, and `repair_history.json`; missing later-stage artifacts are skipped so failed jobs can still export partial results.

`tests/test_export.py` verifies whitelist downloads, unknown/path-like key rejection, cross-job isolation, complete ZIP contents, partial ZIP export without PDF, and file availability listing.

`frontend/src/api/client.ts` now includes export helpers and output file types. `frontend/src/App.tsx` displays a Chinese export panel with a ZIP action, per-file availability status, and download links built from logical file keys. `frontend/src/styles.css` styles the export file list and missing-file state.

## 13. Phase 10 One-Click Conversion Architecture

`backend/api/convert.py` exposes `POST /api/convert/{job_id}`. It schedules the end-to-end conversion with FastAPI `BackgroundTasks`, returns quickly, and rejects jobs already in active conversion statuses.

`backend/api/jobs.py` exposes `GET /api/jobs/{job_id}`. The endpoint reads the canonical `backend/storage/{job_id}/job.json` file and is the frontend polling source of truth.

`backend/services/conversion_service.py` orchestrates the existing stage services in order: recognition, Markdown/LaTeX generation, LaTeX compilation, optional automatic repair, ZIP export, and final completion status. Stage failures mark the job as `failed` while preserving already generated artifacts.

`tests/test_convert.py` verifies job-status reads, active-job rejection, failed no-page conversion, and the full Mock one-click conversion path.

`frontend/src/api/client.ts` defines `JobStatus`, `JobMetadata`, `getJob`, and `startConversion`. `frontend/src/App.tsx` adds the Chinese "开始转换" main action, polls job status while a conversion is active, displays completed/failed state, and keeps the individual debug buttons for staged troubleshooting.

## 14. Phase 11 And 12 Provider And Frontend Result Architecture

`backend/services/settings.py` is the central runtime configuration loader. It reads backend `.env` values for `OCR_PROVIDER`, `REPAIR_PROVIDER`, SiliconFlow API key, base URL, model IDs, and request timeout. Real API keys must stay only in local `.env` files and must not be committed or copied into tests, docs, or examples.

`backend/services/ocr_provider.py` now contains both `MockOCRProvider` and `SiliconFlowOCRProvider`. The SiliconFlow provider uses the OpenAI-compatible `/chat/completions` contract with an image `data:` URL per processed page, sends model ID `deepseek-ai/DeepSeek-OCR` by configuration, and converts provider responses into the existing raw OCR page shape. `get_ocr_provider()` defaults to Mock unless configuration explicitly selects `siliconflow` or `real`.

`backend/services/recognition_service.py` preserves OCR failure evidence. If a provider fails on a page, the service writes `ocr/page_###_raw.json` for that failed page, writes partial aggregate data to `outputs/ocr_raw.json`, updates `job.json` to `failed`, and leaves completed page artifacts intact.

`backend/services/repair_provider.py` now contains both `MockRepairProvider` and `SiliconFlowRepairProvider`. The real repair provider uses a text chat completion request and strips fenced LaTeX/code blocks before returning candidate `main.tex` content. `backend/services/repair_service.py` still owns the 3-attempt repair loop, content-preservation guard, recompilation, and `repair/repair_history.json`.

`tests/test_siliconflow_provider.py` verifies provider selection, missing-key errors, OCR request shape, OCR empty-response errors, failed OCR artifact preservation, repair response cleanup, and repair empty-response errors. These tests do not call the live SiliconFlow network.

`frontend/src/api/client.ts` includes `getOutputText(job_id, file_key)` for loading whitelisted text artifacts. `frontend/src/App.tsx` now loads and displays Markdown, LaTeX, compile log, and export file availability in Chinese result Tabs. `frontend/src/styles.css` defines the active tab, scrollable artifact preview, empty state, and log display styling.

## 15. Phase 13 Regression And Acceptance Test Architecture

`tests/test_acceptance.py` is the automated MVP acceptance suite. It treats `samples/acceptance/` as a required user-owned fixture directory, fails clearly if no image sample or no PDF sample is present, verifies every PDF sample has 1 to 5 pages, then runs the first image and first PDF through the Mock one-click conversion flow. The acceptance conversion asserts `completed` job status, expected `job.json.outputs` keys, required artifacts under `outputs/` and `logs/`, and required members inside `outputs/export.zip`.

`tests/test_failure_paths.py` adds focused failure-path regression coverage for real OCR configuration errors. It sets `OCR_PROVIDER=siliconflow` with no API key, runs the conversion pipeline against a prepared page, and verifies the job fails without generating later artifacts such as `outputs/structured.json` or `outputs/main.tex`. The test also verifies failed-page evidence in `ocr/page_001_raw.json` and partial aggregate preservation in `outputs/ocr_raw.json`.

`samples/acceptance/handwritten_note.png` and `samples/acceptance/handwritten_notes.pdf` are the current acceptance inputs. The PDF fixture is expected to stay within the MVP 5-page limit. These files are for local acceptance validation and should not be treated as generated job artifacts.

Phase 13 tests still depend on the existing strict LaTeX policy. Any test that reaches real PDF compilation must require working `latexmk`, `xelatex`, and the MiKTeX/TeX Live script runtime such as Perl; these tests must fail with an actionable message rather than silently skipping.

## 16. Phase 14 Documentation And MVP Closure Architecture

`README.md` is now the primary onboarding document for humans running the MVP locally. It covers product scope, project structure, environment requirements, backend startup, frontend startup, `.env` configuration, Mock versus SiliconFlow provider selection, pytest commands, `npm.cmd run build`, MVP acceptance checks, and common local setup failures.

`AGENTS.md` remains the concise contributor and AI-agent guide. It now reflects the implemented project structure and current commands instead of the earlier planning-only state. Future agent work must continue to read `memory-bank/architecture.md` and `memory-bank/design-document.md` before writing code.

The final MVP documentation contract is split by audience: `README.md` is operational setup and validation, `AGENTS.md` is contributor workflow, `memory-bank/architecture.md` is the latest architecture fact source, and `memory-bank/progress.md` is the chronological milestone log.

Phase 14 does not introduce new runtime behavior. Its verification should confirm that documented commands and paths match the repository, secrets are not committed, Phase 13 acceptance tests are available, and the frontend build command remains `npm.cmd run build` from `frontend/`.

## 17. Real OCR Markdown-To-LaTeX Rendering Note

Real SiliconFlow OCR may return one large paragraph that already contains Markdown-style math delimiters such as `$...$` and `$$...$$`. `backend/services/structure_service.py` intentionally keeps that content faithful instead of inventing a deeper block structure. `backend/services/latex_service.py` is therefore responsible for rendering these mixed paragraphs safely: ordinary text is escaped, inline math inside `$...$` is emitted as `\(...\)`, display math inside `$$...$$` is emitted as `\[...\]`, and Markdown horizontal rules are rendered as a simple LaTeX rule.

This keeps faithful OCR output usable in PDF form without turning LaTeX formulas into visible escaped text such as `\$\textbackslash{}theta`. If a future provider returns fully structured blocks, those block types should still use the explicit `inline_math`, `display_math`, or `derivation_step` paths.

## 18. Real OCR PDF Layout Cleanup

Real OCR providers may emit LaTeX layout commands such as `\qquad`, `\quad`, or `\hfill` in plain text areas to approximate handwriting spacing. `backend/services/latex_service.py` treats those commands as layout noise outside math mode and strips them before ordinary text escaping, preventing meaningless visible strings such as `\textbackslash{}qquad` from appearing in `output.pdf`.

When a rich OCR paragraph contains consecutive standalone math paragraphs, `backend/services/latex_service.py` groups them into one `align*` environment and inserts `&` before relation operators when no alignment marker is already present. This improves vertical alignment for handwritten derivations while preserving the recognized mathematical content. Mixed text lines such as `$formula$ text $formula$` remain rich text with inline math and are not converted into display alignment rows.

## 19. Pandoc Markdown-To-LaTeX Path

`outputs/faithful.md` is now the canonical source for LaTeX body generation. After `backend/services/markdown_service.py` writes faithful Markdown, `backend/services/generation_service.py` passes that Markdown text into `backend/services/latex_service.py`. The LaTeX service calls Pandoc with `pandoc -f markdown+tex_math_dollars+raw_tex -t latex --wrap=none` through stdin/stdout and places the returned LaTeX body inside `backend/templates/zh_notes.tex.j2` or `backend/templates/en_notes.tex.j2`.

This makes Pandoc responsible for Markdown constructs such as bold text, inline math, display math, raw LaTeX math environments, and paragraph/list conversion. The legacy regex renderer remains only as a fallback when Pandoc is missing or conversion fails, and that fallback should not be considered the preferred production path. Local realistic validation should install Pandoc and confirm `pandoc --version` succeeds in the backend terminal before regenerating `main.tex`.
