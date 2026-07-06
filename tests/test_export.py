from __future__ import annotations

import json
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from backend.api.upload import get_job_store
from backend.main import app
from backend.schemas.job import JobStatus
from backend.services.export_service import UnknownFileKeyError, resolve_download_file
from backend.services.job_store import JobStore


@pytest.fixture()
def client(tmp_path):
    store = JobStore(tmp_path)
    app.dependency_overrides[get_job_store] = lambda: store
    try:
        yield TestClient(app), tmp_path, store
    finally:
        app.dependency_overrides.clear()


def write_artifact(store: JobStore, job_id: str, relative_path: str, content: str | bytes) -> None:
    path = store.job_dir(job_id) / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8")


def test_file_download_uses_whitelisted_file_keys(client):
    test_client, _storage_root, store = client
    metadata = store.create_job(job_id="download_ok", input_type="image", page_count=1)
    write_artifact(store, metadata.job_id, "outputs/main.tex", "tex body")
    write_artifact(store, metadata.job_id, "outputs/faithful.md", "# markdown")
    write_artifact(
        store,
        metadata.job_id,
        "outputs/structured.json",
        json.dumps({"ok": True}),
    )
    write_artifact(store, metadata.job_id, "logs/compile.log", "compile log")

    tex_response = test_client.get(f"/api/files/{metadata.job_id}/tex")
    markdown_response = test_client.get(f"/api/files/{metadata.job_id}/md")
    json_response = test_client.get(f"/api/files/{metadata.job_id}/json")
    log_response = test_client.get(f"/api/files/{metadata.job_id}/log")

    assert tex_response.status_code == 200
    assert tex_response.text == "tex body"
    assert markdown_response.status_code == 200
    assert "# markdown" in markdown_response.text
    assert json_response.status_code == 200
    assert json_response.json() == {"ok": True}
    assert log_response.status_code == 200
    assert log_response.text == "compile log"


def test_download_rejects_unknown_paths_and_cross_job_files(client):
    test_client, _storage_root, store = client
    first = store.create_job(job_id="download_first", input_type="image", page_count=1)
    second = store.create_job(job_id="download_second", input_type="image", page_count=1)
    write_artifact(store, second.job_id, "outputs/output.pdf", b"%PDF second")

    unknown_response = test_client.get(f"/api/files/{first.job_id}/unknown")
    path_like_response = test_client.get(f"/api/files/{first.job_id}/..%2Fsecret")
    missing_pdf_response = test_client.get(f"/api/files/{first.job_id}/pdf")

    assert unknown_response.status_code == 400
    assert path_like_response.status_code != 200
    assert missing_pdf_response.status_code == 404
    with pytest.raises(UnknownFileKeyError):
        resolve_download_file(store, first.job_id, "../download_second/outputs/output.pdf")


def test_export_zip_includes_all_existing_success_artifacts(client):
    test_client, storage_root, store = client
    metadata = store.create_job(job_id="export_success", input_type="image", page_count=1)
    write_artifact(store, metadata.job_id, "outputs/ocr_raw.json", "{}")
    write_artifact(store, metadata.job_id, "outputs/structured.json", "{}")
    write_artifact(store, metadata.job_id, "outputs/faithful.md", "# notes")
    write_artifact(store, metadata.job_id, "outputs/main.tex", r"\documentclass{article}")
    write_artifact(store, metadata.job_id, "outputs/output.pdf", b"%PDF success")
    write_artifact(store, metadata.job_id, "logs/compile.log", "ok")
    write_artifact(store, metadata.job_id, "repair/repair_history.json", "{}")

    response = test_client.post(f"/api/export/{metadata.job_id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["zip_path"] == "outputs/export.zip"
    assert sorted(payload["included_files"]) == sorted(
        [
            "ocr_raw.json",
            "structured.json",
            "faithful.md",
            "main.tex",
            "output.pdf",
            "compile.log",
            "repair_history.json",
        ]
    )

    zip_path = storage_root / metadata.job_id / "outputs" / "export.zip"
    assert zip_path.exists()
    with ZipFile(zip_path) as archive:
        assert sorted(archive.namelist()) == sorted(payload["included_files"])
        assert archive.read("faithful.md").decode("utf-8") == "# notes"

    updated = store.read_job(metadata.job_id)
    assert updated.status == JobStatus.EXPORTING
    assert updated.outputs["zip"] == "outputs/export.zip"


def test_export_zip_allows_missing_pdf_and_lists_available_files(client):
    test_client, storage_root, store = client
    metadata = store.create_job(job_id="export_partial", input_type="image", page_count=1)
    write_artifact(store, metadata.job_id, "outputs/structured.json", "{}")
    write_artifact(store, metadata.job_id, "outputs/main.tex", r"\documentclass{article}")
    write_artifact(store, metadata.job_id, "logs/compile.log", "compile failed")

    response = test_client.post(f"/api/export/{metadata.job_id}")
    files_response = test_client.get(f"/api/jobs/{metadata.job_id}/files")

    assert response.status_code == 200
    assert sorted(response.json()["included_files"]) == sorted(
        ["structured.json", "main.tex", "compile.log"]
    )
    with ZipFile(storage_root / metadata.job_id / "outputs" / "export.zip") as archive:
        assert "output.pdf" not in archive.namelist()
        assert "main.tex" in archive.namelist()

    assert files_response.status_code == 200
    files = {file["key"]: file for file in files_response.json()["files"]}
    assert files["tex"]["exists"] is True
    assert files["json"]["exists"] is True
    assert files["log"]["exists"] is True
    assert files["pdf"]["exists"] is False
    assert files["zip"]["exists"] is True
