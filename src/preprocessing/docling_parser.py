"""Single-conversion Docling adapter used by all preprocessing consumers."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
from typing import Any

from .models import DoclingParseResult, LoadedDocument


ConverterFactory = Callable[[], Any]


class DoclingParser:
    """Convert a document once and share the conversion result.

    The adapter deliberately exposes a small, version-tolerant boundary.  It
    stores successful and failed results by document/config/page selection so
    table and visual processors never invoke Docling independently.
    """

    def __init__(
        self,
        converter_factory: ConverterFactory | None = None,
        *,
        config: dict[str, Any] | None = None,
    ) -> None:
        self._converter_factory = converter_factory
        self.config = config or {}
        encoded = json.dumps(self.config, sort_keys=True, default=str).encode("utf-8")
        self.config_hash = sha256(encoded).hexdigest()
        self._cache: dict[tuple[str, tuple[int, ...] | None, str], DoclingParseResult] = {}

    @staticmethod
    def parser_version() -> str:
        try:
            return version("docling")
        except PackageNotFoundError:
            return "unavailable"

    def _make_converter(self) -> Any:
        if self._converter_factory is not None:
            return self._converter_factory()
        model_cache_dir = self.config.get("model_cache_dir")
        if model_cache_dir:
            cache_path = Path(str(model_cache_dir)).resolve()
            cache_path.mkdir(parents=True, exist_ok=True)
            os.environ.setdefault("HF_HOME", str(cache_path))
        from docling.document_converter import DocumentConverter

        # Configuration remains deliberately conservative.  More expensive
        # OCR/table options are provided by a caller-owned converter factory.
        return DocumentConverter()

    def parse(
        self,
        loaded: LoadedDocument,
        page_numbers: Sequence[int] | None = None,
    ) -> DoclingParseResult:
        """Return one cached conversion for a document/page selection."""

        selected = tuple(sorted(set(page_numbers))) if page_numbers else None
        key = (loaded.file_sha256, selected, self.config_hash)
        if key in self._cache:
            return self._cache[key]

        warnings: list[str] = []
        try:
            converter = self._make_converter()
            convert_kwargs: dict[str, Any] = {}
            if selected:
                if selected[0] < 1 or selected[-1] > loaded.page_count:
                    raise ValueError("selected Docling pages are outside the PDF page range")
                if selected != tuple(range(selected[0], selected[-1] + 1)):
                    warnings.append(
                        "Docling accepts a contiguous page range; intervening pages were included"
                    )
                convert_kwargs["page_range"] = (selected[0], selected[-1])

            try:
                conversion = converter.convert(str(loaded.path), **convert_kwargs)
            except TypeError as exc:
                if not convert_kwargs:
                    raise
                warnings.append(
                    f"installed Docling does not accept page_range; converted the full document: {exc}"
                )
                conversion = converter.convert(str(loaded.path))

            document = getattr(conversion, "document", conversion)
            exported = _export_document(document)
            result = DoclingParseResult(
                document_id=loaded.document_id,
                document=document,
                exported=exported,
                parser_version=self.parser_version(),
                parser_config_hash=self.config_hash,
                success=True,
                warnings=warnings,
            )
        except Exception as exc:  # Docling is optional and must fail safely.
            result = DoclingParseResult(
                document_id=loaded.document_id,
                document=None,
                exported=None,
                parser_version=self.parser_version(),
                parser_config_hash=self.config_hash,
                success=False,
                warnings=warnings,
                error=f"{type(exc).__name__}: {exc}",
            )

        self._cache[key] = result
        return result


def _export_document(document: Any) -> dict[str, Any] | None:
    """Export across Docling versions without depending on private classes."""

    for method_name in ("export_to_dict", "model_dump", "dict"):
        method = getattr(document, method_name, None)
        if callable(method):
            value = method()
            if isinstance(value, dict):
                return value
    if isinstance(document, dict):
        return document
    return None


def parse_with_docling(
    loaded: LoadedDocument,
    page_numbers: Sequence[int] | None = None,
    *,
    parser: DoclingParser | None = None,
) -> DoclingParseResult:
    """Functional facade used by the unified pipeline."""

    return (parser or DoclingParser()).parse(loaded, page_numbers)
