from __future__ import annotations

from pathlib import Path
from typing import Literal

import fitz
from PIL import Image, ImageEnhance, ImageOps, UnidentifiedImageError

from backend.schemas.job import JobStatus
from backend.schemas.page import PageAsset
from backend.services.job_store import JobStore


PDF_RENDER_DPI = 200
MAX_PROCESSED_IMAGE_EDGE = 2000
CONTRAST_FACTOR = 1.25

PageVariant = Literal["original", "processed"]


class PageProcessingError(Exception):
    """Raised when page images cannot be generated or preprocessed."""


class PageImageNotFoundError(FileNotFoundError):
    """Raised when a requested page image is missing."""


def prepare_pages_for_job(job_store: JobStore, job_id: str) -> list[PageAsset]:
    metadata = job_store.update_status(job_id, JobStatus.PREPROCESSING)
    job_dir = job_store.job_dir(job_id)
    input_file = _find_original_input(job_dir)

    try:
        if metadata.input_type == "pdf":
            pages = _render_pdf_pages(input_file, job_dir / "pages")
        elif metadata.input_type == "image":
            pages = [_normalize_image_input(input_file, job_dir / "pages")]
        else:
            raise PageProcessingError(f"Unsupported input type: {metadata.input_type}")

        processed_pages = [_preprocess_page(page) for page in pages]
    except Exception as exc:
        message = f"Page preprocessing failed: {exc}"
        job_store.update_status(job_id, JobStatus.FAILED, error_summary=message)
        raise PageProcessingError(message) from exc

    job_store.write_job(
        metadata.model_copy(
            update={
                "page_count": len(processed_pages),
                "status": JobStatus.UPLOADED,
                "error_summary": None,
            }
        )
    )
    return processed_pages


def list_page_assets(job_store: JobStore, job_id: str) -> list[PageAsset]:
    metadata = job_store.read_job(job_id)
    page_count = metadata.page_count or 0
    pages_dir = job_store.job_dir(job_id) / "pages"
    assets: list[PageAsset] = []

    for page_number in range(1, page_count + 1):
        original_path = pages_dir / f"page_{page_number:03d}.png"
        processed_path = pages_dir / f"page_{page_number:03d}_processed.png"
        if original_path.exists() and processed_path.exists():
            assets.append(_page_asset(page_number, original_path, processed_path))

    return assets


def get_page_image_path(
    job_store: JobStore,
    job_id: str,
    page_number: int,
    variant: PageVariant,
) -> Path:
    job_store.read_job(job_id)
    if page_number < 1:
        raise PageImageNotFoundError(f"Invalid page number: {page_number}")

    suffix = "_processed" if variant == "processed" else ""
    image_path = job_store.job_dir(job_id) / "pages" / f"page_{page_number:03d}{suffix}.png"
    if not image_path.exists():
        raise PageImageNotFoundError(f"Missing page image: {page_number} ({variant})")

    return image_path


def _find_original_input(job_dir: Path) -> Path:
    candidates = sorted((job_dir / "input").glob("original.*"))
    if len(candidates) != 1:
        raise PageProcessingError("Expected exactly one original input file.")
    return candidates[0]


def _render_pdf_pages(input_file: Path, pages_dir: Path) -> list[PageAsset]:
    try:
        document = fitz.open(input_file)
    except Exception as exc:
        raise PageProcessingError("Cannot open PDF for page rendering.") from exc

    with document:
        rendered_pages: list[PageAsset] = []
        matrix = fitz.Matrix(PDF_RENDER_DPI / 72, PDF_RENDER_DPI / 72)

        for page_index in range(document.page_count):
            page_number = page_index + 1
            original_path = pages_dir / f"page_{page_number:03d}.png"
            pixmap = document[page_index].get_pixmap(matrix=matrix, alpha=False)
            pixmap.save(original_path)
            rendered_pages.append(
                _page_asset(
                    page_number,
                    original_path,
                    pages_dir / f"page_{page_number:03d}_processed.png",
                )
            )

    return rendered_pages


def _normalize_image_input(input_file: Path, pages_dir: Path) -> PageAsset:
    original_path = pages_dir / "page_001.png"
    processed_path = pages_dir / "page_001_processed.png"

    try:
        with Image.open(input_file) as image:
            normalized = ImageOps.exif_transpose(image).convert("RGB")
            normalized.save(original_path, "PNG")
    except (UnidentifiedImageError, OSError) as exc:
        raise PageProcessingError("Cannot normalize uploaded image.") from exc

    return _page_asset(1, original_path, processed_path)


def _preprocess_page(page: PageAsset) -> PageAsset:
    original_path = Path(page.original_path)
    processed_path = Path(page.processed_path)

    try:
        with Image.open(original_path) as image:
            processed = ImageOps.exif_transpose(image).convert("L")
            processed = _resize_to_max_edge(processed, MAX_PROCESSED_IMAGE_EDGE)
            processed = ImageEnhance.Contrast(processed).enhance(CONTRAST_FACTOR)
            processed.save(processed_path, "PNG")
    except (UnidentifiedImageError, OSError) as exc:
        raise PageProcessingError(f"Cannot preprocess page {page.page_number}.") from exc

    return page


def _resize_to_max_edge(image: Image.Image, max_edge: int) -> Image.Image:
    width, height = image.size
    longest_edge = max(width, height)
    if longest_edge <= max_edge:
        return image

    scale = max_edge / longest_edge
    next_size = (max(1, int(width * scale)), max(1, int(height * scale)))
    return image.resize(next_size, Image.Resampling.LANCZOS)


def _page_asset(page_number: int, original_path: Path, processed_path: Path) -> PageAsset:
    return PageAsset(
        page_id=f"page_{page_number:03d}",
        page_number=page_number,
        original_path=original_path.as_posix(),
        processed_path=processed_path.as_posix(),
    )
