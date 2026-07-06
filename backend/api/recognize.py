from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from backend.api.upload import get_job_store
from backend.services.job_store import JobNotFoundError, JobStore
from backend.services.recognition_service import RecognitionError, recognize_job


router = APIRouter(prefix="/api", tags=["recognize"])


class RecognizeResponse(BaseModel):
    job_id: str
    status: Literal["structuring"]
    ocr_raw_path: str
    structured_path: str
    page_count: int
    language: str


@router.post("/recognize/{job_id}", response_model=RecognizeResponse)
def recognize(job_id: str, job_store: JobStore = Depends(get_job_store)) -> RecognizeResponse:
    try:
        structured = recognize_job(job_store, job_id)
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        ) from exc
    except RecognitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return RecognizeResponse(
        job_id=job_id,
        status="structuring",
        ocr_raw_path="outputs/ocr_raw.json",
        structured_path="outputs/structured.json",
        page_count=len(structured.pages),
        language=structured.language,
    )
