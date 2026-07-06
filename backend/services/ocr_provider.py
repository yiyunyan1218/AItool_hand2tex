from __future__ import annotations

import base64
import mimetypes
from pathlib import Path
from typing import Any, Protocol

import httpx

from backend.schemas.page import PageAsset
from backend.services.settings import get_settings


class OCRProvider(Protocol):
    name: str

    def recognize_page(self, page: PageAsset) -> dict[str, Any]:
        """Recognize a processed page image and return provider-native data."""


class MockOCRProvider:
    name = "mock"
    model = "mock-handnote2tex-ocr"

    def recognize_page(self, page: PageAsset) -> dict[str, Any]:
        processed_path = Path(page.processed_path)
        return {
            "provider": self.name,
            "model": self.model,
            "page_id": page.page_id,
            "page_number": page.page_number,
            "processed_image_path": processed_path.as_posix(),
            "blocks": [
                {
                    "block_id": f"{page.page_id}_block_001",
                    "type": "heading",
                    "content": f"第 {page.page_number} 页贝叶斯假设检验",
                    "confidence": 0.99,
                    "uncertain": False,
                },
                {
                    "block_id": f"{page.page_id}_block_002",
                    "type": "paragraph",
                    "content": "考虑两个假设 H_0 和 H_1，并比较后验 odds。",
                    "confidence": 0.95,
                    "uncertain": False,
                },
                {
                    "block_id": f"{page.page_id}_block_003",
                    "type": "display_math",
                    "content": "",
                    "latex": r"\frac{\alpha_0}{\alpha_1}=\frac{\pi_0}{\pi_1}\cdot\frac{m_0(x)}{m_1(x)}",
                    "confidence": 0.93,
                    "uncertain": False,
                },
                {
                    "block_id": f"{page.page_id}_block_004",
                    "type": "derivation_step",
                    "content": "如果该比值大于 1，则更支持 H_0。",
                    "latex": r"\frac{\alpha_0}{\alpha_1} > 1",
                    "confidence": 0.9,
                    "uncertain": False,
                },
                {
                    "block_id": f"{page.page_id}_block_005",
                    "type": "unknown",
                    "content": "TODO: 不确定符号可能是 alpha 或 a。",
                    "confidence": 0.42,
                    "uncertain": True,
                    "issue": "unclear symbol",
                    "candidates": [r"\alpha", "a"],
                    "raw_text": "unclear handwritten symbol near posterior odds",
                },
            ],
        }


class OCRProviderError(Exception):
    """Raised when an OCR provider cannot return usable page content."""


class SiliconFlowOCRProvider:
    name = "siliconflow"

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str,
        model: str,
        timeout_seconds: float,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.last_payload: dict[str, Any] | None = None

    @classmethod
    def from_settings(cls) -> "SiliconFlowOCRProvider":
        settings = get_settings()
        return cls(
            api_key=settings.siliconflow_api_key,
            base_url=settings.siliconflow_base_url,
            model=settings.siliconflow_ocr_model,
            timeout_seconds=settings.siliconflow_timeout_seconds,
        )

    def recognize_page(self, page: PageAsset) -> dict[str, Any]:
        if not self.api_key:
            raise OCRProviderError("Missing SILICONFLOW_API_KEY for SiliconFlow OCR provider.")

        image_url = _page_data_url(Path(page.processed_path))
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Faithfully transcribe this handwritten math note page. "
                                "Keep page order, preserve formulas as LaTeX where possible, "
                                "mark uncertain content, and do not add explanations."
                            ),
                        },
                        {"type": "image_url", "image_url": {"url": image_url}},
                    ],
                }
            ],
            "temperature": 0,
        }
        self.last_payload = payload
        response_json = self._post_chat_completion(payload)
        content = _extract_message_content(response_json)
        if not content.strip():
            raise OCRProviderError("SiliconFlow OCR returned empty content.")

        return {
            "provider": self.name,
            "model": self.model,
            "page_id": page.page_id,
            "page_number": page.page_number,
            "processed_image_path": Path(page.processed_path).as_posix(),
            "request_format": "openai-compatible chat.completions image_url",
            "raw_response": response_json,
            "content": content,
            "blocks": [
                {
                    "block_id": f"{page.page_id}_block_001",
                    "type": "paragraph",
                    "content": content,
                    "confidence": None,
                    "uncertain": False,
                }
            ],
        }

    def _post_chat_completion(self, payload: dict[str, Any]) -> dict[str, Any]:
        endpoint = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.post(endpoint, headers=headers, json=payload)
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException as exc:
            raise OCRProviderError("SiliconFlow OCR request timed out.") from exc
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            raise OCRProviderError(f"SiliconFlow OCR HTTP error {status_code}.") from exc
        except httpx.RequestError as exc:
            raise OCRProviderError(f"SiliconFlow OCR network error: {exc}.") from exc
        except ValueError as exc:
            raise OCRProviderError("SiliconFlow OCR returned invalid JSON.") from exc


def get_ocr_provider() -> OCRProvider:
    settings = get_settings()
    if settings.ocr_provider in {"siliconflow", "real"}:
        return SiliconFlowOCRProvider.from_settings()
    return MockOCRProvider()


def _page_data_url(path: Path) -> str:
    if not path.exists():
        raise OCRProviderError(f"Processed page image does not exist: {path}.")
    mime_type = mimetypes.guess_type(path.name)[0] or "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def _extract_message_content(response_json: dict[str, Any]) -> str:
    try:
        content = response_json["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise OCRProviderError("SiliconFlow OCR response missing choices[0].message.content.") from exc

    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text") or item.get("content")
                if text:
                    parts.append(str(text))
        return "\n".join(parts)
    raise OCRProviderError("SiliconFlow OCR response content has unsupported format.")
