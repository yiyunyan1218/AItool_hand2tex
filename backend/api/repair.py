from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from backend.api.upload import get_job_store
from backend.services.job_store import JobNotFoundError, JobStore
from backend.services.repair_service import RepairError, repair_job


router = APIRouter(prefix="/api", tags=["repair"])


class RepairResponse(BaseModel):
    job_id: str
    success: bool
    repair_rounds: int
    final_compile_success: bool
    history_path: str
    error_summary: str | None


@router.post("/repair/{job_id}", response_model=RepairResponse)
def repair_latex(job_id: str, job_store: JobStore = Depends(get_job_store)) -> RepairResponse:
    try:
        result = repair_job(job_store, job_id)
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        ) from exc
    except RepairError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return RepairResponse(
        job_id=result.job_id,
        success=result.success,
        repair_rounds=result.repair_rounds,
        final_compile_success=result.final_compile_success,
        history_path=result.history_path,
        error_summary=result.error_summary,
    )
