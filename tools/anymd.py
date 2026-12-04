"""One entry point for all tools: file -> Markdown text.

Excel goes through our fast calamine converter, Word through our fixed-up mammoth pipeline,
everything else through markitdown.
markitdown is loaded lazily: it pulls in Magika (an ONNX model), which is slow to start.
"""

import logging
from pathlib import Path

import docx_md
import xlsx_md

logging.getLogger("pdfminer").setLevel(logging.ERROR)  # harmless font warnings, hundreds per PDF
_md = None


def to_markdown(path: str | Path) -> str:
    global _md
    suffix = Path(path).suffix.lower()
    if suffix in xlsx_md.EXCEL_SUFFIXES:
        return xlsx_md.convert(path)
    if suffix == ".docx":
        return docx_md.convert(path)
    if _md is None:
        from markitdown import MarkItDown

        _md = MarkItDown()
    return _md.convert(str(path)).text_content
