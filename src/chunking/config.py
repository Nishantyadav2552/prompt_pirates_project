"""Shared Stage 3 chunking configuration and stable identifier helpers."""

from dataclasses import dataclass
from hashlib import sha256


@dataclass(frozen=True, slots=True)
class ChunkingConfig:
    parent_tokens: int = 1000
    child_tokens: int = 300
    child_overlap_tokens: int = 40
    table_rows_per_child: int = 1

    def __post_init__(self) -> None:
        if not 800 <= self.parent_tokens <= 1200:
            raise ValueError("parent_tokens must be between 800 and 1200")
        if not 250 <= self.child_tokens <= 350:
            raise ValueError("child_tokens must be between 250 and 350")
        if not 30 <= self.child_overlap_tokens <= 50:
            raise ValueError("child_overlap_tokens must be between 30 and 50")
        if self.child_overlap_tokens >= self.child_tokens:
            raise ValueError("child overlap must be smaller than child size")
        if self.table_rows_per_child < 1:
            raise ValueError("table_rows_per_child must be positive")


def stable_chunk_id(prefix: str, *parts: object) -> str:
    payload = "\x1f".join(str(part) for part in parts).encode("utf-8")
    return f"{prefix}-{sha256(payload).hexdigest()[:24]}"
