from __future__ import annotations

import json
from dataclasses import dataclass

from backend.schemas.job import JobStatus
from backend.services.job_store import JobStore
from backend.services.latex_service import LatexGenerationError, generate_main_tex
from backend.services.markdown_service import generate_faithful_markdown


class DocumentGenerationError(Exception):
    """Raised when Markdown or LaTeX generation cannot complete."""


@dataclass(frozen=True)
class DocumentGenerationResult:
    job_id: str
    markdown_path: str
    tex_path: str
    warnings: list[str]


def generate_documents(job_store: JobStore, job_id: str) -> DocumentGenerationResult:
    job_dir = job_store.job_dir(job_id)
    structured_path = job_dir / "outputs" / "structured.json"
    if not structured_path.exists():
        message = "Missing structured.json; run recognition before document generation."
        job_store.update_status(job_id, JobStatus.FAILED, error_summary=message)
        raise DocumentGenerationError(message)

    try:
        document = json.loads(structured_path.read_text(encoding="utf-8"))
        job_store.update_status(job_id, JobStatus.GENERATING_MARKDOWN, error_summary=None)
        markdown, markdown_warnings = generate_faithful_markdown(document)
        markdown_path = job_dir / "outputs" / "faithful.md"
        markdown_path.write_text(markdown, encoding="utf-8")

        job_store.update_status(job_id, JobStatus.GENERATING_LATEX, error_summary=None)
        latex, latex_warnings = generate_main_tex(document, markdown=markdown)
        tex_path = job_dir / "outputs" / "main.tex"
        tex_path.write_text(latex, encoding="utf-8")

        warnings = markdown_warnings + latex_warnings
        error_summary = None
        if warnings:
            error_summary = "Generation warnings: " + "; ".join(warnings[:8])

        job_store.update_outputs(
            job_id,
            {
                "md": "outputs/faithful.md",
                "tex": "outputs/main.tex",
            },
        )
        job_store.update_status(
            job_id,
            JobStatus.GENERATING_LATEX,
            error_summary=error_summary,
        )
    except (OSError, json.JSONDecodeError, LatexGenerationError) as exc:
        message = f"Document generation failed: {exc}"
        job_store.update_status(job_id, JobStatus.FAILED, error_summary=message)
        raise DocumentGenerationError(message) from exc

    return DocumentGenerationResult(
        job_id=job_id,
        markdown_path="outputs/faithful.md",
        tex_path="outputs/main.tex",
        warnings=warnings,
    )
