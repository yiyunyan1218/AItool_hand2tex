from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from backend.schemas.job import JobStatus
from backend.services.job_store import JobStore


class ExportError(Exception):
    """Raised when export or download cannot be completed."""


class UnknownFileKeyError(ExportError, ValueError):
    """Raised when a requested download key is not whitelisted."""


class ExportFileNotFoundError(ExportError, FileNotFoundError):
    """Raised when a whitelisted artifact does not exist for the job."""


@dataclass(frozen=True)
class OutputFile:
    key: str
    label: str
    path: str
    exists: bool
    download_url: str


@dataclass(frozen=True)
class ExportZipResult:
    job_id: str
    zip_path: str
    included_files: list[str]


DOWNLOAD_FILE_KEYS: dict[str, tuple[str, str, str]] = {
    "pdf": ("outputs/output.pdf", "PDF", "application/pdf"),
    "tex": ("outputs/main.tex", "LaTeX", "application/x-tex"),
    "zip": ("outputs/export.zip", "ZIP", "application/zip"),
    "json": ("outputs/structured.json", "Structured JSON", "application/json"),
    "md": ("outputs/faithful.md", "Markdown", "text/markdown"),
    "log": ("logs/compile.log", "Compile Log", "text/plain"),
}

ZIP_ARTIFACTS: tuple[tuple[str, str], ...] = (
    ("outputs/ocr_raw.json", "ocr_raw.json"),
    ("outputs/structured.json", "structured.json"),
    ("outputs/faithful.md", "faithful.md"),
    ("outputs/main.tex", "main.tex"),
    ("outputs/output.pdf", "output.pdf"),
    ("logs/compile.log", "compile.log"),
    ("repair/repair_history.json", "repair_history.json"),
)


def list_output_files(job_store: JobStore, job_id: str) -> list[OutputFile]:
    job_store.read_job(job_id)
    files: list[OutputFile] = []
    for key, (relative_path, label, _media_type) in DOWNLOAD_FILE_KEYS.items():
        artifact_path = _artifact_path(job_store, job_id, relative_path)
        files.append(
            OutputFile(
                key=key,
                label=label,
                path=relative_path,
                exists=artifact_path.exists(),
                download_url=f"/api/files/{job_id}/{key}",
            )
        )
    return files


def resolve_download_file(job_store: JobStore, job_id: str, file_key: str) -> tuple[Path, str, str]:
    job_store.read_job(job_id)
    if file_key not in DOWNLOAD_FILE_KEYS:
        raise UnknownFileKeyError(f"Unknown file key: {file_key}")

    relative_path, label, media_type = DOWNLOAD_FILE_KEYS[file_key]
    artifact_path = _artifact_path(job_store, job_id, relative_path)
    if not artifact_path.exists() or not artifact_path.is_file():
        raise ExportFileNotFoundError(f"File is not available for key: {file_key}")

    filename = artifact_path.name
    return artifact_path, filename, media_type


def export_job_zip(job_store: JobStore, job_id: str) -> ExportZipResult:
    job_store.read_job(job_id)
    job_store.update_status(job_id, JobStatus.EXPORTING, error_summary=None)

    zip_path = _artifact_path(job_store, job_id, "outputs/export.zip")
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    included_files: list[str] = []

    with ZipFile(zip_path, mode="w", compression=ZIP_DEFLATED) as archive:
        for relative_path, archive_name in ZIP_ARTIFACTS:
            artifact_path = _artifact_path(job_store, job_id, relative_path)
            if artifact_path.exists() and artifact_path.is_file():
                archive.write(artifact_path, arcname=archive_name)
                included_files.append(archive_name)

    job_store.update_outputs(job_id, {"zip": "outputs/export.zip"})
    metadata = job_store.read_job(job_id)
    job_store.write_job(
        metadata.model_copy(
            update={
                "status": JobStatus.EXPORTING,
                "error_summary": None,
            }
        )
    )

    return ExportZipResult(
        job_id=job_id,
        zip_path="outputs/export.zip",
        included_files=included_files,
    )


def _artifact_path(job_store: JobStore, job_id: str, relative_path: str) -> Path:
    job_dir = job_store.job_dir(job_id).resolve()
    artifact_path = (job_dir / relative_path).resolve()
    if not artifact_path.is_relative_to(job_dir):
        raise ExportError("Resolved artifact path escaped the job directory.")
    return artifact_path
