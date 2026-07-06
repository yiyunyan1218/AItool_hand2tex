from __future__ import annotations

import json
from io import BytesIO

import fitz
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.api.upload import get_job_store
from backend.main import app
from backend.schemas.job import JobStatus
from backend.services.job_store import JobStore
from backend.services.language_service import detect_document_language
from backend.services.recognition_service import RecognitionError, recognize_job


@pytest.fixture()
def client(tmp_path):
    store = JobStore(tmp_path)
    app.dependency_overrides[get_job_store] = lambda: store
    try:
        yield TestClient(app), tmp_path, store
    finally:
        app.dependency_overrides.clear()


def make_png_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (32, 24), color="white").save(buffer, format="PNG")
    return buffer.getvalue()


def make_pdf_bytes(page_count: int) -> bytes:
    document = fitz.open()
    for page_number in range(1, page_count + 1):
        page = document.new_page(width=72, height=72)
        page.insert_text((12, 36), f"page {page_number}")
    return document.write()


def upload_image(test_client: TestClient) -> str:
    response = test_client.post(
        "/api/upload",
        files={"file": ("notes.png", make_png_bytes(), "image/png")},
    )
    assert response.status_code == 200
    return response.json()["job_id"]


def test_mock_recognition_succeeds_without_api_key(client, monkeypatch):
    test_client, storage_root, store = client
    monkeypatch.delenv("SILICONFLOW_API_KEY", raising=False)
    job_id = upload_image(test_client)

    response = test_client.post(f"/api/recognize/{job_id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "structuring"
    assert payload["language"] == "zh"
    assert (storage_root / job_id / "ocr" / "page_001_raw.json").exists()
    assert (storage_root / job_id / "outputs" / "ocr_raw.json").exists()
    assert (storage_root / job_id / "outputs" / "structured.json").exists()
    metadata = store.read_job(job_id)
    assert metadata.status == JobStatus.STRUCTURING
    assert metadata.outputs["ocr_raw"] == "outputs/ocr_raw.json"
    assert metadata.outputs["structured"] == "outputs/structured.json"


def test_recognition_saves_each_page_raw_and_aggregate(client):
    test_client, storage_root, _store = client
    upload_response = test_client.post(
        "/api/upload",
        files={"file": ("notes.pdf", make_pdf_bytes(2), "application/pdf")},
    )
    job_id = upload_response.json()["job_id"]

    response = test_client.post(f"/api/recognize/{job_id}")

    assert response.status_code == 200
    assert (storage_root / job_id / "ocr" / "page_001_raw.json").exists()
    assert (storage_root / job_id / "ocr" / "page_002_raw.json").exists()
    aggregate = json.loads(
        (storage_root / job_id / "outputs" / "ocr_raw.json").read_text(
            encoding="utf-8"
        )
    )
    assert aggregate["provider"] == "mock"
    assert [page["page_number"] for page in aggregate["pages"]] == [1, 2]


def test_structured_json_matches_mvp_schema_and_uncertain_items(client):
    test_client, storage_root, _store = client
    job_id = upload_image(test_client)

    response = test_client.post(f"/api/recognize/{job_id}")

    assert response.status_code == 200
    structured = json.loads(
        (storage_root / job_id / "outputs" / "structured.json").read_text(
            encoding="utf-8"
        )
    )
    assert structured["document_id"] == f"doc_{job_id}"
    assert structured["job_id"] == job_id
    assert structured["mode"] == "faithful"
    assert structured["metadata"]["source_type"] == "image"
    assert structured["metadata"]["page_count"] == 1
    assert len(structured["pages"]) == 1

    blocks = structured["pages"][0]["blocks"]
    block_types = {block["type"] for block in blocks}
    assert {"heading", "paragraph", "display_math", "derivation_step", "unknown"} <= block_types
    assert all(
        block["type"]
        in {
            "heading",
            "paragraph",
            "inline_math",
            "display_math",
            "derivation_step",
            "list",
            "table_simple",
            "unknown",
        }
        for block in blocks
    )
    assert structured["uncertain_items"][0]["page_number"] == 1
    assert structured["uncertain_items"][0]["block_id"].endswith("block_005")


def test_language_detection_prefers_english_only_and_defaults_mixed_to_chinese():
    assert detect_document_language(["Bayesian hypothesis testing"]) == "en"
    assert detect_document_language(["Bayes 假设 testing"]) == "zh"
    assert detect_document_language(["12345"]) == "zh"


def test_recognition_without_pages_fails_and_updates_job_status(tmp_path):
    store = JobStore(tmp_path)
    metadata = store.create_job(
        job_id="job_no_pages",
        original_filename="notes.png",
        input_type="image",
        page_count=1,
    )

    with pytest.raises(RecognitionError):
        recognize_job(store, metadata.job_id)

    failed_metadata = store.read_job(metadata.job_id)
    assert failed_metadata.status == JobStatus.FAILED
    assert "No processed page images" in (failed_metadata.error_summary or "")
