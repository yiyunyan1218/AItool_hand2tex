from __future__ import annotations

from io import BytesIO

import fitz
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import backend.api.upload as upload_module
from backend.api.upload import get_job_store
from backend.main import app
from backend.services.job_store import JobStore


@pytest.fixture()
def client(tmp_path):
    store = JobStore(tmp_path)
    app.dependency_overrides[get_job_store] = lambda: store
    try:
        yield TestClient(app), tmp_path
    finally:
        app.dependency_overrides.clear()


def make_png_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (8, 8), color="white").save(buffer, format="PNG")
    return buffer.getvalue()


def make_pdf_bytes(page_count: int) -> bytes:
    document = fitz.open()
    for _ in range(page_count):
        document.new_page(width=72, height=72)
    return document.write()


def test_upload_image_creates_job_json_and_saves_input(client):
    test_client, storage_root = client

    response = test_client.post(
        "/api/upload",
        files={"file": ("notes.png", make_png_bytes(), "image/png")},
    )

    assert response.status_code == 200
    payload = response.json()
    job_dir = storage_root / payload["job_id"]
    assert payload["original_filename"] == "notes.png"
    assert payload["input_type"] == "image"
    assert payload["page_count"] == 1
    assert payload["status"] == "uploaded"
    assert (job_dir / "job.json").exists()
    assert (job_dir / "input" / "original.png").exists()


@pytest.mark.parametrize("page_count", [1, 5])
def test_upload_pdf_accepts_allowed_page_counts(client, page_count):
    test_client, storage_root = client

    response = test_client.post(
        "/api/upload",
        files={
            "file": (
                f"notes-{page_count}.pdf",
                make_pdf_bytes(page_count),
                "application/pdf",
            )
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["input_type"] == "pdf"
    assert payload["page_count"] == page_count
    assert (storage_root / payload["job_id"] / "input" / "original.pdf").exists()


def test_upload_empty_file_is_rejected_without_job(client):
    test_client, storage_root = client

    response = test_client.post(
        "/api/upload",
        files={"file": ("empty.png", b"", "image/png")},
    )

    assert response.status_code == 400
    assert list(storage_root.iterdir()) == []


def test_upload_multiple_files_is_rejected_without_job(client):
    test_client, storage_root = client

    response = test_client.post(
        "/api/upload",
        files=[
            ("file", ("first.png", make_png_bytes(), "image/png")),
            ("file", ("second.png", make_png_bytes(), "image/png")),
        ],
    )

    assert response.status_code == 400
    assert list(storage_root.iterdir()) == []


def test_upload_unknown_format_is_rejected_without_job(client):
    test_client, storage_root = client

    response = test_client.post(
        "/api/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )

    assert response.status_code == 400
    assert list(storage_root.iterdir()) == []


def test_upload_oversized_file_is_rejected_before_validation(
    client,
    monkeypatch,
):
    test_client, storage_root = client
    monkeypatch.setattr(upload_module, "MAX_UPLOAD_BYTES", 10)

    response = test_client.post(
        "/api/upload",
        files={"file": ("large.png", b"x" * 11, "image/png")},
    )

    assert response.status_code == 413
    assert list(storage_root.iterdir()) == []


def test_upload_pdf_over_five_pages_is_rejected_without_job(client):
    test_client, storage_root = client

    response = test_client.post(
        "/api/upload",
        files={"file": ("too-many.pdf", make_pdf_bytes(6), "application/pdf")},
    )

    assert response.status_code == 400
    assert "5-page" in response.json()["detail"]
    assert list(storage_root.iterdir()) == []


def test_upload_corrupted_pdf_is_rejected_without_job(client):
    test_client, storage_root = client

    response = test_client.post(
        "/api/upload",
        files={"file": ("broken.pdf", b"not a pdf", "application/pdf")},
    )

    assert response.status_code == 400
    assert list(storage_root.iterdir()) == []
