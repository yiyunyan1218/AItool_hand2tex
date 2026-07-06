from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import httpx

from backend.services.settings import get_settings


@dataclass(frozen=True)
class RepairCandidate:
    tex: str
    model: str
    summary: str


class RepairProvider(Protocol):
    name: str
    model: str

    def repair(self, *, tex: str, compile_log: str, attempt: int) -> RepairCandidate:
        """Return a minimally repaired main.tex candidate."""


class MockRepairProvider:
    name = "mock"
    model = "mock-latex-repair"

    def __init__(self, *, mode: str = "success"):
        self.mode = mode

    def repair(self, *, tex: str, compile_log: str, attempt: int) -> RepairCandidate:
        if self.mode == "fail":
            return RepairCandidate(
                tex=tex,
                model=self.model,
                summary="Mock failure: returned the original LaTeX unchanged.",
            )

        repaired = tex
        summary_parts: list[str] = []

        if r"\undefinedcommand" in repaired:
            repaired = repaired.replace(r"\undefinedcommand", r"\textbf{fixed}")
            summary_parts.append("Replaced undefined command with a standard LaTeX command.")

        if r"\begin{document}" in repaired and r"\end{document}" not in repaired:
            repaired = repaired.rstrip() + "\n\\end{document}\n"
            summary_parts.append("Added missing document terminator.")

        if not summary_parts:
            summary_parts.append("No known mock repair pattern matched.")

        return RepairCandidate(
            tex=repaired,
            model=self.model,
            summary=" ".join(summary_parts),
        )


class RepairProviderError(Exception):
    """Raised when a repair provider cannot return a usable candidate."""


class SiliconFlowRepairProvider:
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
        self.last_payload: dict | None = None

    @classmethod
    def from_settings(cls) -> "SiliconFlowRepairProvider":
        settings = get_settings()
        return cls(
            api_key=settings.siliconflow_api_key,
            base_url=settings.siliconflow_base_url,
            model=settings.siliconflow_repair_model,
            timeout_seconds=settings.siliconflow_timeout_seconds,
        )

    def repair(self, *, tex: str, compile_log: str, attempt: int) -> RepairCandidate:
        if not self.api_key:
            raise RepairProviderError("Missing SILICONFLOW_API_KEY for SiliconFlow repair provider.")
        if not self.model:
            raise RepairProviderError("Missing SILICONFLOW_REPAIR_MODEL for SiliconFlow repair provider.")

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You repair LaTeX compilation errors. Return only the full corrected "
                        "main.tex content. Make minimal syntax-only fixes. Do not add explanations, "
                        "do not remove source content, and do not change mathematical meaning."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Repair attempt {attempt}.\n\n"
                        "main.tex:\n"
                        f"{tex}\n\n"
                        "compile.log:\n"
                        f"{compile_log[-6000:]}"
                    ),
                },
            ],
            "temperature": 0,
        }
        self.last_payload = payload
        response_json = self._post_chat_completion(payload)
        candidate_tex = _extract_message_content(response_json)
        candidate_tex = _strip_fenced_code(candidate_tex)
        if not candidate_tex.strip():
            raise RepairProviderError("SiliconFlow repair returned empty content.")

        return RepairCandidate(
            tex=candidate_tex,
            model=self.model,
            summary="SiliconFlow repair candidate.",
        )

    def _post_chat_completion(self, payload: dict) -> dict:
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
            raise RepairProviderError("SiliconFlow repair request timed out.") from exc
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            raise RepairProviderError(f"SiliconFlow repair HTTP error {status_code}.") from exc
        except httpx.RequestError as exc:
            raise RepairProviderError(f"SiliconFlow repair network error: {exc}.") from exc
        except ValueError as exc:
            raise RepairProviderError("SiliconFlow repair returned invalid JSON.") from exc


def get_repair_provider() -> RepairProvider:
    settings = get_settings()
    if settings.repair_provider in {"siliconflow", "real"}:
        return SiliconFlowRepairProvider.from_settings()
    return MockRepairProvider()


def _extract_message_content(response_json: dict) -> str:
    try:
        content = response_json["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RepairProviderError("SiliconFlow repair response missing choices[0].message.content.") from exc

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
    raise RepairProviderError("SiliconFlow repair response content has unsupported format.")


def _strip_fenced_code(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return text
