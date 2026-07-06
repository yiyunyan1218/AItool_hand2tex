from __future__ import annotations

import shutil
import subprocess
from io import BytesIO
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.api.upload import get_job_store
from backend.main import app
from backend.schemas.job import JobStatus
from backend.services.job_store import JobStore


@pytest.fixture()
def client(tmp_path):
    store = JobStore(tmp_path)
    app.dependency_overrides[get_job_store] = lambda: store
    try:
        yield TestClient(app), tmp_path, store
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def require_latex_tools():
    assert shutil.which("latexmk"), "latexmk is required for one-click conversion tests."
    assert shutil.which("xelatex"), "xelatex is required for one-click conversion tests."
    latexmk_check = subprocess.run(
        ["latexmk", "-version"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert latexmk_check.returncode == 0, (
        "latexmk is installed but cannot run. Install Perl and confirm "
        "`latexmk -version` succeeds."
    )


def make_png_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (96, 64), color="white").save(buffer, format="PNG")
    return buffer.getvalue()


def upload_image(test_client: TestClient) -> str:
    response = test_client.post(
        "/api/upload",
        files={"file": ("notes.png", make_png_bytes(), "image/png")},
    )
    assert response.status_code == 200
    return response.json()["job_id"]


def test_job_status_endpoint_reads_job_json(client):
    test_client, _storage_root, store = client
    metadata = store.create_job(job_id="status_read", input_type="image", page_count=1)
    store.update_status(metadata.job_id, JobStatus.GENERATING_LATEX, error_summary=None)

    response = test_client.get(f"/api/jobs/{metadata.job_id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["job_id"] == metadata.job_id
    assert payload["status"] == "generating_latex"
    assert payload["outputs"] == {}


def test_convert_rejects_already_active_job(client):
    test_client, _storage_root, store = client
    metadata = store.create_job(job_id="convert_active", input_type="image", page_count=1)
    store.update_status(metadata.job_id, JobStatus.COMPILING, error_summary=None)

    response = test_client.post(f"/api/convert/{metadata.job_id}")

    assert response.status_code == 409
    assert "already active" in response.json()["detail"]


def test_convert_failure_stops_at_failed_status_and_preserves_job_json(client):
    test_client, storage_root, store = client
    metadata = store.create_job(job_id="convert_no_pages", input_type="image", page_count=1)

    response = test_client.post(f"/api/convert/{metadata.job_id}")

    assert response.status_code == 200
    failed = store.read_job(metadata.job_id)
    assert failed.status == JobStatus.FAILED
    assert "No processed page images" in (failed.error_summary or "")
    assert (storage_root / metadata.job_id / "job.json").exists()
    assert (storage_root / metadata.job_id / "outputs").exists()


def test_one_click_convert_generates_outputs_and_completed_status(client, require_latex_tools):
    test_client, storage_root, store = client
    job_id = upload_image(test_client)

    response = test_client.post(f"/api/convert/{job_id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["job_id"] == job_id
    assert payload["status"] == "recognizing"
    updated = store.read_job(job_id)
    assert updated.status == JobStatus.COMPLETED
    assert updated.error_summary is None
    assert updated.outputs["ocr_raw"] == "outputs/ocr_raw.json"
    assert updated.outputs["structured"] == "outputs/structured.json"
    assert updated.outputs["md"] == "outputs/faithful.md"
    assert updated.outputs["tex"] == "outputs/main.tex"
    assert updated.outputs["pdf"] == "outputs/output.pdf"
    assert updated.outputs["zip"] == "outputs/export.zip"

    job_dir = storage_root / job_id
    assert (job_dir / "outputs" / "ocr_raw.json").exists()
    assert (job_dir / "outputs" / "structured.json").exists()
    assert (job_dir / "outputs" / "faithful.md").exists()
    assert (job_dir / "outputs" / "main.tex").exists()
    assert (job_dir / "outputs" / "output.pdf").exists()
    assert (job_dir / "logs" / "compile.log").exists()
    with ZipFile(job_dir / "outputs" / "export.zip") as archive:
        names = set(archive.namelist())
    assert {
        "ocr_raw.json",
        "structured.json",
        "faithful.md",
        "main.tex",
        "output.pdf",
        "compile.log",
    }.issubset(names)
