from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from backend.schemas.job import JobStatus
from backend.services.compile_service import compile_latex
from backend.services.job_store import JobStore
from backend.services.repair_provider import RepairProvider, get_repair_provider


class RepairError(Exception):
    """Raised when automatic LaTeX repair cannot start."""


@dataclass(frozen=True)
class RepairResult:
    job_id: str
    success: bool
    repair_rounds: int
    final_compile_success: bool
    history_path: str
    error_summary: str | None


def repair_job(
    job_store: JobStore,
    job_id: str,
    *,
    provider: RepairProvider | None = None,
    max_attempts: int = 3,
) -> RepairResult:
    active_provider = provider or get_repair_provider()
    job_dir = job_store.job_dir(job_id)
    tex_path = job_dir / "outputs" / "main.tex"
    log_path = job_dir / "logs" / "compile.log"
    history_path = job_dir / "repair" / "repair_history.json"

    if not tex_path.exists():
        message = "Missing main.tex; generate LaTeX before repair."
        job_store.update_status(job_id, JobStatus.FAILED, error_summary=message)
        raise RepairError(message)

    initial_tex = tex_path.read_text(encoding="utf-8")
    compile_log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    attempts: list[dict[str, Any]] = []
    final_summary: str | None = None

    for attempt_number in range(1, max_attempts + 1):
        job_store.update_status(job_id, JobStatus.REPAIRING, error_summary=None)
        current_tex = tex_path.read_text(encoding="utf-8")
        candidate = active_provider.repair(
            tex=current_tex,
            compile_log=compile_log,
            attempt=attempt_number,
        )
        attempt_record: dict[str, Any] = {
            "round": attempt_number,
            "success": False,
            "error_summary": None,
            "model": candidate.model,
            "provider": active_provider.name,
            "summary": candidate.summary,
            "changed_files": [],
            "rejected": False,
        }

        validation_error = _validate_repair(initial_tex, candidate.tex)
        if validation_error:
            final_summary = validation_error
            attempt_record.update(
                {
                    "error_summary": validation_error,
                    "rejected": True,
                }
            )
            attempts.append(attempt_record)
            _write_history(job_id, attempts, "rejected", history_path)
            _write_repair_metadata(
                job_store,
                job_id,
                repair_rounds=attempt_number,
                status=JobStatus.FAILED,
                error_summary=validation_error,
            )
            return RepairResult(
                job_id=job_id,
                success=False,
                repair_rounds=attempt_number,
                final_compile_success=False,
                history_path="repair/repair_history.json",
                error_summary=validation_error,
            )

        snapshot_path = job_dir / "repair" / f"main_attempt_{attempt_number:03d}.tex"
        snapshot_path.write_text(candidate.tex, encoding="utf-8")
        tex_path.write_text(candidate.tex, encoding="utf-8")
        attempt_record["changed_files"] = [
            "outputs/main.tex",
            f"repair/main_attempt_{attempt_number:03d}.tex",
        ]

        compile_result = compile_latex(job_store, job_id)
        attempt_record["success"] = compile_result.success
        attempt_record["error_summary"] = compile_result.error_summary
        attempts.append(attempt_record)

        if compile_result.success:
            _write_history(job_id, attempts, "repaired", history_path)
            _write_repair_metadata(
                job_store,
                job_id,
                repair_rounds=attempt_number,
                status=JobStatus.COMPILING,
                error_summary=None,
            )
            return RepairResult(
                job_id=job_id,
                success=True,
                repair_rounds=attempt_number,
                final_compile_success=True,
                history_path="repair/repair_history.json",
                error_summary=None,
            )

        final_summary = compile_result.error_summary
        compile_log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""

    _write_history(job_id, attempts, "failed_after_3_attempts", history_path)
    _write_repair_metadata(
        job_store,
        job_id,
        repair_rounds=max_attempts,
        status=JobStatus.FAILED,
        error_summary=final_summary or "Automatic repair failed after 3 attempts.",
    )
    return RepairResult(
        job_id=job_id,
        success=False,
        repair_rounds=max_attempts,
        final_compile_success=False,
        history_path="repair/repair_history.json",
        error_summary=final_summary,
    )


def _validate_repair(original_tex: str, candidate_tex: str) -> str | None:
    if not candidate_tex.strip():
        return "Repair rejected: candidate main.tex is empty."

    if len(candidate_tex) < max(32, int(len(original_tex) * 0.5)):
        return "Repair rejected: candidate removed too much original content."

    original_tokens = _semantic_tokens(original_tex)
    if original_tokens:
        preserved = [token for token in original_tokens if token in candidate_tex.lower()]
        if len(preserved) / len(original_tokens) < 0.7:
            return "Repair rejected: candidate does not preserve enough original text."

    return None


def _semantic_tokens(tex: str) -> list[str]:
    without_commands = re.sub(r"\\[A-Za-z]+", " ", tex)
    tokens = re.findall(r"[A-Za-z0-9_]{4,}", without_commands.lower())
    ignored = {"documentclass", "begin", "document", "end", "usepackage"}
    unique_tokens = []
    for token in tokens:
        if token not in ignored and token not in unique_tokens:
            unique_tokens.append(token)
    return unique_tokens


def _write_history(
    job_id: str,
    attempts: list[dict[str, Any]],
    final_status: str,
    history_path,
) -> None:
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text(
        json.dumps(
            {
                "job_id": job_id,
                "attempts": attempts,
                "final_status": final_status,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def _write_repair_metadata(
    job_store: JobStore,
    job_id: str,
    *,
    repair_rounds: int,
    status: JobStatus,
    error_summary: str | None,
) -> None:
    metadata = job_store.read_job(job_id)
    outputs = {**metadata.outputs, "repair_history": "repair/repair_history.json"}
    job_store.write_job(
        metadata.model_copy(
            update={
                "status": status,
                "repair_rounds": repair_rounds,
                "error_summary": error_summary,
                "outputs": outputs,
            }
        )
    )
