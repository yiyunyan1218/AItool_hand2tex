from datetime import datetime, timezone
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class JobStatus(StrEnum):
    UPLOADED = "uploaded"
    PREPROCESSING = "preprocessing"
    RECOGNIZING = "recognizing"
    STRUCTURING = "structuring"
    GENERATING_MARKDOWN = "generating_markdown"
    GENERATING_LATEX = "generating_latex"
    COMPILING = "compiling"
    REPAIRING = "repairing"
    EXPORTING = "exporting"
    COMPLETED = "completed"
    FAILED = "failed"


InputType = Literal["image", "pdf", "unknown"]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class JobMetadata(BaseModel):
    job_id: str
    original_filename: str | None = None
    input_type: InputType = "unknown"
    page_count: int | None = None
    status: JobStatus = JobStatus.UPLOADED
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    error_summary: str | None = None
    repair_rounds: int = 0
    compile_duration_seconds: float | None = None
    outputs: dict[str, str] = Field(default_factory=dict)
