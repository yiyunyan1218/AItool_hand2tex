from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


BACKEND_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_ROOT / ".env")


@dataclass(frozen=True)
class AppSettings:
    ocr_provider: str
    repair_provider: str
    siliconflow_api_key: str | None
    siliconflow_base_url: str
    siliconflow_ocr_model: str
    siliconflow_repair_model: str
    siliconflow_timeout_seconds: float


def get_settings() -> AppSettings:
    return AppSettings(
        ocr_provider=_env("OCR_PROVIDER", "mock").lower(),
        repair_provider=_env("REPAIR_PROVIDER", "mock").lower(),
        siliconflow_api_key=_env("SILICONFLOW_API_KEY", "").strip() or None,
        siliconflow_base_url=_env("SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1").rstrip("/"),
        siliconflow_ocr_model=_env("SILICONFLOW_OCR_MODEL", "deepseek-ai/DeepSeek-OCR"),
        siliconflow_repair_model=_env("SILICONFLOW_REPAIR_MODEL", "deepseek-ai/DeepSeek-V3"),
        siliconflow_timeout_seconds=float(_env("SILICONFLOW_TIMEOUT_SECONDS", "60")),
    )


def _env(name: str, default: str) -> str:
    return os.getenv(name, default)
