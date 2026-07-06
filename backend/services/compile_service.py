from __future__ import annotations

import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from backend.schemas.job import JobStatus
from backend.services.job_store import JobStore


class CompileError(Exception):
    """Raised when a compile request cannot be executed."""


@dataclass(frozen=True)
class CompileResult:
    job_id: str
    success: bool
    pdf_path: str | None
    log_path: str
    error_summary: str | None
    duration_seconds: float


def compile_latex(job_store: JobStore, job_id: str, *, timeout_seconds: int = 60) -> CompileResult:
    job_dir = job_store.job_dir(job_id)
    outputs_dir = job_dir / "outputs"
    logs_dir = job_dir / "logs"
    tex_path = outputs_dir / "main.tex"
    log_path = logs_dir / "compile.log"

    if not tex_path.exists():
        message = "Missing main.tex; generate LaTeX before compiling."
        _write_log(log_path, message)
        _write_compile_metadata(
            job_store,
            job_id,
            status=JobStatus.FAILED,
            duration_seconds=0.0,
            error_summary=message,
        )
        raise CompileError(message)

    latexmk = shutil.which("latexmk")
    xelatex = shutil.which("xelatex")
    if not latexmk or not xelatex:
        message = "Missing XeLaTeX or latexmk. Install a LaTeX distribution with xelatex and latexmk."
        _write_log(log_path, message)
        _write_compile_metadata(
            job_store,
            job_id,
            status=JobStatus.FAILED,
            duration_seconds=0.0,
            error_summary=message,
        )
        raise CompileError(message)

    job_store.update_status(job_id, JobStatus.COMPILING, error_summary=None)
    started_at = time.monotonic()
    command = [
        latexmk,
        "-xelatex",
        "-interaction=nonstopmode",
        "-halt-on-error",
        "-file-line-error",
        "main.tex",
    ]

    try:
        completed = subprocess.run(
            command,
            cwd=outputs_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            check=False,
        )
        duration_seconds = round(time.monotonic() - started_at, 3)
        combined_log = _format_compile_log(command, completed.stdout, completed.stderr)
        _write_log(log_path, combined_log)

        generated_pdf = outputs_dir / "main.pdf"
        output_pdf = outputs_dir / "output.pdf"
        success = completed.returncode == 0 and generated_pdf.exists()
        if success:
            shutil.copyfile(generated_pdf, output_pdf)
            job_store.update_outputs(
                job_id,
                {
                    "pdf": "outputs/output.pdf",
                    "log": "logs/compile.log",
                },
            )
            _write_compile_metadata(
                job_store,
                job_id,
                status=JobStatus.COMPILING,
                duration_seconds=duration_seconds,
                error_summary=None,
            )
            return CompileResult(
                job_id=job_id,
                success=True,
                pdf_path="outputs/output.pdf",
                log_path="logs/compile.log",
                error_summary=None,
                duration_seconds=duration_seconds,
            )

        error_summary = _extract_error_summary(combined_log)
        job_store.update_outputs(job_id, {"log": "logs/compile.log"})
        _write_compile_metadata(
            job_store,
            job_id,
            status=JobStatus.FAILED,
            duration_seconds=duration_seconds,
            error_summary=error_summary,
        )
        return CompileResult(
            job_id=job_id,
            success=False,
            pdf_path=None,
            log_path="logs/compile.log",
            error_summary=error_summary,
            duration_seconds=duration_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        duration_seconds = round(time.monotonic() - started_at, 3)
        partial_log = _format_compile_log(
            command,
            _decode_timeout_output(exc.stdout),
            _decode_timeout_output(exc.stderr),
        )
        message = f"LaTeX compilation timed out after {timeout_seconds} seconds."
        _write_log(log_path, partial_log + "\n" + message)
        job_store.update_outputs(job_id, {"log": "logs/compile.log"})
        _write_compile_metadata(
            job_store,
            job_id,
            status=JobStatus.FAILED,
            duration_seconds=duration_seconds,
            error_summary=message,
        )
        return CompileResult(
            job_id=job_id,
            success=False,
            pdf_path=None,
            log_path="logs/compile.log",
            error_summary=message,
            duration_seconds=duration_seconds,
        )


def _write_compile_metadata(
    job_store: JobStore,
    job_id: str,
    *,
    status: JobStatus,
    duration_seconds: float,
    error_summary: str | None,
) -> None:
    metadata = job_store.read_job(job_id)
    job_store.write_job(
        metadata.model_copy(
            update={
                "status": status,
                "compile_duration_seconds": duration_seconds,
                "error_summary": error_summary,
            }
        )
    )


def _format_compile_log(command: list[str], stdout: str, stderr: str) -> str:
    command_text = " ".join(command)
    return f"$ {command_text}\n\n[stdout]\n{stdout}\n\n[stderr]\n{stderr}\n"


def _write_log(log_path: Path, content: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(content, encoding="utf-8")


def _extract_error_summary(log_text: str) -> str:
    for line in log_text.splitlines():
        stripped = line.strip()
        if (
            stripped.startswith("!")
            or "LaTeX Error" in stripped
            or "Undefined control sequence" in stripped
            or "Emergency stop" in stripped
            or "Fatal error" in stripped
            or "MiKTeX could not find" in stripped
            or "Make sure 'perl' is installed" in stripped
            or "did not succeed for the following reason" in stripped
        ):
            return stripped[:500]
    return "LaTeX compilation failed. See logs/compile.log for details."


def _decode_timeout_output(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value
