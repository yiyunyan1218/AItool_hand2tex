from __future__ import annotations

import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from backend.api.upload import get_job_store
from backend.main import app
from backend.schemas.job import JobStatus
from backend.services.compile_service import CompileError, compile_latex
from backend.services.job_store import JobStore


@pytest.fixture(autouse=True)
def require_latex_tools():
    assert shutil.which("latexmk"), "latexmk is required for real LaTeX compile tests."
    assert shutil.which("xelatex"), "xelatex is required for real LaTeX compile tests."
    latexmk_check = subprocess.run(
        ["latexmk", "-version"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert latexmk_check.returncode == 0, (
        "latexmk is installed but cannot run. MiKTeX latexmk usually requires "
        "Perl; install Perl and confirm `latexmk -version` succeeds.\n"
        f"stdout:\n{latexmk_check.stdout}\n"
        f"stderr:\n{latexmk_check.stderr}"
    )


@pytest.fixture()
def client(tmp_path):
    store = JobStore(tmp_path)
    app.dependency_overrides[get_job_store] = lambda: store
    try:
        yield TestClient(app), tmp_path, store
    finally:
        app.dependency_overrides.clear()


def write_main_tex(store: JobStore, job_id: str, content: str) -> None:
    job_dir = store.job_dir(job_id)
    (job_dir / "outputs" / "main.tex").write_text(content, encoding="utf-8")


def test_compile_endpoint_generates_pdf_log_and_updates_job_json(client):
    test_client, storage_root, store = client
    metadata = store.create_job(job_id="compile_ok", input_type="image", page_count=1)
    write_main_tex(
        store,
        metadata.job_id,
        "\n".join(
            [
                r"\documentclass{article}",
                r"\usepackage{amsmath}",
                r"\begin{document}",
                r"Known compile sample with $x_1 + x_2$.",
                r"\[ a^2 + b^2 = c^2 \]",
                r"\end{document}",
            ]
        ),
    )

    response = test_client.post(f"/api/compile/{metadata.job_id}")

    assert response.status_code == 200
    payload = response.json()
    if payload["success"] is not True:
        log_text = (storage_root / metadata.job_id / "logs" / "compile.log").read_text(
            encoding="utf-8",
            errors="replace",
        )
        pytest.fail(
            "Expected LaTeX compile success, got "
            f"{payload!r}\n\ncompile.log tail:\n{log_text[-2000:]}"
        )
    assert payload["pdf_path"] == "outputs/output.pdf"
    assert payload["log_path"] == "logs/compile.log"
    assert payload["duration_seconds"] >= 0
    assert (storage_root / metadata.job_id / "outputs" / "output.pdf").exists()
    assert (storage_root / metadata.job_id / "logs" / "compile.log").exists()
    updated = store.read_job(metadata.job_id)
    assert updated.status == JobStatus.COMPILING
    assert updated.outputs["pdf"] == "outputs/output.pdf"
    assert updated.outputs["log"] == "logs/compile.log"
    assert updated.compile_duration_seconds is not None
    assert updated.error_summary is None


def test_compile_failure_preserves_tex_log_and_existing_outputs(client):
    test_client, storage_root, store = client
    metadata = store.create_job(job_id="compile_bad", input_type="image", page_count=1)
    write_main_tex(
        store,
        metadata.job_id,
        "\n".join(
            [
                r"\documentclass{article}",
                r"\begin{document}",
                r"This line calls \undefinedcommand.",
                r"\end{document}",
            ]
        ),
    )
    existing_pdf = storage_root / metadata.job_id / "outputs" / "output.pdf"
    existing_pdf.write_bytes(b"old pdf placeholder")

    response = test_client.post(f"/api/compile/{metadata.job_id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is False
    assert payload["pdf_path"] is None
    assert payload["log_path"] == "logs/compile.log"
    assert payload["error_summary"]
    assert (storage_root / metadata.job_id / "outputs" / "main.tex").exists()
    assert (storage_root / metadata.job_id / "logs" / "compile.log").exists()
    assert existing_pdf.read_bytes() == b"old pdf placeholder"
    failed = store.read_job(metadata.job_id)
    assert failed.status == JobStatus.FAILED
    assert failed.outputs["log"] == "logs/compile.log"
    assert failed.error_summary == payload["error_summary"]


def test_compile_without_main_tex_fails_and_records_log(tmp_path):
    store = JobStore(tmp_path)
    metadata = store.create_job(job_id="compile_missing", input_type="image", page_count=1)

    with pytest.raises(CompileError):
        compile_latex(store, metadata.job_id)

    failed = store.read_job(metadata.job_id)
    assert failed.status == JobStatus.FAILED
    assert "Missing main.tex" in (failed.error_summary or "")
    assert (tmp_path / metadata.job_id / "logs" / "compile.log").exists()
