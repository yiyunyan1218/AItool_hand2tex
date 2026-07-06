from __future__ import annotations

from pathlib import Path
import re
import shutil
import subprocess
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, TemplateError


LATEX_SPECIAL_CHARS = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}

DISPLAY_MATH_PATTERN = re.compile(r"\$\$(.*?)\$\$", re.DOTALL)
INLINE_MATH_PATTERN = re.compile(r"(?<!\\)\$(.*?)(?<!\\)\$", re.DOTALL)
DISPLAY_MATH_FULL_PATTERN = re.compile(r"^\s*\$\$(.*?)\$\$\s*$", re.DOTALL)
INLINE_MATH_FULL_PATTERN = re.compile(r"^\s*\$(.*?)\$\s*$", re.DOTALL)
LATEX_TEXT_SPACING_PATTERN = re.compile(r"\\(?:qquad|quad|hfill|,|;|!)(?:\s*)")
ALIGN_RELATION_PATTERN = re.compile(
    r"(\\geqslant|\\leqslant|\\geq|\\leq|\\ge|\\le|\\approx|\\sim|=|>|<)"
)


class LatexGenerationError(Exception):
    """Raised when the LaTeX template cannot be rendered."""


def generate_main_tex(
    document: dict[str, Any],
    *,
    markdown: str | None = None,
    template_dir: Path | None = None,
) -> tuple[str, list[str]]:
    warnings: list[str] = []
    language = document.get("language") if document.get("language") in {"zh", "en"} else "zh"
    body = _render_body_from_pandoc(document, markdown, warnings)
    template_name = "zh_notes.tex.j2" if language == "zh" else "en_notes.tex.j2"
    templates_path = template_dir or Path(__file__).resolve().parents[1] / "templates"

    try:
        environment = Environment(
            loader=FileSystemLoader(templates_path),
            autoescape=False,
            undefined=StrictUndefined,
            keep_trailing_newline=True,
        )
        template = environment.get_template(template_name)
        return template.render(title=_escape_text(document.get("title") or "HandNote2TeX Notes"), body=body), warnings
    except TemplateError as exc:
        raise LatexGenerationError(f"Failed to render LaTeX template {template_name}: {exc}") from exc


def _render_body_from_pandoc(
    document: dict[str, Any],
    markdown: str | None,
    warnings: list[str],
) -> str:
    source_markdown = markdown
    if source_markdown is None:
        from backend.services.markdown_service import generate_faithful_markdown

        source_markdown, markdown_warnings = generate_faithful_markdown(document)
        warnings.extend(markdown_warnings)

    try:
        return _run_pandoc_to_latex(source_markdown)
    except LatexGenerationError as exc:
        warnings.append(f"{exc}; used legacy LaTeX renderer")
        return _render_body(document, warnings)


def _run_pandoc_to_latex(markdown: str) -> str:
    pandoc_path = shutil.which("pandoc")
    if pandoc_path is None:
        raise LatexGenerationError("Pandoc executable not found")

    command = [
        pandoc_path,
        "-f",
        "markdown+tex_math_dollars+raw_tex",
        "-t",
        "latex",
        "--wrap=none",
    ]
    try:
        completed = subprocess.run(
            command,
            input=markdown,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise LatexGenerationError(f"Pandoc conversion failed: {exc}") from exc

    if completed.returncode != 0:
        stderr = completed.stderr.strip() or "no stderr"
        raise LatexGenerationError(f"Pandoc conversion failed: {stderr}")

    body = completed.stdout.strip()
    if not body:
        raise LatexGenerationError("Pandoc conversion produced empty LaTeX output")
    return body


def _render_body(document: dict[str, Any], warnings: list[str]) -> str:
    chunks: list[str] = []
    for page in document.get("pages", []):
        page_number = page.get("page_number", "?")
        chunks.append(f"% page {page_number}")
        for block in page.get("blocks", []):
            rendered = _render_block(block, page_number, warnings)
            if rendered:
                chunks.append(rendered)
                chunks.append("")
    return "\n".join(chunks).strip()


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
            return _todo(f"empty heading ({block_id})")
        return rf"\section*{{{_escape_text(content)}}}"

    if block_type == "paragraph":
        if not content:
            warnings.append(f"Page {page_number} block {block_id}: empty paragraph")
            return _todo(f"empty paragraph ({block_id})")
        return _render_rich_text(content)

    if block_type == "inline_math":
        value = latex or content
        if not value:
            warnings.append(f"Page {page_number} block {block_id}: empty inline math")
            return _todo(f"empty inline math ({block_id})")
        return rf"\({value}\)"

    if block_type == "display_math":
        value = latex or content
        if not value:
            warnings.append(f"Page {page_number} block {block_id}: empty display math")
            return _todo(f"empty display math ({block_id})")
        return "\\[\n" + value + "\n\\]"

    if block_type == "derivation_step":
        parts: list[str] = []
        if content:
            parts.append(_escape_text(content))
        if latex:
            parts.append("\\begin{align*}\n" + latex + "\n\\end{align*}")
        if not parts:
            warnings.append(f"Page {page_number} block {block_id}: empty derivation step")
            return _todo(f"empty derivation step ({block_id})")
        return "\n\n".join(parts)

    if block_type == "list":
        if not content:
            warnings.append(f"Page {page_number} block {block_id}: empty list")
            return _todo(f"empty list ({block_id})")
        items = [item.strip().lstrip("- ").strip() for item in content.splitlines() if item.strip()]
        escaped_items = "\n".join(rf"\item {_escape_text(item)}" for item in items)
        return "\\begin{itemize}\n" + escaped_items + "\n\\end{itemize}"

    if block_type == "table_simple":
        if not content:
            warnings.append(f"Page {page_number} block {block_id}: empty table")
            return _todo(f"empty table ({block_id})")
        return _todo(f"simple table needs manual check ({block_id}): {content}")

    warnings.append(f"Page {page_number} block {block_id}: unsupported or unknown block")
    visible = content or latex or "(empty block)"
    return _todo(f"unknown block {block_id}: {visible}")


def _escape_text(value: str) -> str:
    return "".join(LATEX_SPECIAL_CHARS.get(char, char) for char in value)


def _render_rich_text(value: str) -> str:
    paragraphs = [paragraph.strip() for paragraph in re.split(r"\n\s*\n", value) if paragraph.strip()]
    if paragraphs:
        return _render_rich_paragraphs(paragraphs)

    chunks: list[str] = []
    cursor = 0

    for match in DISPLAY_MATH_PATTERN.finditer(value):
        before = value[cursor : match.start()]
        rendered_before = _render_inline_math(before).strip()
        if rendered_before:
            chunks.append(rendered_before)

        math = match.group(1).strip()
        if math:
            chunks.append("\\[\n" + math + "\n\\]")
        cursor = match.end()

    tail = _render_inline_math(value[cursor:]).strip()
    if tail:
        chunks.append(tail)

    return "\n\n".join(chunks)


def _render_rich_paragraphs(paragraphs: list[str]) -> str:
    chunks: list[str] = []
    math_group: list[str] = []

    def flush_math_group() -> None:
        if not math_group:
            return
        chunks.append(_render_math_group(math_group))
        math_group.clear()

    for paragraph in paragraphs:
        if paragraph.strip() == "---":
            flush_math_group()
            chunks.append(r"\par\medskip\hrule\medskip")
            continue

        math = _extract_standalone_math(paragraph)
        if math is not None and _math_can_align(math):
            math_group.append(math)
            continue

        flush_math_group()
        if math is not None:
            chunks.append("\\[\n" + _clean_math(math) + "\n\\]")
        else:
            rendered = _render_inline_math(paragraph).strip()
            if rendered:
                chunks.append(rendered)

    flush_math_group()
    return "\n\n".join(chunks)


def _extract_standalone_math(value: str) -> str | None:
    display_match = DISPLAY_MATH_FULL_PATTERN.match(value)
    if display_match:
        math = display_match.group(1).strip()
        return math if "$$" not in math else None

    inline_match = INLINE_MATH_FULL_PATTERN.match(value)
    if inline_match:
        math = inline_match.group(1).strip()
        return math if "$" not in math else None

    return None


def _math_can_align(value: str) -> bool:
    return "\\begin{" not in value and "\\end{" not in value


def _render_math_group(lines: list[str]) -> str:
    cleaned_lines = [_clean_math(line) for line in lines if _clean_math(line)]
    if not cleaned_lines:
        return ""
    if len(cleaned_lines) == 1:
        return "\\[\n" + cleaned_lines[0] + "\n\\]"

    rows = [_align_math_line(line) for line in cleaned_lines]
    return "\\begin{align*}\n" + "\\\\\n".join(rows) + "\n\\end{align*}"


def _clean_math(value: str) -> str:
    return value.strip().removeprefix(r"\displaystyle").strip()


def _align_math_line(value: str) -> str:
    line = _clean_math(value)
    if "&" in line:
        return line
    if line.startswith("="):
        return "&" + line

    match = ALIGN_RELATION_PATTERN.search(line)
    if match:
        return line[: match.start()] + "&" + line[match.start() :]
    return line


def _render_inline_math(value: str) -> str:
    lines = value.splitlines()
    rendered_lines = [_render_inline_math_line(line) for line in lines]
    return "\n".join(rendered_lines)


def _render_inline_math_line(value: str) -> str:
    if value.strip() == "---":
        return r"\par\medskip\hrule\medskip"

    chunks: list[str] = []
    cursor = 0
    for match in INLINE_MATH_PATTERN.finditer(value):
        chunks.append(_escape_text(_clean_text_segment(value[cursor : match.start()])))
        math = match.group(1).strip()
        chunks.append(rf"\({_clean_math(math)}\)" if math else r"\(\)")
        cursor = match.end()
    chunks.append(_escape_text(_clean_text_segment(value[cursor:])))
    return "".join(chunks)


def _clean_text_segment(value: str) -> str:
    return LATEX_TEXT_SPACING_PATTERN.sub("", value)


def _todo(value: str) -> str:
    return rf"\textcolor{{red}}{{TODO: {_escape_text(value)}}}"
