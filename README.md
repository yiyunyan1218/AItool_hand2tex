# HandNote2TeX

HandNote2TeX is a local full-stack MVP for converting handwritten math notes from an image or a PDF into structured OCR output, faithful Markdown, LaTeX source, a compiled PDF, and a ZIP export.

The current implementation keeps the MVP intentionally small: React + Vite frontend, FastAPI backend, local file storage, Mock/SiliconFlow providers, and real XeLaTeX compilation through `latexmk`.

## Features

- Upload one image (`png`, `jpg`, `jpeg`, `webp`) or one PDF.
- Enforce a 20MB file limit and a 5-page PDF limit.
- Split PDFs into page images and generate processed page previews.
- Run Mock OCR locally, or select SiliconFlow OCR with `deepseek-ai/DeepSeek-OCR`.
- Generate `ocr_raw.json`, `structured.json`, `faithful.md`, `main.tex`, `output.pdf`, `compile.log`, `repair_history.json`, and `export.zip`.
- Poll one-click conversion status from `job.json`.
- Download result files only through whitelisted logical file keys.

## Project Structure

```text
backend/
  api/          FastAPI routes
  services/     job storage, page processing, OCR, generation, compile, repair, export
  schemas/      Pydantic contracts
  templates/    XeLaTeX Jinja2 templates
  storage/      local job artifacts
frontend/
  src/          React app, API client, styles
memory-bank/    product, architecture, implementation, and progress docs
samples/
  acceptance/   user-provided acceptance image and PDF samples
tests/          pytest regression and acceptance tests
```

## Environment Requirements

- Python 3.11+
- Node.js 20 LTS or newer
- Pandoc for Markdown-to-LaTeX body conversion
- MiKTeX or TeX Live with `xelatex` and `latexmk`
- Perl for MiKTeX `latexmk` on Windows, for example Strawberry Perl

Confirm the document and LaTeX toolchain:

```powershell
pandoc --version
perl -v
latexmk -version
xelatex --version
```

## Backend Setup

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
python -m uvicorn backend.main:app --reload
```

The API health check is available at:

```text
http://127.0.0.1:8000/api/health
```

## Frontend Setup

Use the frontend directory for npm commands:

```powershell
cd frontend
npm install
npm.cmd run build
npm.cmd run dev
```

The Vite app runs at:

```text
http://localhost:5173
```

## Configuration

Runtime configuration lives in `backend/.env`. Keep real secrets out of Git.

```env
OCR_PROVIDER=mock
REPAIR_PROVIDER=mock
SILICONFLOW_API_KEY=your_siliconflow_api_key_here
SILICONFLOW_BASE_URL=https://api.siliconflow.cn/v1
SILICONFLOW_OCR_MODEL=deepseek-ai/DeepSeek-OCR
SILICONFLOW_REPAIR_MODEL=deepseek-ai/DeepSeek-V3
SILICONFLOW_TIMEOUT_SECONDS=60
```

Use `mock` for local deterministic development. Use `siliconflow` or `real` only when a valid API key and model access are configured.

## Testing

Run the backend regression suite from the repository root:

```powershell
python -m pytest tests --basetemp pytest-tmp
```

Run the Phase 13 acceptance subset:

```powershell
python -m pytest tests\test_acceptance.py tests\test_failure_paths.py --basetemp pytest-tmp-phase13
```

Acceptance tests require:

- `samples/acceptance/` contains at least one image.
- `samples/acceptance/` contains at least one PDF with 1 to 5 pages.
- `latexmk`, `xelatex`, and Perl are available.

Frontend validation:

```powershell
cd frontend
npm.cmd run build
```

## MVP Acceptance Checklist

- Upload image succeeds and creates a job.
- Upload PDF up to 5 pages succeeds.
- Unsupported, empty, oversized, corrupted, or 6-page PDF inputs fail clearly.
- Page previews load only from the current job.
- Mock one-click conversion reaches `completed`.
- Output artifacts exist under `backend/storage/{job_id}/outputs/`.
- `logs/compile.log` is written for compilation.
- `repair/repair_history.json` is written when repair runs.
- `outputs/export.zip` contains generated artifacts.
- Unknown download keys and path-like keys are rejected.
- Real SiliconFlow mode either completes with valid credentials or fails with preserved page-level evidence.

## Common Issues

`npm run build` cannot find `package.json`: run npm commands from `frontend/`.

`npm.ps1` is blocked by PowerShell policy: use `npm.cmd run build`.

`tsc` is not found: run `npm install` inside `frontend/`.

Vite reports `node:fs/promises` does not export `constants`: an old Node runtime is first in `PATH`. Run `where.exe node` and ensure Node 20+ appears before editor-bundled runtimes such as Pulsar.

`latexmk` cannot find Perl on Windows: install Strawberry Perl and open a new terminal so `perl -v` succeeds.

`main.tex` still looks like escaped Markdown or raw LaTeX commands: install Pandoc and confirm `pandoc --version` works in the backend terminal, then regenerate LaTeX for the job.

Missing SiliconFlow key: keep `OCR_PROVIDER=mock` and `REPAIR_PROVIDER=mock` for local tests, or set a real key in `backend/.env`.

## Contributor Notes

Before writing code, read `memory-bank/architecture.md` and `memory-bank/design-document.md`. After each major milestone, update `memory-bank/progress.md` and `memory-bank/architecture.md`.
