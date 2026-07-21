"""Repository nap category rules cho Expense Text Parser.

Doc lap voi `category_rule_repository.py` cua module hoa don (schema JSON
khac nhau: phrases/strong_keywords/medium_keywords/negative_phrases/aliases
thay vi high_weight/medium_weight).

`category_rules.json` va `text_aliases.json` chi duoc doc MOT LAN khi
repository duoc khoi tao (luc app startup).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from app.services.expense_text_parser.text_normalizer import build_match_key


@dataclass(frozen=True, slots=True)
class KeyedPhrase:
    """Mot phrase/keyword kem match_key da tinh san (khong tinh lai moi request)."""

    text: str
    match_key: str


@dataclass(frozen=True, slots=True)
class CategoryRule:
    category: str
    phrases: tuple[KeyedPhrase, ...] = field(default_factory=tuple)
    strong_keywords: tuple[KeyedPhrase, ...] = field(default_factory=tuple)
    medium_keywords: tuple[KeyedPhrase, ...] = field(default_factory=tuple)
    negative_phrases: tuple[KeyedPhrase, ...] = field(default_factory=tuple)
    aliases: tuple[KeyedPhrase, ...] = field(default_factory=tuple)


def _to_keyed(values: list[str]) -> tuple[KeyedPhrase, ...]:
    keyed = []
    for value in values:
        match_key = build_match_key(value)
        if match_key:
            keyed.append(KeyedPhrase(text=value, match_key=match_key))
    return tuple(keyed)


class ExpenseCategoryRuleRepository:
    """Nap category_rules.json + text_aliases.json mot lan khi khoi tao."""

    def __init__(self, category_rules_path: Path, text_aliases_path: Path) -> None:
        self._rules: dict[str, CategoryRule] = {}
        self._load(category_rules_path, text_aliases_path)

    def _load(self, category_rules_path: Path, text_aliases_path: Path) -> None:
        with category_rules_path.open("r", encoding="utf-8") as handle:
            raw_rules: dict[str, dict] = json.load(handle)

        raw_aliases: dict[str, list[str]] = {}
        if text_aliases_path.is_file():
            with text_aliases_path.open("r", encoding="utf-8") as handle:
                raw_aliases = json.load(handle)

        for category, payload in raw_rules.items():
            self._rules[category] = CategoryRule(
                category=category,
                phrases=_to_keyed(payload.get("phrases", [])),
                strong_keywords=_to_keyed(payload.get("strong_keywords", [])),
                medium_keywords=_to_keyed(payload.get("medium_keywords", [])),
                negative_phrases=_to_keyed(payload.get("negative_phrases", [])),
                aliases=_to_keyed(raw_aliases.get(category, [])),
            )

    def categories(self) -> list[str]:
        return list(self._rules.keys())

    def all_rules(self) -> list[CategoryRule]:
        return list(self._rules.values())

    def rule_for(self, category: str) -> CategoryRule | None:
        return self._rules.get(category)

    def all_phrases_for_fuzzy(self) -> list[tuple[str, KeyedPhrase]]:
        """Danh sach (category, phrase) dung cho fuzzy matching (gioi han so luong)."""
        result: list[tuple[str, KeyedPhrase]] = []
        for rule in self._rules.values():
            for phrase in rule.phrases:
                result.append((rule.category, phrase))
        return result
