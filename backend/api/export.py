from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.api.upload import get_job_store
from backend.services.export_service import (
    ExportFileNotFoundError,
    OutputFile,
    UnknownFileKeyError,
    export_job_zip,
    list_output_files,
    resolve_download_file,
)
from backend.services.job_store import JobNotFoundError, JobStore


router = APIRouter(prefix="/api", tags=["export"])


class OutputFileResponse(BaseModel):
    key: str
    label: str
    path: str
    exists: bool
    download_url: str


class OutputFileListResponse(BaseModel):
    job_id: str
    files: list[OutputFileResponse]


class ExportResponse(BaseModel):
    job_id: str
    zip_path: str
    included_files: list[str]


@router.get("/jobs/{job_id}/files", response_model=OutputFileListResponse)
def get_output_files(
    job_id: str,
    job_store: JobStore = Depends(get_job_store),
) -> OutputFileListResponse:
    try:
        files = list_output_files(job_store, job_id)
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        ) from exc

    return OutputFileListResponse(
        job_id=job_id,
        files=[_to_file_response(file) for file in files],
    )


@router.post("/export/{job_id}", response_model=ExportResponse)
def export_zip(job_id: str, job_store: JobStore = Depends(get_job_store)) -> ExportResponse:
    try:
        result = export_job_zip(job_store, job_id)
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        ) from exc

    return ExportResponse(
        job_id=result.job_id,
        zip_path=result.zip_path,
        included_files=result.included_files,
    )


@router.get("/files/{job_id}/{file_key}")
def download_file(
    job_id: str,
    file_key: str,
    job_store: JobStore = Depends(get_job_store),
) -> FileResponse:
    try:
        artifact_path, filename, media_type = resolve_download_file(
            job_store,
            job_id,
            file_key,
        )
    except JobNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        ) from exc
    except UnknownFileKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unknown file key.",
        ) from exc
    except ExportFileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File is not available for this job.",
        ) from exc

    return FileResponse(
        path=artifact_path,
        media_type=media_type,
        filename=filename,
    )


def _to_file_response(file: OutputFile) -> OutputFileResponse:
    return OutputFileResponse(
        key=file.key,
        label=file.label,
        path=file.path,
        exists=file.exists,
        download_url=file.download_url,
    )
