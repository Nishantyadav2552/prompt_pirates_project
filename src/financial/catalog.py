"""Extensible canonical metric catalog loaded from project configuration."""

import json
from pathlib import Path

from src.schemas import MetricDefinition


class MetricCatalog:
    def __init__(self, definitions: list[MetricDefinition]) -> None:
        ids = [item.metric_id for item in definitions]
        if len(ids) != len(set(ids)):
            raise ValueError("metric definition IDs must be unique")
        self.definitions = tuple(definitions)
        self.by_id = {item.metric_id: item for item in definitions}
        self.aliases: dict[str, str] = {}
        for definition in definitions:
            for label in [definition.canonical_name, *definition.aliases]:
                key = normalize_label(label)
                existing = self.aliases.get(key)
                if existing and existing != definition.metric_id:
                    raise ValueError(f"metric alias is ambiguous: {label}")
                self.aliases[key] = definition.metric_id

    @classmethod
    def from_json(cls, path: str | Path = "config/metric_definitions.json") -> "MetricCatalog":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls([MetricDefinition.model_validate(item) for item in data])

    def exact_match(self, label: str) -> MetricDefinition | None:
        metric_id = self.aliases.get(normalize_label(label))
        return self.by_id.get(metric_id) if metric_id else None


def normalize_label(label: str) -> str:
    return " ".join("".join(character.casefold() if character.isalnum() else " " for character in label).split())
