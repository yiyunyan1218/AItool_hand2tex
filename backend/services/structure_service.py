from __future__ import annotations

from typing import Any

from backend.schemas.block import BlockType, DocumentBlock, UncertainItem
from backend.schemas.document import (
    DocumentMetadata,
    DocumentPage,
    StructuredDocument,
)
from backend.schemas.job import JobMetadata
from backend.schemas.page import PageAsset
from backend.services.language_service import detect_document_language


ALLOWED_BLOCK_TYPES = set(BlockType.__args__)


def build_structured_document(
    *,
    metadata: JobMetadata,
    pages: list[PageAsset],
    raw_pages: list[dict[str, Any]],
) -> StructuredDocument:
    page_lookup = {page.page_number: page for page in pages}
    document_pages: list[DocumentPage] = []
    uncertain_items: list[UncertainItem] = []
    language_texts: list[str] = []
    title = "Untitled Notes"

    for raw_page in sorted(raw_pages, key=lambda item: int(item["page_number"])):
        page_number = int(raw_page["page_number"])
        page_asset = page_lookup[page_number]
        blocks: list[DocumentBlock] = []

        for raw_block in raw_page.get("blocks", []):
            block = _document_block(raw_block)
            if title == "Untitled Notes" and block.type == "heading" and block.content:
                title = block.content
            language_texts.extend([block.content, block.latex or ""])
            blocks.append(block)

            if block.uncertain:
                uncertain_items.append(
                    UncertainItem(
                        page_number=page_number,
                        block_id=block.block_id,
                        issue=str(raw_block.get("issue") or "uncertain recognition"),
                        candidates=[str(item) for item in raw_block.get("candidates", [])],
                        raw_text=str(raw_block.get("raw_text") or block.content),
                    )
                )

        document_pages.append(
            DocumentPage(
                page_id=page_asset.page_id,
                page_number=page_number,
                original_image_path=page_asset.original_path,
                processed_image_path=page_asset.processed_path,
                blocks=blocks,
            )
        )

    return StructuredDocument(
        document_id=f"doc_{metadata.job_id}",
        job_id=metadata.job_id,
        title=title,
        language=detect_document_language(language_texts),
        pages=document_pages,
        uncertain_items=uncertain_items,
        metadata=DocumentMetadata(
            source_type=metadata.input_type,
            page_count=len(document_pages),
            created_at=metadata.created_at.isoformat(),
        ),
    )


def _document_block(raw_block: dict[str, Any]) -> DocumentBlock:
    raw_type = str(raw_block.get("type") or "unknown")
    block_type = raw_type if raw_type in ALLOWED_BLOCK_TYPES else "unknown"

    return DocumentBlock(
        block_id=str(raw_block.get("block_id") or "block_unknown"),
        type=block_type,  # type: ignore[arg-type]
        content=str(raw_block.get("content") or ""),
        latex=raw_block.get("latex"),
        confidence=raw_block.get("confidence"),
        uncertain=bool(raw_block.get("uncertain", False)),
        bbox=raw_block.get("bbox"),
    )
