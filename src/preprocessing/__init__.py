"""Annual-report preprocessing package.

Concrete processors are imported lazily by the unified pipeline so optional
Docling/OCR dependencies do not make schema-only imports expensive.
"""

from .models import DoclingParseResult, LoadedDocument, PDFInspection
from .pipeline import PreprocessingConfig, PreprocessingResult, parse_document

__all__ = [
    "DoclingParseResult",
    "LoadedDocument",
    "PDFInspection",
    "PreprocessingConfig",
    "PreprocessingResult",
    "parse_document",
]
