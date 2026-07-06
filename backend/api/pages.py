from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse

from backend.api.upload import get_job_store
from backend.schemas.page import PageAssetResponse, PageListResponse
from backend.services.job_store import JobNotFoundError, JobStore
from backend.services.page_service import (
    PageImageNotFoundError,
    get_page_image_path,
    list_page_assets,
)


router = APIRouter(prefix="/api", tags=["pages"])


@router.get("/jobs/{job_id}/pages", response_model=PageListResponse)
def list_job_pages(job_id: str, job_store: JobStore = Depends(get_job_store)) -> PageListResponse:
    try:
        pages = list_page_assets(job_store, job_id)
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        ) from exc

    return PageListResponse(
        job_id=job_id,
        pages=[
            PageAssetResponse(
                page_id=page.page_id,
                page_number=page.page_number,
                original_url=f"/api/jobs/{job_id}/pages/{page.page_number}/original",
                processed_url=f"/api/jobs/{job_id}/pages/{page.page_number}/processed",
            )
            for page in pages
        ],
    )


@router.get("/jobs/{job_id}/pages/{page_number}/{variant}")
def get_job_page_image(
    job_id: str,
    page_number: int,
    variant: Literal["original", "processed"],
    job_store: JobStore = Depends(get_job_store),
) -> FileResponse:
    try:
        image_path = get_page_image_path(job_store, job_id, page_number, variant)
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        ) from exc
    except PageImageNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Page image not found.",
        ) from exc

    return FileResponse(image_path, media_type="image/png")
