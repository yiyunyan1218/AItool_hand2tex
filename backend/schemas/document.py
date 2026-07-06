from typing import Literal

from pydantic import BaseModel

from backend.schemas.block import DocumentBlock, UncertainItem


DocumentLanguage = Literal["zh", "en"]


class DocumentMetadata(BaseModel):
    source_type: str
    page_count: int
    created_at: str


class DocumentPage(BaseModel):
    page_id: str
    page_number: int
    original_image_path: str
    processed_image_path: str
    blocks: list[DocumentBlock]


class StructuredDocument(BaseModel):
    document_id: str
    job_id: str
    title: str
    language: DocumentLanguage
    mode: Literal["faithful"] = "faithful"
    pages: list[DocumentPage]
    uncertain_items: list[UncertainItem]
    metadata: DocumentMetadata
