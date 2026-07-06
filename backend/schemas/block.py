from typing import Literal

from pydantic import BaseModel


BlockType = Literal[
    "heading",
    "paragraph",
    "inline_math",
    "display_math",
    "derivation_step",
    "list",
    "table_simple",
    "unknown",
]


class DocumentBlock(BaseModel):
    block_id: str
    type: BlockType
    content: str = ""
    latex: str | None = None
    confidence: float | None = None
    uncertain: bool = False
    bbox: list[float] | None = None


class UncertainItem(BaseModel):
    page_number: int
    block_id: str
    issue: str
    candidates: list[str] = []
    raw_text: str = ""
