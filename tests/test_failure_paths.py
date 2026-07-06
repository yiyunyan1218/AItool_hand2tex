from __future__ import annotations

import json

from PIL import Image

from backend.schemas.job import JobStatus
from backend.services.conversion_service import run_conversion_pipeline, start_conversion
from backend.services.job_store import JobStore


def test_real_ocr_missing_key_failure_preserves_page_artifacts(tmp_path, monkeypatch):
    monkeypatch.setenv("OCR_PROVIDER", "siliconflow")
    monkeypatch.setenv("SILICONFLOW_API_KEY", "")

    store = JobStore(tmp_path)
    metadata = store.create_job(
        job_id="ocr_missing_key",
        original_filename="notes.png",
        input_type="image",
        page_count=1,
    )
    pages_dir = tmp_path / metadata.job_id / "pages"
    Image.new("RGB", (96, 64), color="white").save(pages_dir / "page_001.png")
    Image.new("L", (96, 64), color="white").save(pages_dir / "page_001_processed.png")

    start_conversion(store, metadata.job_id)
    result = run_conversion_pipeline(store, metadata.job_id)

    assert result.success is False
    assert result.status == JobStatus.FAILED
    updated = store.read_job(metadata.job_id)
    assert updated.status == JobStatus.FAILED
    assert "Missing SILICONFLOW_API_KEY" in (updated.error_summary or "")
    assert updated.outputs["ocr_raw"] == "outputs/ocr_raw.json"

    failed_raw = tmp_path / metadata.job_id / "ocr" / "page_001_raw.json"
    partial_raw = tmp_path / metadata.job_id / "outputs" / "ocr_raw.json"
    assert failed_raw.exists()
    assert partial_raw.exists()
    assert not (tmp_path / metadata.job_id / "outputs" / "structured.json").exists()
    assert not (tmp_path / metadata.job_id / "outputs" / "main.tex").exists()

    failed_payload = json.loads(failed_raw.read_text(encoding="utf-8"))
    partial_payload = json.loads(partial_raw.read_text(encoding="utf-8"))
    assert failed_payload["page_number"] == 1
    assert "Missing SILICONFLOW_API_KEY" in failed_payload["error"]
    assert partial_payload["partial"] is True
    assert partial_payload["pages"][0]["error"] == failed_payload["error"]
