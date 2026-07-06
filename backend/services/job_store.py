from __future__ import annotations

import json
import re
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from backend.schemas.job import InputType, JobMetadata, JobStatus, utc_now


JOB_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
TASK_SUBDIRECTORIES = ("input", "pages", "ocr", "outputs", "logs", "repair")


class JobStoreError(Exception):
    """Base exception for job storage failures."""


class InvalidJobIdError(JobStoreError, ValueError):
    """Raised when a job_id is empty, unsafe, or path-like."""


class JobAlreadyExistsError(JobStoreError, FileExistsError):
    """Raised when creating a job would overwrite an existing job."""


class JobNotFoundError(JobStoreError, FileNotFoundError):
    """Raised when a job directory or job.json cannot be found."""


class JobStore:
    def __init__(self, storage_root: Path | str = Path("backend/storage")):
        self.storage_root = Path(storage_root)

    def create_job(
        self,
        *,
        job_id: str | None = None,
        original_filename: str | None = None,
        input_type: InputType = "unknown",
        page_count: int | None = None,
    ) -> JobMetadata:
        safe_job_id = self._new_job_id() if job_id is None else self._validate_job_id(job_id)
        job_dir = self.job_dir(safe_job_id)

        if job_dir.exists():
            raise JobAlreadyExistsError(f"Job already exists: {safe_job_id}")

        job_dir.mkdir(parents=True)
        for subdirectory in TASK_SUBDIRECTORIES:
            (job_dir / subdirectory).mkdir()

        metadata = JobMetadata(
            job_id=safe_job_id,
            original_filename=original_filename,
            input_type=input_type,
            page_count=page_count,
        )
        self.write_job(metadata)
        return metadata

    def read_job(self, job_id: str) -> JobMetadata:
        job_file = self.job_file(job_id)
        if not job_file.exists():
            raise JobNotFoundError(f"Missing job metadata: {job_file}")

        try:
            return JobMetadata.model_validate_json(job_file.read_text(encoding="utf-8"))
        except (ValidationError, json.JSONDecodeError) as exc:
            raise JobStoreError(f"Invalid job metadata: {job_file}") from exc

    def write_job(self, metadata: JobMetadata) -> JobMetadata:
        safe_job_id = self._validate_job_id(metadata.job_id)
        job_dir = self.job_dir(safe_job_id)
        if not job_dir.exists():
            raise JobNotFoundError(f"Missing job directory: {job_dir}")

        updated_metadata = metadata.model_copy(update={"updated_at": utc_now()})
        job_file = job_dir / "job.json"
        job_file.write_text(
            updated_metadata.model_dump_json(indent=2),
            encoding="utf-8",
        )
        return updated_metadata

    def update_status(
        self,
        job_id: str,
        status: JobStatus | str,
        *,
        error_summary: str | None = None,
    ) -> JobMetadata:
        metadata = self.read_job(job_id)
        try:
            next_status = JobStatus(status)
        except ValueError as exc:
            raise ValueError(f"Invalid job status: {status}") from exc

        return self.write_job(
            metadata.model_copy(
                update={
                    "status": next_status,
                    "error_summary": error_summary,
                }
            )
        )

    def update_outputs(self, job_id: str, outputs: dict[str, str]) -> JobMetadata:
        metadata = self.read_job(job_id)
        merged_outputs = {**metadata.outputs, **outputs}
        return self.write_job(metadata.model_copy(update={"outputs": merged_outputs}))

    def job_dir(self, job_id: str) -> Path:
        safe_job_id = self._validate_job_id(job_id)
        return self.storage_root / safe_job_id

    def job_file(self, job_id: str) -> Path:
        return self.job_dir(job_id) / "job.json"

    def _new_job_id(self) -> str:
        while True:
            job_id = f"job_{uuid4().hex}"
            if not self.job_dir(job_id).exists():
                return job_id

    @staticmethod
    def _validate_job_id(job_id: str) -> str:
        if not JOB_ID_PATTERN.fullmatch(job_id):
            raise InvalidJobIdError(f"Invalid job_id: {job_id!r}")
        return job_id
