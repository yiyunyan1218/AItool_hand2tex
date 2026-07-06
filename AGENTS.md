# Repository Guidelines

## Project Structure & Module Organization

This repository contains a working HandNote2TeX MVP plus planning documents:

- `memory-bank/design-document.md`: product requirements, workflows, API design, and MVP scope.
- `memory-bank/tech-stack.md`: recommended implementation stack and development sequence.
- `memory-bank/implementation-plan.md`: step-by-step AI developer implementation plan.
- `memory-bank/architecture.md`: architecture notes; update after major milestones.
- `memory-bank/progress.md`: progress log for completed and pending work.

```text
frontend/                 React + Vite + TypeScript app
backend/                  FastAPI service
backend/api/              Route handlers
backend/services/         PDF, OCR, LaTeX, compile, repair, export logic
backend/schemas/          Pydantic models
backend/templates/        Jinja2 LaTeX templates
backend/storage/          Local job artifacts; do not commit generated files
tests/                    Backend and workflow tests
```

## Build, Test, and Development Commands

Run backend commands from the repository root:

```powershell
python -m uvicorn backend.main:app --reload
```

Runs the FastAPI backend locally.

Run frontend commands from `frontend/`:

```powershell
npm install
npm.cmd run build
npm.cmd run dev
```

Installs dependencies, validates the TypeScript/Vite build, and starts the Vite dev server.

```powershell
python -m pytest tests --basetemp pytest-tmp
```

Runs backend unit, workflow, and acceptance tests.

## Coding Style & Naming Conventions

Use Python 3.11+ for the backend and TypeScript for the frontend. Prefer clear module names matching the design document, such as `pdf_service.py`, `siliconflow_service.py`, and `compile_service.py`. Use snake_case for Python files, functions, and variables; PascalCase for React components; and camelCase for TypeScript variables.

Keep generated artifacts named consistently: `ocr_raw.json`, `structured.json`, `faithful.md`, `main.tex`, `output.pdf`, `compile.log`, `repair_history.json`, and `export.zip`.

## Testing Guidelines

Use `pytest` for backend tests. Prioritize tests for file validation, PDF page limits, structured JSON generation, LaTeX escaping, compile failure handling, repair retry limits, ZIP export contents, and acceptance samples. Name tests descriptively, for example `test_upload_rejects_large_file.py` or `test_latex_escapes_text_blocks.py`.

Use Mock OCR first so the full conversion pipeline can be tested without external API calls.

Acceptance samples live in `samples/acceptance/`. LaTeX tests must require real `latexmk` and `xelatex`; do not silently skip compilation checks.

## Commit & Pull Request Guidelines

Use concise imperative commit messages, for example:

```text
Add mock OCR conversion pipeline
Validate PDF page limit
Document local setup
```

Pull requests should include a short summary, test results, affected files or workflows, and screenshots for frontend changes. Link related issues or design sections when applicable.

## Security & Configuration Tips

Store secrets only in `backend/.env`; commit `backend/.env.example` instead. Never commit API keys, generated job files, uploaded notes, PDFs, or compiled outputs from `backend/storage/`.

## Agent-Specific Instructions

重要提示:写任何代码前必须完整阅读 memory-bank/architecture.md.
重要提示:写任何代码前必须完整阅读 memory-bank/design-document.md.
重要提示:每完成一个重大功能或里程碑后，必须更新 memory-bank/architecture.md
