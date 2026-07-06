from __future__ import annotations

from typing import Any


def generate_faithful_markdown(document: dict[str, Any]) -> tuple[str, list[str]]:
    lines: list[str] = []
    warnings: list[str] = []

    for page in document.get("pages", []):
        page_number = page.get("page_number", "?")
        lines.append(f"<!-- page {page_number} -->")
        for block in page.get("blocks", []):
            rendered = _render_block(block, page_number, warnings)
            if rendered:
                lines.append(rendered)
                lines.append("")

    return "\n".join(lines).strip() + "\n", warnings


def _render_block(
    block: dict[str, Any],
    page_number: int | str,
    warnings: list[str],
) -> str:
    block_id = str(block.get("block_id") or f"page_{page_number}_unknown")
    block_type = block.get("type") or "unknown"
    content = str(block.get("content") or "").strip()
    latex = str(block.get("latex") or "").strip()

    if block_type == "heading":
        if not content:
            warnings.append(f"Page {page_number} block {block_id}: empty heading")
            return f"## TODO: empty heading ({block_id})"
        return f"# {content}"

    if block_type == "paragraph":
        if not content:
            warnings.append(f"Page {page_number} block {block_id}: empty paragraph")
            return f"TODO: empty paragraph ({block_id})"
        return content

    if block_type == "inline_math":
        value = latex or content
        if not value:
            warnings.append(f"Page {page_number} block {block_id}: empty inline math")
            return f"TODO: empty inline math ({block_id})"
        return f"${value}$"

    if block_type == "display_math":
        value = latex or content
        if not value:
            warnings.append(f"Page {page_number} block {block_id}: empty display math")
            return f"TODO: empty display math ({block_id})"
        return f"$$\n{value}\n$$"

    if block_type == "derivation_step":
        parts: list[str] = []
        if content:
            parts.append(content)
        if latex:
            parts.append(f"$$\n{latex}\n$$")
        if not parts:
            warnings.append(f"Page {page_number} block {block_id}: empty derivation step")
            return f"TODO: empty derivation step ({block_id})"
        return "\n\n".join(parts)

    if block_type == "list":
        if not content:
            warnings.append(f"Page {page_number} block {block_id}: empty list")
            return f"- TODO: empty list ({block_id})"
        items = [item.strip() for item in content.splitlines() if item.strip()]
        return "\n".join(f"- {item.lstrip('- ').strip()}" for item in items)

    if block_type == "table_simple":
        if not content:
            warnings.append(f"Page {page_number} block {block_id}: empty table")
            return f"TODO: empty table ({block_id})"
        return content

    warnings.append(f"Page {page_number} block {block_id}: unsupported or unknown block")
    visible = content or latex or "(empty block)"
    return f"> TODO: unknown block {block_id}: {visible}"
