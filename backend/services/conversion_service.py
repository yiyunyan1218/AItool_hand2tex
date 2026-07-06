from __future__ import annotations

from dataclasses import dataclass

from backend.schemas.job import JobStatus
from backend.services.compile_service import CompileError, compile_latex
from backend.services.export_service import ExportError, export_job_zip
from backend.services.generation_service import DocumentGenerationError, generate_documents
from backend.services.job_store import JobStore
from backend.services.recognition_service import RecognitionError, recognize_job
from backend.services.repair_service import RepairError, repair_job


class ConversionError(Exception):
    """Raised when a conversion task cannot be started or completed."""


@dataclass(frozen=True)
class ConversionResult:
    job_id: str
    status: JobStatus
    success: bool
    error_summary: str | None


ACTIVE_CONVERSION_STATUSES = {
    JobStatus.RECOGNIZING,
    JobStatus.STRUCTURING,
    JobStatus.GENERATING_MARKDOWN,
    JobStatus.GENERATING_LATEX,
    JobStatus.COMPILING,
    JobStatus.REPAIRING,
    JobStatus.EXPORTING,
}


def start_conversion(job_store: JobStore, job_id: str) -> None:
    metadata = job_store.read_job(job_id)
    if metadata.status in ACTIVE_CONVERSION_STATUSES:
        raise ConversionError(f"Job is already active: {metadata.status.value}")

    job_store.update_status(job_id, JobStatus.RECOGNIZING, error_summary=None)


def run_conversion_pipeline(job_store: JobStore, job_id: str) -> ConversionResult:
    try:
        recognize_job(job_store, job_id)
        generate_documents(job_store, job_id)
        compile_result = compile_latex(job_store, job_id)

        if not compile_result.success:
            repair_result = repair_job(job_store, job_id)
            if not repair_result.success:
                return _finish_failed(
                    job_store,
                    job_id,
                    repair_result.error_summary or "Automatic repair failed.",
                )

        export_job_zip(job_store, job_id)
        metadata = job_store.read_job(job_id)
        job_store.write_job(
            metadata.model_copy(
                update={
                    "status": JobStatus.COMPLETED,
                    "error_summary": None,
                }
            )
        )
        return ConversionResult(
            job_id=job_id,
            status=JobStatus.COMPLETED,
            success=True,
            error_summary=None,
        )
    except (
        RecognitionError,
        DocumentGenerationError,
        CompileError,
        RepairError,
        ExportError,
        OSError,
    ) as exc:
        return _finish_failed(job_store, job_id, str(exc))


def _finish_failed(job_store: JobStore, job_id: str, error_summary: str) -> ConversionResult:
    job_store.update_status(job_id, JobStatus.FAILED, error_summary=error_summary)
    return ConversionResult(
        job_id=job_id,
        status=JobStatus.FAILED,
        success=False,
        error_summary=error_summary,
    )
