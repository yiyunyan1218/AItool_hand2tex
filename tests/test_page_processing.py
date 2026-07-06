from __future__ import annotations

from io import BytesIO

import fitz
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import backend.services.page_service as page_service
from backend.api.upload import get_job_store
from backend.main import app
from backend.services.job_store import JobStore
from backend.services.page_service import prepare_pages_for_job


@pytest.fixture()
def client(tmp_path):
    store = JobStore(tmp_path)
    app.dependency_overrides[get_job_store] = lambda: store
    try:
        yield TestClient(app), tmp_path, store
    finally:
        app.dependency_overrides.clear()


def make_png_bytes(size: tuple[int, int] = (32, 24), color: str = "white") -> bytes:
    buffer = BytesIO()
    Image.new("RGB", size, color=color).save(buffer, format="PNG")
    return buffer.getvalue()


def make_pdf_bytes(page_count: int) -> bytes:
    document = fitz.open()
    for page_number in range(1, page_count + 1):
        page = document.new_page(width=72, height=72)
        page.insert_text((12, 36), f"page {page_number}")
    return document.write()


def test_upload_pdf_generates_ordered_pages_and_preview_urls(client):
    test_client, storage_root, _store = client

    response = test_client.post(
        "/api/upload",
        files={"file": ("notes.pdf", make_pdf_bytes(3), "application/pdf")},
    )

    assert response.status_code == 200
    job_id = response.json()["job_id"]
    pages_dir = storage_root / job_id / "pages"

    for page_number in range(1, 4):
        original = pages_dir / f"page_{page_number:03d}.png"
        processed = pages_dir / f"page_{page_number:03d}_processed.png"
        assert original.exists()
        assert processed.exists()
        with Image.open(processed) as image:
            assert image.format == "PNG"
            assert image.size[0] > 0
            assert image.size[1] > 0

    list_response = test_client.get(f"/api/jobs/{job_id}/pages")

    assert list_response.status_code == 200
    pages = list_response.json()["pages"]
    assert [page["page_number"] for page in pages] == [1, 2, 3]
    assert pages[0]["processed_url"] == f"/api/jobs/{job_id}/pages/1/processed"


def test_upload_image_generates_single_standardized_page(client):
    test_client, storage_root, _store = client

    response = test_client.post(
        "/api/upload",
        files={"file": ("photo.webp", make_png_bytes(), "image/webp")},
    )

    assert response.status_code == 200
    payload = response.json()
    pages_dir = storage_root / payload["job_id"] / "pages"
    assert payload["page_count"] == 1
    assert (pages_dir / "page_001.png").exists()
    assert (pages_dir / "page_001_processed.png").exists()


def test_processed_image_respects_max_edge(client, monkeypatch):
    test_client, storage_root, _store = client
    monkeypatch.setattr(page_service, "MAX_PROCESSED_IMAGE_EDGE", 20)

    response = test_client.post(
        "/api/upload",
        files={"file": ("large.png", make_png_bytes((120, 60)), "image/png")},
    )

    assert response.status_code == 200
    processed = (
        storage_root
        / response.json()["job_id"]
        / "pages"
        / "page_001_processed.png"
    )
    with Image.open(processed) as image:
        assert max(image.size) <= 20


def test_page_preview_endpoint_serves_processed_image(client):
    test_client, _storage_root, _store = client

    upload_response = test_client.post(
        "/api/upload",
        files={"file": ("notes.png", make_png_bytes(), "image/png")},
    )
    job_id = upload_response.json()["job_id"]

    image_response = test_client.get(f"/api/jobs/{job_id}/pages/1/processed")

    assert image_response.status_code == 200
    assert image_response.headers["content-type"] == "image/png"
    assert image_response.content.startswith(b"\x89PNG")


def test_missing_page_preview_returns_404(client):
    test_client, _storage_root, _store = client

    upload_response = test_client.post(
        "/api/upload",
        files={"file": ("notes.png", make_png_bytes(), "image/png")},
    )
    job_id = upload_response.json()["job_id"]

    response = test_client.get(f"/api/jobs/{job_id}/pages/2/processed")

    assert response.status_code == 404


def test_reprocessing_one_job_does_not_touch_another_job(client):
    test_client, storage_root, store = client
    first = test_client.post(
        "/api/upload",
        files={"file": ("first.png", make_png_bytes(color="white"), "image/png")},
    ).json()
    second = test_client.post(
        "/api/upload",
        files={"file": ("second.png", make_png_bytes(color="black"), "image/png")},
    ).json()
    second_processed = (
        storage_root / second["job_id"] / "pages" / "page_001_processed.png"
    )
    before = second_processed.read_bytes()

    prepare_pages_for_job(store, first["job_id"])

    assert second_processed.read_bytes() == before
