from __future__ import annotations

import json
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.api.upload import get_job_store
from backend.main import app
from backend.schemas.job import JobStatus
from backend.services import latex_service
from backend.services.generation_service import DocumentGenerationError, generate_documents
from backend.services.job_store import JobStore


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


def upload_and_recognize(test_client: TestClient) -> str:
    upload_response = test_client.post(
        "/api/upload",
        files={"file": ("notes.png", make_png_bytes(), "image/png")},
    )
    assert upload_response.status_code == 200
    job_id = upload_response.json()["job_id"]
    recognize_response = test_client.post(f"/api/recognize/{job_id}")
    assert recognize_response.status_code == 200
    return job_id


def test_latex_endpoint_generates_markdown_and_tex_from_structured_json(client):
    test_client, storage_root, store = client
    job_id = upload_and_recognize(test_client)

    response = test_client.post(f"/api/latex/{job_id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "generating_latex"
    faithful_md = storage_root / job_id / "outputs" / "faithful.md"
    main_tex = storage_root / job_id / "outputs" / "main.tex"
    assert faithful_md.exists()
    assert main_tex.exists()

    markdown = faithful_md.read_text(encoding="utf-8")
    assert "# 第 1 页贝叶斯假设检验" in markdown
    assert "后验 odds" in markdown
    assert "$$" in markdown
    assert "TODO: unknown block" in markdown

    latex = main_tex.read_text(encoding="utf-8")
    assert r"\section*{第 1 页贝叶斯假设检验}" in latex
    assert r"\[" in latex
    assert r"\frac{\alpha_0}{\alpha_1}" in latex
    assert r"\textcolor{red}{TODO:" in latex

    metadata = store.read_job(job_id)
    assert metadata.status == JobStatus.GENERATING_LATEX
    assert metadata.outputs["md"] == "outputs/faithful.md"
    assert metadata.outputs["tex"] == "outputs/main.tex"


def test_latex_generation_escapes_text_but_preserves_formula_content(tmp_path):
    store = JobStore(tmp_path)
    metadata = store.create_job(job_id="job_escape", input_type="image", page_count=1)
    structured = {
        "document_id": "doc_job_escape",
        "job_id": metadata.job_id,
        "title": "Special_% Title",
        "language": "en",
        "mode": "faithful",
        "pages": [
            {
                "page_id": "page_001",
                "page_number": 1,
                "original_image_path": "pages/page_001.png",
                "processed_image_path": "pages/page_001_processed.png",
                "blocks": [
                    {
                        "block_id": "block_text",
                        "type": "paragraph",
                        "content": "50%_value & cost #1 {x}",
                    },
                    {
                        "block_id": "block_math",
                        "type": "display_math",
                        "latex": r"a_b & c^2",
                    },
                ],
            }
        ],
        "uncertain_items": [],
        "metadata": {"source_type": "image", "page_count": 1, "created_at": "now"},
    }
    (tmp_path / metadata.job_id / "outputs" / "structured.json").write_text(
        json.dumps(structured, ensure_ascii=False),
        encoding="utf-8",
    )

    generate_documents(store, metadata.job_id)

    latex = (tmp_path / metadata.job_id / "outputs" / "main.tex").read_text(
        encoding="utf-8"
    )
    assert r"Special\_\% Title" in latex
    assert r"50\%\_value \& cost \#1 \{x\}" in latex
    assert r"a_b & c^2" in latex
    assert r"a\_b" not in latex


def test_latex_generation_preserves_math_in_ocr_markdown_paragraph(tmp_path):
    store = JobStore(tmp_path)
    metadata = store.create_job(job_id="job_rich_text", input_type="image", page_count=1)
    structured = {
        "document_id": "doc_job_rich_text",
        "job_id": metadata.job_id,
        "title": "Rich Text",
        "language": "zh",
        "mode": "faithful",
        "pages": [
            {
                "page_id": "page_001",
                "page_number": 1,
                "original_image_path": "pages/page_001.png",
                "processed_image_path": "pages/page_001_processed.png",
                "blocks": [
                    {
                        "block_id": "ocr_markdown",
                        "type": "paragraph",
                        "content": (
                            "Bayes点估计的精度\n\n"
                            r"$\pi(\theta|x)$ 点估计 $\delta(x)$"
                            "\n\n"
                            r"$$\hat{\theta}_E = \frac{\sigma^2}{n}$$"
                            "\n\n---\n\n"
                            "50%_value & cost #1"
                        ),
                    },
                ],
            }
        ],
        "uncertain_items": [],
        "metadata": {"source_type": "image", "page_count": 1, "created_at": "now"},
    }
    (tmp_path / metadata.job_id / "outputs" / "structured.json").write_text(
        json.dumps(structured, ensure_ascii=False),
        encoding="utf-8",
    )

    generate_documents(store, metadata.job_id)

    latex = (tmp_path / metadata.job_id / "outputs" / "main.tex").read_text(
        encoding="utf-8"
    )
    assert "Bayes点估计的精度" in latex
    assert r"\(\pi(\theta|x)\)" in latex
    assert r"\(\delta(x)\)" in latex
    assert r"\hat{\theta}_E = \frac{\sigma^2}{n}" in latex
    assert r"\$\textbackslash{}pi" not in latex
    assert r"\par\medskip\hrule\medskip" in latex
    assert r"50\%\_value \& cost \#1" in latex


def test_latex_generation_cleans_spacing_commands_and_aligns_ocr_math(tmp_path):
    store = JobStore(tmp_path)
    metadata = store.create_job(job_id="job_aligned_rich_text", input_type="image", page_count=1)
    structured = {
        "document_id": "doc_job_aligned_rich_text",
        "job_id": metadata.job_id,
        "title": "Aligned Rich Text",
        "language": "zh",
        "mode": "faithful",
        "pages": [
            {
                "page_id": "page_001",
                "page_number": 1,
                "original_image_path": "pages/page_001.png",
                "processed_image_path": "pages/page_001_processed.png",
                "blocks": [
                    {
                        "block_id": "ocr_markdown_alignment",
                        "type": "paragraph",
                        "content": (
                            r"$\pi(\theta \mid x)$ 点估计 $\delta(x)$ \qquad $MSE = var + Bias^2$"
                            "\n\n"
                            r"$PMSE = E[(\delta(x)-\theta)^2 \mid x]$"
                            "\n\n"
                            r"$$= \int_\Theta (\delta(x)-\theta)^2 \pi(\theta \mid x)\,d\theta$$"
                            "\n\n"
                            r"$$\displaystyle = Var(\theta \mid x)+[E[\theta \mid x]-\delta(x)]^2$$"
                            "\n\n"
                            r"\qquad\qquad 也是一种偏差"
                        ),
                    },
                ],
            }
        ],
        "uncertain_items": [],
        "metadata": {"source_type": "image", "page_count": 1, "created_at": "now"},
    }
    (tmp_path / metadata.job_id / "outputs" / "structured.json").write_text(
        json.dumps(structured, ensure_ascii=False),
        encoding="utf-8",
    )

    generate_documents(store, metadata.job_id)

    latex = (tmp_path / metadata.job_id / "outputs" / "main.tex").read_text(
        encoding="utf-8"
    )
    assert r"\textbackslash{}qquad" not in latex
    assert r"\begin{align*}" in latex
    assert r"PMSE &= E[(\delta(x)-\theta)^2 \mid x]" in latex
    assert r"&= \int_\Theta" in latex
    assert r"&= Var(\theta \mid x)" in latex
    assert "也是一种偏差" in latex


def test_latex_generation_prefers_pandoc_markdown_conversion(tmp_path, monkeypatch):
    captured: dict[str, str] = {}

    def fake_pandoc(markdown: str) -> str:
        captured["markdown"] = markdown
        return (
            r"\textbf{例 3.6.4}" "\n\n"
            r"\[\begin{aligned} a&=b\\ &=c \end{aligned}\]"
        )

    monkeypatch.setattr(latex_service, "_run_pandoc_to_latex", fake_pandoc)
    store = JobStore(tmp_path)
    metadata = store.create_job(job_id="job_pandoc", input_type="image", page_count=1)
    structured = {
        "document_id": "doc_job_pandoc",
        "job_id": metadata.job_id,
        "title": "Pandoc Path",
        "language": "zh",
        "mode": "faithful",
        "pages": [
            {
                "page_id": "page_001",
                "page_number": 1,
                "original_image_path": "pages/page_001.png",
                "processed_image_path": "pages/page_001_processed.png",
                "blocks": [
                    {
                        "block_id": "markdown_block",
                        "type": "paragraph",
                        "content": (
                            "**例 3.6.4**\n\n"
                            "$$\n"
                            "\\begin{aligned} a&=b\\\\ &=c \\end{aligned}\n"
                            "$$"
                        ),
                    },
                ],
            }
        ],
        "uncertain_items": [],
        "metadata": {"source_type": "image", "page_count": 1, "created_at": "now"},
    }
    (tmp_path / metadata.job_id / "outputs" / "structured.json").write_text(
        json.dumps(structured, ensure_ascii=False),
        encoding="utf-8",
    )

    generate_documents(store, metadata.job_id)

    latex = (tmp_path / metadata.job_id / "outputs" / "main.tex").read_text(
        encoding="utf-8"
    )
    assert "**例 3.6.4**" in captured["markdown"]
    assert r"\textbf{例 3.6.4}" in latex
    assert r"\begin{aligned} a&=b\\ &=c \end{aligned}" in latex


def test_incomplete_and_unknown_blocks_generate_visible_todos_and_warning(client):
    _test_client, tmp_path, store = client
    metadata = store.create_job(job_id="job_unknown", input_type="image", page_count=1)
    structured = {
        "document_id": "doc_job_unknown",
        "job_id": metadata.job_id,
        "title": "Unknown Blocks",
        "language": "en",
        "mode": "faithful",
        "pages": [
            {
                "page_id": "page_001",
                "page_number": 1,
                "original_image_path": "pages/page_001.png",
                "processed_image_path": "pages/page_001_processed.png",
                "blocks": [
                    {"block_id": "empty_math", "type": "display_math"},
                    {"block_id": "mystery", "type": "unknown", "content": "illegible"},
                ],
            }
        ],
        "uncertain_items": [],
        "metadata": {"source_type": "image", "page_count": 1, "created_at": "now"},
    }
    (tmp_path / metadata.job_id / "outputs" / "structured.json").write_text(
        json.dumps(structured, ensure_ascii=False),
        encoding="utf-8",
    )

    result = generate_documents(store, metadata.job_id)

    markdown = (tmp_path / metadata.job_id / "outputs" / "faithful.md").read_text(
        encoding="utf-8"
    )
    latex = (tmp_path / metadata.job_id / "outputs" / "main.tex").read_text(
        encoding="utf-8"
    )
    metadata = store.read_job(metadata.job_id)
    assert "TODO: empty display math" in markdown
    assert "TODO: unknown block mystery: illegible" in markdown
    assert r"\textcolor{red}{TODO: empty display math" in latex
    assert result.warnings
    assert metadata.error_summary
    assert "empty display math" in metadata.error_summary


def test_generation_without_structured_json_fails_and_updates_job_status(tmp_path):
    store = JobStore(tmp_path)
    metadata = store.create_job(job_id="job_missing_structured", input_type="image", page_count=1)

    with pytest.raises(DocumentGenerationError):
        generate_documents(store, metadata.job_id)

    failed_metadata = store.read_job(metadata.job_id)
    assert failed_metadata.status == JobStatus.FAILED
    assert "Missing structured.json" in (failed_metadata.error_summary or "")
