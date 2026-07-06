from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile

import fitz
import pytest
from fastapi.testclient import TestClient

from backend.api.upload import get_job_store
from backend.main import app
from backend.schemas.job import JobStatus
from backend.services.job_store import JobStore


ACCEPTANCE_DIR = Path("samples/acceptance")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
PDF_SUFFIX = ".pdf"
EXPECTED_OUTPUTS = {
    "outputs/ocr_raw.json",
    "outputs/structured.json",
    "outputs/faithful.md",
    "outputs/main.tex",
    "outputs/output.pdf",
    "outputs/export.zip",
    "logs/compile.log",
}
EXPECTED_ZIP_NAMES = {
    "ocr_raw.json",
    "structured.json",
    "faithful.md",
    "main.tex",
    "output.pdf",
    "compile.log",
}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("OCR_PROVIDER", "mock")
    monkeypatch.setenv("REPAIR_PROVIDER", "mock")
    store = JobStore(tmp_path)
    app.dependency_overrides[get_job_store] = lambda: store
    try:
        yield TestClient(app), tmp_path, store
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def require_latex_tools():
    assert shutil.which("latexmk"), "latexmk is required for acceptance conversion tests."
    assert shutil.which("xelatex"), "xelatex is required for acceptance conversion tests."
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


@pytest.fixture()
def acceptance_samples() -> list[Path]:
    assert ACCEPTANCE_DIR.exists(), (
        "samples/acceptance/ must exist and contain one image sample and one "
        "PDF sample with at most 5 pages."
    )
    image_samples = sorted(
        path
        for path in ACCEPTANCE_DIR.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )
    pdf_samples = sorted(
        path
        for path in ACCEPTANCE_DIR.iterdir()
        if path.is_file() and path.suffix.lower() == PDF_SUFFIX
    )
    assert image_samples, "samples/acceptance/ must contain at least one image sample."
    assert pdf_samples, "samples/acceptance/ must contain at least one PDF sample."

    for pdf_path in pdf_samples:
        with fitz.open(pdf_path) as document:
            assert 1 <= document.page_count <= 5, (
                f"{pdf_path.as_posix()} must contain 1 to 5 pages for MVP acceptance tests."
            )

    return [image_samples[0], pdf_samples[0]]


def test_acceptance_samples_are_present_and_within_limits(acceptance_samples):
    assert {sample.suffix.lower() for sample in acceptance_samples} & IMAGE_SUFFIXES
    assert any(sample.suffix.lower() == PDF_SUFFIX for sample in acceptance_samples)


def test_acceptance_samples_complete_mock_conversion(
    client,
    require_latex_tools,
    acceptance_samples,
):
    test_client, storage_root, store = client

    for sample_path in acceptance_samples:
        job_id = _upload_sample(test_client, sample_path)

        response = test_client.post(f"/api/convert/{job_id}")

        assert response.status_code == 200
        metadata = store.read_job(job_id)
        assert metadata.status == JobStatus.COMPLETED
        assert metadata.error_summary is None

        job_dir = storage_root / job_id
        for relative_path in EXPECTED_OUTPUTS:
            assert (job_dir / relative_path).exists(), (
                f"{sample_path.name} did not generate {relative_path}"
            )

        assert metadata.outputs["ocr_raw"] == "outputs/ocr_raw.json"
        assert metadata.outputs["structured"] == "outputs/structured.json"
        assert metadata.outputs["md"] == "outputs/faithful.md"
        assert metadata.outputs["tex"] == "outputs/main.tex"
        assert metadata.outputs["pdf"] == "outputs/output.pdf"
        assert metadata.outputs["zip"] == "outputs/export.zip"

        with ZipFile(job_dir / "outputs" / "export.zip") as archive:
            assert EXPECTED_ZIP_NAMES.issubset(set(archive.namelist()))


def _upload_sample(test_client: TestClient, sample_path: Path) -> str:
    response = test_client.post(
        "/api/upload",
        files={"file": (sample_path.name, sample_path.read_bytes(), _media_type(sample_path))},
    )
    assert response.status_code == 200, response.json()
    return response.json()["job_id"]


def _media_type(path: Path) -> str:
    if path.suffix.lower() == PDF_SUFFIX:
        return "application/pdf"
    if path.suffix.lower() == ".webp":
        return "image/webp"
    if path.suffix.lower() in {".jpg", ".jpeg"}:
        return "image/jpeg"
    return "image/png"
