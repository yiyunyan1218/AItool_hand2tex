from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from backend.api.upload import get_job_store
from backend.schemas.job import JobMetadata
from backend.services.job_store import JobNotFoundError, JobStore


router = APIRouter(prefix="/api", tags=["jobs"])


@router.get("/jobs/{job_id}", response_model=JobMetadata)
def get_job(job_id: str, job_store: JobStore = Depends(get_job_store)) -> JobMetadata:
    try:
        return job_store.read_job(job_id)
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        ) from exc
