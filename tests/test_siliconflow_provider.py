from __future__ import annotations

import json

import pytest
from PIL import Image

from backend.schemas.job import JobStatus
from backend.schemas.page import PageAsset
from backend.services.job_store import JobStore
from backend.services.ocr_provider import (
    OCRProviderError,
    SiliconFlowOCRProvider,
    get_ocr_provider,
)
from backend.services.recognition_service import RecognitionError, recognize_job
from backend.services.repair_provider import (
    RepairProviderError,
    SiliconFlowRepairProvider,
    get_repair_provider,
)


def make_page(tmp_path) -> PageAsset:
    image_path = tmp_path / "page_001_processed.png"
    Image.new("RGB", (20, 20), color="white").save(image_path)
    return PageAsset(
        page_id="page_001",
        page_number=1,
        original_path=image_path.as_posix(),
        processed_path=image_path.as_posix(),
    )


class FakeOCRProvider(SiliconFlowOCRProvider):
    def __init__(self, tmp_path):
        super().__init__(
            api_key="test-key",
            base_url="https://api.siliconflow.cn/v1",
            model="deepseek-ai/DeepSeek-OCR",
            timeout_seconds=3,
        )
        self.tmp_path = tmp_path

    def _post_chat_completion(self, payload):
        return {
            "choices": [
                {
                    "message": {
                        "content": "Bayesian note with $H_0$ and $H_1$."
                    }
                }
            ]
        }


def test_provider_factory_defaults_to_mock_without_network(monkeypatch):
    monkeypatch.delenv("OCR_PROVIDER", raising=False)
    monkeypatch.delenv("REPAIR_PROVIDER", raising=False)

    assert get_ocr_provider().name == "mock"
    assert get_repair_provider().name == "mock"


def test_siliconflow_ocr_missing_api_key_has_clear_error(tmp_path):
    provider = SiliconFlowOCRProvider(
        api_key=None,
        base_url="https://api.siliconflow.cn/v1",
        model="deepseek-ai/DeepSeek-OCR",
        timeout_seconds=3,
    )

    with pytest.raises(OCRProviderError, match="SILICONFLOW_API_KEY"):
        provider.recognize_page(make_page(tmp_path))


def test_siliconflow_ocr_builds_image_url_request_and_parses_content(tmp_path):
    provider = FakeOCRProvider(tmp_path)

    raw_page = provider.recognize_page(make_page(tmp_path))

    assert provider.last_payload is not None
    assert provider.last_payload["model"] == "deepseek-ai/DeepSeek-OCR"
    content = provider.last_payload["messages"][0]["content"]
    assert content[0]["type"] == "text"
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert raw_page["provider"] == "siliconflow"
    assert raw_page["blocks"][0]["content"].startswith("Bayesian note")


def test_siliconflow_ocr_empty_response_fails(tmp_path):
    class EmptyOCRProvider(FakeOCRProvider):
        def _post_chat_completion(self, payload):
            return {"choices": [{"message": {"content": ""}}]}

    with pytest.raises(OCRProviderError, match="empty content"):
        EmptyOCRProvider(tmp_path).recognize_page(make_page(tmp_path))


def test_recognition_preserves_failed_page_raw_and_partial_aggregate(tmp_path):
    store = JobStore(tmp_path)
    metadata = store.create_job(job_id="ocr_fail", input_type="image", page_count=1)
    pages_dir = tmp_path / metadata.job_id / "pages"
    Image.new("RGB", (20, 20), color="white").save(pages_dir / "page_001.png")
    Image.new("RGB", (20, 20), color="white").save(
        pages_dir / "page_001_processed.png"
    )

    class FailingProvider:
        name = "failing-provider"

        def recognize_page(self, page):
            raise OCRProviderError("simulated timeout")

    with pytest.raises(RecognitionError, match="simulated timeout"):
        recognize_job(store, metadata.job_id, provider=FailingProvider())

    failed_page = json.loads(
        (tmp_path / metadata.job_id / "ocr" / "page_001_raw.json").read_text(
            encoding="utf-8"
        )
    )
    aggregate = json.loads(
        (tmp_path / metadata.job_id / "outputs" / "ocr_raw.json").read_text(
            encoding="utf-8"
        )
    )
    assert failed_page["error"] == "simulated timeout"
    assert aggregate["partial"] is True
    assert store.read_job(metadata.job_id).status == JobStatus.FAILED


def test_siliconflow_repair_strips_fenced_latex_and_parses_content():
    class FakeRepairProvider(SiliconFlowRepairProvider):
        def _post_chat_completion(self, payload):
            return {
                "choices": [
                    {
                        "message": {
                            "content": "```latex\n\\begin{document}\nfixed\n\\end{document}\n```"
                        }
                    }
                ]
            }

    provider = FakeRepairProvider(
        api_key="test-key",
        base_url="https://api.siliconflow.cn/v1",
        model="deepseek-ai/DeepSeek-V3",
        timeout_seconds=3,
    )

    candidate = provider.repair(
        tex="\\begin{document}\nbroken",
        compile_log="Undefined control sequence",
        attempt=1,
    )

    assert provider.last_payload is not None
    assert provider.last_payload["model"] == "deepseek-ai/DeepSeek-V3"
    assert candidate.tex.startswith("\\begin{document}")
    assert "```" not in candidate.tex


def test_siliconflow_repair_empty_response_fails():
    class EmptyRepairProvider(SiliconFlowRepairProvider):
        def _post_chat_completion(self, payload):
            return {"choices": [{"message": {"content": ""}}]}

    provider = EmptyRepairProvider(
        api_key="test-key",
        base_url="https://api.siliconflow.cn/v1",
        model="deepseek-ai/DeepSeek-V3",
        timeout_seconds=3,
    )

    with pytest.raises(RepairProviderError, match="empty content"):
        provider.repair(tex="abc", compile_log="log", attempt=1)
