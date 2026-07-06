# Progress Log

## 2026-07-05 - Phase 1 Project Skeleton Verified

- Created the backend skeleton under `backend/` with `main.py`, `requirements.txt`, `.env.example`, and placeholder packages for `api`, `services`, `schemas`, `templates`, and `storage`.
- Added FastAPI health checks at `/health` and `/api/health`.
- Configured CORS for the Vite development server on port 5173.
- Created the frontend skeleton under `frontend/` with Vite, React, TypeScript, a Chinese UI shell, backend health-check wiring, and basic responsive CSS.
- Confirmed Phase 1 validation passed before starting Phase 2.
- Did not implement upload, task creation from user files, conversion, `job.json` mutation through an API, or any Phase 2+ product workflow during Phase 1.

## 2026-07-05 - Phase 2 Job Storage Verified

- Added `backend/schemas/job.py` with the canonical `JobStatus` enum and `JobMetadata` Pydantic model.
- Added `backend/services/job_store.py` to create per-job directories, write/read `job.json`, update status, merge output paths, and reject unsafe `job_id` values.
- Added `tests/test_job_store.py` for directory creation, metadata persistence, valid and invalid status updates, missing jobs, unsafe IDs, duplicate IDs, and output path merging.
- Confirmed task state uses `backend/storage/{job_id}/job.json`; no primary `job_status.json` contract was implemented.
- Did not implement upload, PDF splitting, preprocessing, conversion, OCR, LaTeX, compile, repair, export, or download behavior during Phase 2.

## 2026-07-05 - Phase 3 Upload And Validation Verified

- Added `backend/api/upload.py` and registered `/api/upload` from `backend/main.py`.
- Implemented single-file upload validation for PNG, JPG, JPEG, WEBP, and PDF inputs.
- Enforced empty-file rejection, 20MB backend size limit, supported-extension checks, image integrity checks, PDF integrity checks, and 5-page PDF limit.
- Saved valid uploads to `backend/storage/{job_id}/input/original.{ext}` and returned `job_id`, filename, input type, page count, and `uploaded` status.
- Updated `frontend/src/App.tsx`, `frontend/src/api/client.ts`, and `frontend/src/styles.css` with a Chinese upload panel, client-side file validation, upload state, and uploaded job display.
- Added `tests/test_upload_api.py`; backend prevalidation passed with `23 passed` across job storage and upload API tests.
- User confirmed frontend build validation passed after switching to Node v24 and reinstalling dependencies.
- Did not implement page splitting, image preprocessing, page preview, conversion, OCR, LaTeX, compile, repair, export, or download behavior during Phase 3.

## 2026-07-05 - Phase 4 Page Processing Verified

- Added `backend/services/page_service.py` to render PDF pages, standardize image uploads into `page_001.png`, create grayscale/contrast-enhanced processed PNGs, and keep page files isolated by job.
- Added `backend/schemas/page.py` for page asset API response shapes.
- Added `backend/api/pages.py` with page list and page image preview endpoints under `/api/jobs/{job_id}/pages`.
- Updated upload flow so valid uploads immediately generate `pages/page_###.png` and `pages/page_###_processed.png`.
- Updated the frontend API client and `App.tsx` so upload success loads page assets and displays processed page previews with page selection.
- Added `tests/test_page_processing.py` for PDF page order, image standardization, processed image readability and size limit, preview endpoints, missing-page errors, and cross-job isolation.
- Prevalidation passed with Python AST checks, `29 passed` backend tests, and successful frontend build using Node v24.
- Did not implement OCR, structure generation, Markdown, LaTeX, compile, repair, export, or download behavior during Phase 4.

## 2026-07-05 - Phase 5 Mock OCR And Structuring Verified

- Added `backend/services/ocr_provider.py` with a local Mock OCR provider that returns deterministic math-note content for each processed page without requiring API keys or network access.
- Added `backend/services/structure_service.py` and `backend/services/language_service.py` to convert raw OCR pages into `outputs/structured.json`, collect uncertain items, and choose the document language.
- Added `backend/services/recognition_service.py` to orchestrate per-page OCR, write `ocr/page_###_raw.json`, write `outputs/ocr_raw.json`, write `outputs/structured.json`, and update `job.json`.
- Added `backend/schemas/block.py` and `backend/schemas/document.py` for the MVP structured-document contract.
- Added `backend/api/recognize.py` and registered `POST /api/recognize/{job_id}` from `backend/main.py`.
- Added `tests/test_recognition.py` for Mock OCR without API keys, per-page and aggregate OCR files, structured JSON, uncertain items, language detection, and no-page failure handling.
- User confirmed Phase 5 validation passed before Phase 6 began.
- Did not implement Markdown, LaTeX, compile, repair, export, download, or one-click conversion behavior during Phase 5.

## 2026-07-05 - Phase 6 Markdown And LaTeX Generation Verified

- Added `backend/services/markdown_service.py` to generate faithful Markdown from `outputs/structured.json`, preserving page order, block order, formulas, and visible TODO content for unknown or incomplete blocks.
- Added `backend/services/latex_service.py` to generate `outputs/main.tex` with text escaping, formula preservation, `align*` derivation support, visible red TODO markers, and Chinese/English template selection.
- Added `backend/templates/zh_notes.tex.j2` and `backend/templates/en_notes.tex.j2` for XeLaTeX document rendering.
- Added `backend/services/generation_service.py` to orchestrate Markdown and LaTeX generation, update `job.json`, record output keys `md` and `tex`, and preserve warning summaries.
- Added `backend/api/latex.py` and registered `POST /api/latex/{job_id}` from `backend/main.py`.
- Added `tests/test_generation.py` for Markdown output, LaTeX output, special-character escaping, formula preservation, abnormal block TODO handling, warning summaries, and missing `structured.json` failure handling.
- User confirmed Phase 6 validation passed with backend pytest and `npm.cmd run build`.
- Did not implement PDF compilation, automatic repair, export, download, or one-click conversion behavior during Phase 6.

## 2026-07-05 - Phase 7 LaTeX Compilation Verified

- Added `backend/services/compile_service.py` to run real `latexmk -xelatex`, compile `outputs/main.tex`, write `logs/compile.log`, copy successful output to `outputs/output.pdf`, and preserve existing output files on failure.
- Added `backend/api/compile.py` and registered `POST /api/compile/{job_id}` from `backend/main.py`.
- Extended `backend/schemas/job.py` with optional `compile_duration_seconds` so compile timing is stored in `job.json`.
- Updated frontend API and `App.tsx` with a Chinese “编译 PDF” debug action and compile result summary.
- Added `tests/test_compile.py` with real LaTeX tool checks, success compilation, failure compilation, missing `main.tex`, log preservation, and existing output preservation tests.
- User installed Strawberry Perl so MiKTeX `latexmk` can run, then confirmed Phase 7 validation passed with backend pytest and `npm.cmd run build`.
- Did not implement automatic repair, export, download, or one-click conversion behavior during Phase 7.

## 2026-07-05 - Phase 8 Automatic Repair Verified

- Added `backend/services/repair_provider.py` with a local Mock repair provider that can simulate successful repairs and repeated failures without external API keys.
- Added `backend/services/repair_service.py` to read `outputs/main.tex` and `logs/compile.log`, apply at most 3 repair attempts, validate that candidate repairs preserve original content, recompile after each attempt, and write `repair/repair_history.json`.
- Added `backend/api/repair.py` and registered `POST /api/repair/{job_id}` from `backend/main.py`.
- Updated frontend API and `App.tsx` with a Chinese “自动修复” debug action and repair result summary.
- Added `tests/test_repair.py` for successful mock repair with real recompilation, three-attempt failure, repair history persistence, and rejection of large content deletion.
- User confirmed Phase 8 validation passed with backend pytest and `npm.cmd run build`.
- Did not implement ZIP export, file download, one-click conversion, real SiliconFlow repair provider, or real SiliconFlow OCR during Phase 8.

## 2026-07-06 - Phase 9 ZIP Export And Downloads Verified

- Added `backend/services/export_service.py` with the canonical download file-key whitelist, safe per-job artifact resolution, output file listing, and `outputs/export.zip` creation.
- Added `backend/api/export.py` and registered export routes from `backend/main.py`.
- Implemented `GET /api/jobs/{job_id}/files`, `GET /api/files/{job_id}/{file_key}`, and `POST /api/export/{job_id}`.
- Restricted downloads to logical file keys only: `pdf`, `tex`, `zip`, `json`, `md`, and `log`; real relative paths, unknown keys, cross-job files, and path traversal are rejected.
- ZIP export includes existing artifacts from OCR, structured JSON, Markdown, LaTeX, PDF, compile log, and repair history, while still succeeding when PDF or other later artifacts are missing.
- Updated `frontend/src/api/client.ts`, `frontend/src/App.tsx`, and `frontend/src/styles.css` with a Chinese export panel, ZIP export action, per-file availability display, and download links.
- Added `tests/test_export.py` for whitelist downloads, unknown/path-like key rejection, cross-job isolation, full ZIP contents, partial ZIP export, and file list status.
- User confirmed Phase 9 validation passed with backend pytest and `npm.cmd run build`.
- Did not implement one-click conversion, job status polling, real SiliconFlow OCR, or real SiliconFlow repair provider during Phase 9.

## 2026-07-06 - Phase 10 One-Click Conversion Verified

- Added `backend/services/conversion_service.py` to orchestrate recognition, Markdown/LaTeX generation, real LaTeX compilation, optional repair, and ZIP export through the existing stage services.
- Added `backend/api/convert.py` with `POST /api/convert/{job_id}` using FastAPI background tasks so the request returns quickly while the pipeline runs.
- Added `backend/api/jobs.py` with `GET /api/jobs/{job_id}` to read the canonical `job.json` status and metadata contract for frontend polling.
- Registered conversion and job-status routes in `backend/main.py`.
- Updated `frontend/src/api/client.ts` with `JobMetadata`, `JobStatus`, `getJob`, and `startConversion`.
- Updated `frontend/src/App.tsx` with a Chinese "开始转换" main action, polling against `GET /api/jobs/{job_id}`, completed/failed status display, and preservation of debug buttons.
- Added `tests/test_convert.py` for job status reads, active-job rejection, failure status preservation, and full Mock one-click conversion output generation.
- User confirmed Phase 10 validation passed with backend pytest and `npm.cmd run build`.
- Did not implement SiliconFlow real providers, frontend layout/tab polish, acceptance samples, or Phase 13 regression tests during Phase 10.

## 2026-07-06 - Phases 11 And 12 SiliconFlow And Frontend Polish Verified

- Added `backend/services/settings.py` to load backend `.env` values and centralize provider, SiliconFlow, model, base URL, and timeout configuration.
- Extended `backend/services/ocr_provider.py` with `SiliconFlowOCRProvider`, using the official OpenAI-compatible chat completions image request shape and defaulting to `deepseek-ai/DeepSeek-OCR`.
- Updated `backend/services/recognition_service.py` so OCR page failures write `ocr/page_###_raw.json`, preserve a partial `outputs/ocr_raw.json`, and mark the job failed with a clear error summary.
- Extended `backend/services/repair_provider.py` and `backend/services/repair_service.py` with configurable Mock/SiliconFlow repair providers while preserving the 3-attempt repair guard.
- Updated `backend/.env.example` with provider and timeout placeholders only; no real API key was written to the repository.
- Added `tests/test_siliconflow_provider.py` to verify provider selection, request construction, missing-key errors, empty-response errors, fenced LaTeX cleanup, and failed-page preservation without live network calls.
- Updated `frontend/src/api/client.ts`, `frontend/src/App.tsx`, and `frontend/src/styles.css` so the right-side result area has real Chinese Tabs for Markdown, LaTeX, compile log, and export files.
- User confirmed Phase 11/12 validation passed with backend checks and `npm.cmd run build`.
- Did not implement Phase 13 acceptance/regression tests, README updates, or Phase 14 documentation closure during Phases 11/12.

## 2026-07-06 - Phase 13 Automated Regression And Acceptance Tests Verified

- Added `tests/test_acceptance.py` to require `samples/acceptance/` to contain at least one image sample and one PDF sample with 1 to 5 pages.
- Added Mock end-to-end acceptance coverage that uploads the user-provided image and PDF samples, runs `/api/convert/{job_id}`, verifies final `completed` status, checks all key artifacts, and inspects `outputs/export.zip`.
- Added `tests/test_failure_paths.py` to verify that selecting the real SiliconFlow OCR provider without an API key fails clearly while preserving `ocr/page_001_raw.json`, partial `outputs/ocr_raw.json`, and `job.json` failure status.
- Kept real LaTeX acceptance coverage strict: tests require working `latexmk`, `xelatex`, and Perl, and do not skip compilation automatically when tools are missing.
- User confirmed Phase 13 validation passed before Phase 14 began.
- Did not update README, final MVP documentation, or Phase 14 closure materials during Phase 13.

## 2026-07-06 - Real OCR LaTeX Rendering Fix

- Updated `backend/services/latex_service.py` so paragraph blocks produced by real OCR can preserve Markdown-style inline math `$...$` and display math `$$...$$` while still escaping ordinary text.
- Added generation coverage in `tests/test_generation.py` for a realistic mixed Chinese text and LaTeX paragraph from OCR output.
- Confirmed with a direct no-write Python check that inline math, display math, horizontal rules, and ordinary text escaping render as expected.
- Full pytest prevalidation could not complete in the current Codex shell because Windows denied pytest temporary-directory and cache access; user-side `python -m pytest tests --basetemp pytest-tmp` remains the recommended validation command.

## 2026-07-06 - Real OCR PDF Layout Cleanup

- Updated `backend/services/latex_service.py` so real OCR paragraph rendering removes LaTeX spacing commands such as `\qquad`, `\quad`, and `\hfill` when they appear outside math mode and would otherwise show up as meaningless visible text in PDF output.
- Added grouping for consecutive standalone OCR math paragraphs, rendering them as one `align*` environment and inserting alignment markers around relation operators so handwritten derivation lines align more naturally.
- Kept mixed text lines such as `$formula$ text $formula$` as ordinary rich text with inline math instead of incorrectly treating the whole line as one display formula.
- Added `tests/test_generation.py::test_latex_generation_cleans_spacing_commands_and_aligns_ocr_math` to cover the PDF layout cleanup behavior.
- Verified with `OCR_PROVIDER=mock python -m pytest tests\test_generation.py --basetemp pytest-tmp-rich-layout-all`, which passed all 6 generation tests.

## 2026-07-06 - Pandoc Markdown-To-LaTeX Generation Path

- Updated `backend/services/generation_service.py` so `outputs/faithful.md` is passed directly into LaTeX generation after Markdown is written.
- Updated `backend/services/latex_service.py` to prefer Pandoc for Markdown-to-LaTeX body conversion with `pandoc -f markdown+tex_math_dollars+raw_tex -t latex --wrap=none`, then wrap the body in the existing XeLaTeX Jinja2 templates.
- Kept the previous regex-based renderer as a diagnostic fallback when Pandoc is missing or conversion fails, with a generation warning recorded in `job.json.error_summary`.
- Added `tests/test_generation.py::test_latex_generation_prefers_pandoc_markdown_conversion` using a mocked Pandoc call to verify Markdown content is the source for `main.tex`.
- Updated `README.md` and `memory-bank/architecture.md` to document Pandoc as a runtime requirement for realistic Markdown-to-LaTeX output.
- Verified with `OCR_PROVIDER=mock python -m pytest tests\test_generation.py --basetemp pytest-tmp-pandoc-generation`, which passed all 7 generation tests. The local shell currently does not have `pandoc` installed, so realistic Pandoc output still requires installing Pandoc and rerunning generation.
