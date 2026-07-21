"""Repository nap va tra cuu merchant alias mapping.

File `merchant_aliases.json` chi duoc doc MOT LAN khi repository duoc khoi
tao (luc app startup), khong doc lai trong tung request.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from app.services.receipt_parser.text_normalizer import ReceiptTextNormalizer


@dataclass(frozen=True, slots=True)
class MerchantMappingEntry:
    canonical_name: str
    default_category: str | None
    matched_alias: str
    match_key: str


class MerchantMappingRepository:
    """Cung cap exact lookup va tap prefilter cho fuzzy matching merchant."""

    def __init__(self, config_path: Path, text_normalizer: ReceiptTextNormalizer) -> None:
        self._text_normalizer = text_normalizer
        self._exact_index: dict[str, MerchantMappingEntry] = {}
        self._all_entries: list[MerchantMappingEntry] = []
        self._load(config_path)

    def _load(self, config_path: Path) -> None:
        with config_path.open("r", encoding="utf-8") as handle:
            raw_groups: list[dict] = json.load(handle)

        for group in raw_groups:
            canonical_name = str(group["canonical_name"])
            default_category = group.get("default_category")
            for alias in group.get("aliases", []):
                match_key = self._text_normalizer.build_match_key(str(alias))
                if not match_key:
                    continue
                entry = MerchantMappingEntry(
                    canonical_name=canonical_name,
                    default_category=default_category,
                    matched_alias=str(alias),
                    match_key=match_key,
                )
                self._exact_index[match_key] = entry
                self._all_entries.append(entry)

    def find_exact(self, match_key: str) -> MerchantMappingEntry | None:
        return self._exact_index.get(match_key)

    def prefilter_candidates(self, match_key: str, limit: int) -> list[MerchantMappingEntry]:
        """Loc so bo truoc khi fuzzy match: cung ky tu dau hoac token dau."""
        if not match_key:
            return []

        first_char = match_key[0]
        first_token = match_key.split(" ", 1)[0]
        query_tokens = set(match_key.split(" "))

        scored: list[tuple[int, MerchantMappingEntry]] = []
        for entry in self._all_entries:
            candidate_key = entry.match_key
            if not candidate_key:
                continue

            same_first_char = candidate_key[0] == first_char
            same_first_token = candidate_key.split(" ", 1)[0] == first_token
            shared_tokens = query_tokens.intersection(candidate_key.split(" "))
            length_close = abs(len(candidate_key) - len(match_key)) <= 6

            if not (same_first_char or same_first_token or shared_tokens):
                continue

            priority = (
                (2 if same_first_token else 0)
                + (1 if same_first_char else 0)
                + len(shared_tokens)
                + (1 if length_close else 0)
            )
            scored.append((priority, entry))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [entry for _, entry in scored[:limit]]

    @property
    def entry_count(self) -> int:
        return len(self._all_entries)
