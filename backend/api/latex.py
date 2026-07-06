from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from backend.api.upload import get_job_store
from backend.services.generation_service import (
    DocumentGenerationError,
    generate_documents,
)
from backend.services.job_store import JobNotFoundError, JobStore


router = APIRouter(prefix="/api", tags=["latex"])


class LatexGenerationResponse(BaseModel):
    job_id: str
    status: Literal["generating_latex"]
    markdown_path: str
    tex_path: str
    warnings: list[str]


@router.post("/latex/{job_id}", response_model=LatexGenerationResponse)
def generate_latex(job_id: str, job_store: JobStore = Depends(get_job_store)) -> LatexGenerationResponse:
    try:
        result = generate_documents(job_store, job_id)
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        ) from exc
    except DocumentGenerationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return LatexGenerationResponse(
        job_id=result.job_id,
        status="generating_latex",
        markdown_path=result.markdown_path,
        tex_path=result.tex_path,
        warnings=result.warnings,
    )
