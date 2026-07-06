from __future__ import annotations

from backend.schemas.document import DocumentLanguage


def detect_document_language(texts: list[str]) -> DocumentLanguage:
    combined = "".join(texts)
    cjk_count = sum(1 for char in combined if "\u4e00" <= char <= "\u9fff")
    latin_count = sum(1 for char in combined if char.isascii() and char.isalpha())

    if cjk_count == 0 and latin_count > 0:
        return "en"

    return "zh"
