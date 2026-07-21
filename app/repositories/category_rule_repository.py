"""Repository nap category keyword rules (seed data, de mo rong)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True, slots=True)
class CategoryRule:
    category: str
    high_weight_keywords: tuple[str, ...] = field(default_factory=tuple)
    medium_weight_keywords: tuple[str, ...] = field(default_factory=tuple)
    negative_keywords: tuple[str, ...] = field(default_factory=tuple)


class CategoryRuleRepository:
    """Nap `category_keywords.json` mot lan khi khoi tao."""

    def __init__(self, config_path: Path) -> None:
        self._rules: dict[str, CategoryRule] = {}
        self._load(config_path)

    def _load(self, config_path: Path) -> None:
        with config_path.open("r", encoding="utf-8") as handle:
            raw: dict[str, dict] = json.load(handle)

        for category, payload in raw.items():
            self._rules[category] = CategoryRule(
                category=category,
                high_weight_keywords=tuple(payload.get("high_weight", [])),
                medium_weight_keywords=tuple(payload.get("medium_weight", [])),
                negative_keywords=tuple(payload.get("negative_keywords", [])),
            )

    def categories(self) -> list[str]:
        return list(self._rules.keys())

    def rule_for(self, category: str) -> CategoryRule | None:
        return self._rules.get(category)

    def all_rules(self) -> list[CategoryRule]:
        return list(self._rules.values())
