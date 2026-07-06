from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from backend.api.upload import get_job_store
from backend.services.compile_service import CompileError, compile_latex
from backend.services.job_store import JobNotFoundError, JobStore


router = APIRouter(prefix="/api", tags=["compile"])


class CompileResponse(BaseModel):
    job_id: str
    success: bool
    pdf_path: str | None
    log_path: str
    error_summary: str | None
    duration_seconds: float


@router.post("/compile/{job_id}", response_model=CompileResponse)
def compile_pdf(job_id: str, job_store: JobStore = Depends(get_job_store)) -> CompileResponse:
    try:
        result = compile_latex(job_store, job_id)
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        ) from exc
    except CompileError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return CompileResponse(
        job_id=result.job_id,
        success=result.success,
        pdf_path=result.pdf_path,
        log_path=result.log_path,
        error_summary=result.error_summary,
        duration_seconds=result.duration_seconds,
    )
