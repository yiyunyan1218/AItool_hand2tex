from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel

from backend.api.upload import get_job_store
from backend.schemas.job import JobStatus
from backend.services.conversion_service import (
    ConversionError,
    run_conversion_pipeline,
    start_conversion,
)
from backend.services.job_store import JobNotFoundError, JobStore


router = APIRouter(prefix="/api", tags=["convert"])


class ConvertResponse(BaseModel):
    job_id: str
    status: JobStatus
    message: str


@router.post("/convert/{job_id}", response_model=ConvertResponse)
def convert_job(
    job_id: str,
    background_tasks: BackgroundTasks,
    job_store: JobStore = Depends(get_job_store),
) -> ConvertResponse:
    try:
        start_conversion(job_store, job_id)
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        ) from exc
    except ConversionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    background_tasks.add_task(run_conversion_pipeline, job_store, job_id)
    metadata = job_store.read_job(job_id)
    return ConvertResponse(
        job_id=metadata.job_id,
        status=metadata.status,
        message="Conversion started.",
    )
