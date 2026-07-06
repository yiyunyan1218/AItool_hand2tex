from __future__ import annotations

import json
from typing import Any

from backend.schemas.job import JobStatus
from backend.schemas.document import StructuredDocument
from backend.services.job_store import JobStore
from backend.services.ocr_provider import OCRProvider, get_ocr_provider
from backend.services.page_service import list_page_assets
from backend.services.structure_service import build_structured_document


class RecognitionError(Exception):
    """Raised when OCR or structure generation cannot complete."""


def recognize_job(
    job_store: JobStore,
    job_id: str,
    provider: OCRProvider | None = None,
) -> StructuredDocument:
    active_provider = provider or get_ocr_provider()
    pages = list_page_assets(job_store, job_id)
    if not pages:
        message = "No processed page images are available for OCR."
        job_store.update_status(job_id, JobStatus.FAILED, error_summary=message)
        raise RecognitionError(message)

    metadata = job_store.update_status(job_id, JobStatus.RECOGNIZING, error_summary=None)
    job_dir = job_store.job_dir(job_id)
    raw_pages: list[dict[str, Any]] = []

    try:
        for page in pages:
            try:
                raw_page = active_provider.recognize_page(page)
            except Exception as exc:
                raw_page = {
                    "provider": active_provider.name,
                    "page_id": page.page_id,
                    "page_number": page.page_number,
                    "processed_image_path": page.processed_path,
                    "error": str(exc),
                    "blocks": [],
                }
                raw_pages.append(raw_page)
                page_raw_path = job_dir / "ocr" / f"page_{page.page_number:03d}_raw.json"
                page_raw_path.write_text(
                    json.dumps(raw_page, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                _write_partial_aggregate(job_store, job_id, active_provider.name, raw_pages)
                raise

            raw_pages.append(raw_page)
            page_raw_path = job_dir / "ocr" / f"page_{page.page_number:03d}_raw.json"
            page_raw_path.write_text(
                json.dumps(raw_page, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

        aggregate = {
            "job_id": job_id,
            "provider": active_provider.name,
            "pages": raw_pages,
        }
        ocr_raw_path = job_dir / "outputs" / "ocr_raw.json"
        ocr_raw_path.write_text(
            json.dumps(aggregate, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        metadata = job_store.update_status(job_id, JobStatus.STRUCTURING, error_summary=None)
        structured_document = build_structured_document(
            metadata=metadata,
            pages=pages,
            raw_pages=raw_pages,
        )
        structured_path = job_dir / "outputs" / "structured.json"
        structured_path.write_text(
            structured_document.model_dump_json(indent=2),
            encoding="utf-8",
        )

        job_store.update_outputs(
            job_id,
            {
                "ocr_raw": "outputs/ocr_raw.json",
                "structured": "outputs/structured.json",
            },
        )
        job_store.update_status(job_id, JobStatus.STRUCTURING, error_summary=None)
    except Exception as exc:
        message = f"Recognition failed: {exc}"
        job_store.update_status(job_id, JobStatus.FAILED, error_summary=message)
        raise RecognitionError(message) from exc

    return structured_document


def _write_partial_aggregate(
    job_store: JobStore,
    job_id: str,
    provider_name: str,
    raw_pages: list[dict[str, Any]],
) -> None:
    job_dir = job_store.job_dir(job_id)
    ocr_raw_path = job_dir / "outputs" / "ocr_raw.json"
    ocr_raw_path.write_text(
        json.dumps(
            {
                "job_id": job_id,
                "provider": provider_name,
                "pages": raw_pages,
                "partial": True,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    job_store.update_outputs(job_id, {"ocr_raw": "outputs/ocr_raw.json"})
