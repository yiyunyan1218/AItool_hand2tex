from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Literal

import fitz
from fastapi import APIRouter, Depends, HTTPException, Request, status
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel
from starlette.datastructures import UploadFile as StarletteUploadFile

from backend.schemas.job import InputType
from backend.services.job_store import JobStore
from backend.services.page_service import PageProcessingError, prepare_pages_for_job


MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_PDF_PAGES = 5
SUPPORTED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
SUPPORTED_PDF_SUFFIXES = {".pdf"}

router = APIRouter(prefix="/api", tags=["upload"])


class UploadResponse(BaseModel):
    job_id: str
    original_filename: str
    input_type: InputType
    page_count: int
    status: Literal["uploaded"]


def get_job_store() -> JobStore:
    return JobStore()


@router.post("/upload", response_model=UploadResponse)
async def upload_file(
    request: Request,
    job_store: JobStore = Depends(get_job_store),
) -> UploadResponse:
    upload = await _read_single_upload(request)
    original_filename = _safe_original_filename(upload.filename)
    suffix = Path(original_filename).suffix.lower()
    data = await upload.read()

    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Uploaded file exceeds the 20MB limit.",
        )

    input_type, page_count = _validate_upload_payload(data, suffix)
    metadata = job_store.create_job(
        original_filename=original_filename,
        input_type=input_type,
        page_count=page_count,
    )

    input_path = job_store.job_dir(metadata.job_id) / "input" / f"original{suffix}"
    input_path.write_bytes(data)

    try:
        prepare_pages_for_job(job_store, metadata.job_id)
    except PageProcessingError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    return UploadResponse(
        job_id=metadata.job_id,
        original_filename=original_filename,
        input_type=input_type,
        page_count=page_count,
        status=metadata.status.value,
    )


async def _read_single_upload(request: Request) -> StarletteUploadFile:
    form = await request.form()
    uploads = [
        value
        for _, value in form.multi_items()
        if isinstance(value, StarletteUploadFile)
    ]

    if len(uploads) != 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload exactly one file.",
        )

    return uploads[0]


def _safe_original_filename(filename: str | None) -> str:
    safe_name = Path(filename or "").name
    if not safe_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must include a filename.",
        )
    return safe_name


def _validate_upload_payload(data: bytes, suffix: str) -> tuple[InputType, int]:
    if suffix in SUPPORTED_IMAGE_SUFFIXES:
        _validate_image(data)
        return "image", 1

    if suffix in SUPPORTED_PDF_SUFFIXES:
        return "pdf", _validate_pdf_page_count(data)

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Unsupported file format. Use png, jpg, jpeg, webp, or pdf.",
    )


def _validate_image(data: bytes) -> None:
    try:
        with Image.open(BytesIO(data)) as image:
            image.verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image is invalid or corrupted.",
        ) from exc


def _validate_pdf_page_count(data: bytes) -> int:
    try:
        with fitz.open(stream=data, filetype="pdf") as document:
            page_count = document.page_count
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF is invalid or corrupted.",
        ) from exc

    if page_count < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF has no pages.",
        )

    if page_count > MAX_PDF_PAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF exceeds the 5-page limit.",
        )

    return page_count
