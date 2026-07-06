from __future__ import annotations

import json
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from backend.api.upload import get_job_store
from backend.main import app
from backend.schemas.job import JobStatus
from backend.services.compile_service import compile_latex
from backend.services.job_store import JobStore
from backend.services.repair_provider import MockRepairProvider, RepairCandidate
from backend.services.repair_service import repair_job


@pytest.fixture(autouse=True)
def require_latex_tools():
    assert shutil.which("latexmk"), "latexmk is required for real LaTeX repair tests."
    assert shutil.which("xelatex"), "xelatex is required for real LaTeX repair tests."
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
def client(tmp_path):
    store = JobStore(tmp_path)
    app.dependency_overrides[get_job_store] = lambda: store
    try:
        yield TestClient(app), tmp_path, store
    finally:
        app.dependency_overrides.clear()


def write_main_tex(store: JobStore, job_id: str, content: str) -> None:
    (store.job_dir(job_id) / "outputs" / "main.tex").write_text(
        content,
        encoding="utf-8",
    )


def broken_tex_with_undefined_command() -> str:
    return "\n".join(
        [
            r"\documentclass{article}",
            r"\usepackage{amsmath}",
            r"\begin{document}",
            r"OriginalContent marker with formula $x_1+x_2$.",
            r"\undefinedcommand",
            r"\end{document}",
        ]
    )


def test_mock_repair_success_recompiles_and_records_history(client):
    test_client, storage_root, store = client
    metadata = store.create_job(job_id="repair_success", input_type="image", page_count=1)
    write_main_tex(store, metadata.job_id, broken_tex_with_undefined_command())
    compile_result = compile_latex(store, metadata.job_id)
    assert compile_result.success is False

    response = test_client.post(f"/api/repair/{metadata.job_id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["final_compile_success"] is True
    assert payload["repair_rounds"] == 1
    assert (storage_root / metadata.job_id / "outputs" / "output.pdf").exists()
    history = json.loads(
        (storage_root / metadata.job_id / "repair" / "repair_history.json").read_text(
            encoding="utf-8"
        )
    )
    assert history["final_status"] == "repaired"
    assert history["attempts"][0]["success"] is True
    repaired_tex = (storage_root / metadata.job_id / "outputs" / "main.tex").read_text(
        encoding="utf-8"
    )
    assert "OriginalContent marker" in repaired_tex
    assert r"\textbf{fixed}" in repaired_tex
    updated = store.read_job(metadata.job_id)
    assert updated.status == JobStatus.COMPILING
    assert updated.repair_rounds == 1
    assert updated.outputs["repair_history"] == "repair/repair_history.json"


def test_mock_repair_failure_stops_after_three_attempts(tmp_path):
    store = JobStore(tmp_path)
    metadata = store.create_job(job_id="repair_fail", input_type="image", page_count=1)
    write_main_tex(store, metadata.job_id, broken_tex_with_undefined_command())
    compile_latex(store, metadata.job_id)

    result = repair_job(
        store,
        metadata.job_id,
        provider=MockRepairProvider(mode="fail"),
        max_attempts=3,
    )

    assert result.success is False
    assert result.repair_rounds == 3
    history = json.loads(
        (tmp_path / metadata.job_id / "repair" / "repair_history.json").read_text(
            encoding="utf-8"
        )
    )
    assert history["final_status"] == "failed_after_3_attempts"
    assert len(history["attempts"]) == 3
    assert all(attempt["success"] is False for attempt in history["attempts"])
    failed = store.read_job(metadata.job_id)
    assert failed.status == JobStatus.FAILED
    assert failed.repair_rounds == 3


class DeletingRepairProvider:
    name = "mock_delete"
    model = "mock-delete-repair"

    def repair(self, *, tex: str, compile_log: str, attempt: int) -> RepairCandidate:
        return RepairCandidate(
            tex=r"\documentclass{article}\begin{document}\end{document}",
            model=self.model,
            summary="Deleted most original content.",
        )


def test_repair_rejects_large_content_deletion(tmp_path):
    store = JobStore(tmp_path)
    metadata = store.create_job(job_id="repair_delete", input_type="image", page_count=1)
    write_main_tex(store, metadata.job_id, broken_tex_with_undefined_command())
    compile_latex(store, metadata.job_id)

    result = repair_job(
        store,
        metadata.job_id,
        provider=DeletingRepairProvider(),
        max_attempts=3,
    )

    assert result.success is False
    assert result.repair_rounds == 1
    assert "rejected" in (result.error_summary or "").lower()
    history = json.loads(
        (tmp_path / metadata.job_id / "repair" / "repair_history.json").read_text(
            encoding="utf-8"
        )
    )
    assert history["final_status"] == "rejected"
    assert history["attempts"][0]["rejected"] is True
    current_tex = (tmp_path / metadata.job_id / "outputs" / "main.tex").read_text(
        encoding="utf-8"
    )
    assert "OriginalContent marker" in current_tex
