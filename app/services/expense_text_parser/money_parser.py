"""Hieu cach nguoi Viet ghi nhanh so tien trong text tu do.

Khong OCR nen khong can sua loi ky tu O/I/B/S nhu module hoa don. Muc tieu
la hieu dung cac dang viet tat: "100k", "1tr2", "1 trieu 250", "1.5tr",
"450.000", "100000d"...

Uu tien (tu cao xuong thap), giong section 10.2 trong tai lieu thiet ke:
    0. So thap phan truoc don vi tr/trieu (Tier M) hoac k/nghin (Tier K)
       - vd "1.5tr", "2,5tr" - PHAI thu truoc Tier A/B, neu khong regex se
       khop nham phan le "5tr" cua "1.5tr" thanh 5.000.000 thay vi
       1.500.000 (bug da phat hien khi test thuc te).
    1. So co hau to tr/trieu/cu, khong thap phan (Tier A)
    2. So co hau to k/nghin/ngan, khong thap phan (Tier B)
    3. So co ky hieu d/dong/vnd (Tier C)
    4. So co dau phan cach hang nghin, khong don vi (Tier D)
    5. So nguyen khong co don vi - fallback (Tier E)
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.core.config import Settings
from app.domain.entities import ExpenseMoneyCandidate

_VN_LETTERS = (
    "a-zàáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ"
)
_NOT_FOLLOWED_BY_LETTER = rf"(?![{_VN_LETTERS}])"
_NOT_PRECEDED_BY_DIGIT = r"(?<!\d)"
_NOT_FOLLOWED_BY_DIGIT = r"(?!\d)"


def _load_money_patterns(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _build_master_pattern(config: dict) -> re.Pattern[str]:
    million_units = list(config["million_units"])
    if config.get("million_alias_enabled", True):
        million_units += list(config.get("million_alias_units", []))
    # Sap xep dai truoc de tranh alternation khop nham phan tien to ngan hon
    # (vd "triệu" phai duoc thu truoc "tr").
    million_units.sort(key=len, reverse=True)
    thousand_units = sorted(config["thousand_units"], key=len, reverse=True)
    currency_suffixes = sorted(config["currency_suffixes"], key=len, reverse=True)

    million_alt = "|".join(re.escape(unit) for unit in million_units)
    thousand_alt = "|".join(re.escape(unit) for unit in thousand_units)
    currency_alt = "|".join(re.escape(unit) for unit in currency_suffixes)

    grouped_num = r"\d{1,3}(?:[.,]\d{3}){1,3}|\d{1,3}(?:\s\d{3}){1,3}"
    plain_or_grouped_num = rf"{grouped_num}|\d+"

    pattern = (
        # Tier M/K (so thap phan truoc don vi) PHAI dat truoc Tier A/B:
        # neu khong, "1.5tr" se bi Tier A khop nham phan "5tr" rieng le.
        rf"{_NOT_PRECEDED_BY_DIGIT}(?P<m_int>\d+)[.,](?P<m_frac>\d{{1,2}})\s*"
        rf"(?:{million_alt}){_NOT_FOLLOWED_BY_LETTER}{_NOT_FOLLOWED_BY_DIGIT}"
        r"|"
        rf"{_NOT_PRECEDED_BY_DIGIT}(?P<k_int>\d+)[.,](?P<k_frac>\d{{1,2}})\s*"
        rf"(?:{thousand_alt}){_NOT_FOLLOWED_BY_LETTER}{_NOT_FOLLOWED_BY_DIGIT}"
        r"|"
        rf"{_NOT_PRECEDED_BY_DIGIT}(?P<a_int>\d+)\s*(?:{million_alt})"
        rf"{_NOT_FOLLOWED_BY_LETTER}\s*(?P<a_sub>\d{{1,3}})?{_NOT_FOLLOWED_BY_DIGIT}"
        r"|"
        rf"{_NOT_PRECEDED_BY_DIGIT}(?P<b_int>\d+)\s*(?:{thousand_alt})"
        rf"{_NOT_FOLLOWED_BY_LETTER}\s*(?P<b_sub>\d{{1}})?{_NOT_FOLLOWED_BY_DIGIT}"
        r"|"
        rf"{_NOT_PRECEDED_BY_DIGIT}(?P<c_num>{plain_or_grouped_num})\s*(?:{currency_alt})"
        rf"{_NOT_FOLLOWED_BY_LETTER}"
        r"|"
        rf"{_NOT_PRECEDED_BY_DIGIT}(?P<d_num>{grouped_num}){_NOT_FOLLOWED_BY_DIGIT}"
        r"|"
        rf"{_NOT_PRECEDED_BY_DIGIT}(?P<e_num>\d{{4,9}}){_NOT_FOLLOWED_BY_DIGIT}"
    )
    return re.compile(pattern, flags=re.IGNORECASE)


@dataclass(slots=True)
class MultiAmountResolution:
    candidates: list[ExpenseMoneyCandidate]
    selected: ExpenseMoneyCandidate | None
    summed: bool
    status: str  # "single" | "summed" | "picked_best_of_multiple" | "not_found"


class ExpenseMoneyParser:
    """Trich xuat so tien tu chuoi text tu do (khong OCR)."""

    def __init__(self, settings: Settings, config_path: Path) -> None:
        self._settings = settings
        config = _load_money_patterns(config_path)
        self._pattern = _build_master_pattern(config)
        self._connector_words = [word.lower() for word in config["connector_words"]]

    def find_candidates(self, display_text: str) -> list[ExpenseMoneyCandidate]:
        candidates: list[ExpenseMoneyCandidate] = []
        for match in self._pattern.finditer(display_text):
            candidate = self._build_candidate(match)
            if candidate is not None:
                candidates.append(candidate)
        return candidates

    def resolve(self, display_text: str) -> MultiAmountResolution:
        """Chon amount cuoi cung tu tat ca candidate tim duoc.

        Neu co nhieu candidate va co tu noi ("va", "voi", "+") -> tinh tong.
        Neu co nhieu candidate nhung khong co tu noi -> chon candidate
        confidence cao nhat, van danh dau can review.
        """
        candidates = self.find_candidates(display_text)
        if not candidates:
            return MultiAmountResolution(
                candidates=[], selected=None, summed=False, status="not_found"
            )

        if len(candidates) == 1:
            return MultiAmountResolution(
                candidates=candidates,
                selected=candidates[0],
                summed=False,
                status="single",
            )

        has_connector = self._has_connector(display_text)
        if has_connector:
            total_value = sum(candidate.value for candidate in candidates)
            min_confidence = min(candidate.confidence for candidate in candidates)
            summed_candidate = ExpenseMoneyCandidate(
                raw_text=" + ".join(candidate.raw_text for candidate in candidates),
                value=total_value,
                start=candidates[0].start,
                end=candidates[-1].end,
                tier="summed",
                confidence=round(min_confidence * 0.9, 4),
            )
            return MultiAmountResolution(
                candidates=candidates,
                selected=summed_candidate,
                summed=True,
                status="summed",
            )

        best = max(candidates, key=lambda candidate: candidate.confidence)
        return MultiAmountResolution(
            candidates=candidates,
            selected=best,
            summed=False,
            status="picked_best_of_multiple",
        )

    def _has_connector(self, display_text: str) -> bool:
        lowered = display_text.lower()
        return any(connector in lowered for connector in self._connector_words)

    def _build_candidate(self, match: re.Match[str]) -> ExpenseMoneyCandidate | None:
        settings = self._settings
        groups = match.groupdict()

        if groups.get("m_int") is not None:
            value = self._decimal_unit_value(
                groups["m_int"], groups["m_frac"], scale=1_000_000
            )
            confidence = settings.text_money_confidence_million

        elif groups.get("k_int") is not None:
            value = self._decimal_unit_value(
                groups["k_int"], groups["k_frac"], scale=1000
            )
            confidence = settings.text_money_confidence_thousand

        elif groups.get("a_int") is not None:
            base = int(groups["a_int"])
            sub = groups.get("a_sub")
            if sub is None:
                value = base * 1_000_000
            elif len(sub) == 1:
                value = base * 1_000_000 + int(sub) * 100_000
            else:
                value = base * 1_000_000 + int(sub) * 1000
            confidence = settings.text_money_confidence_million

        elif groups.get("b_int") is not None:
            base = int(groups["b_int"])
            sub = groups.get("b_sub")
            value = base * 1000 + (int(sub) * 100 if sub else 0)
            confidence = settings.text_money_confidence_thousand

        elif groups.get("c_num") is not None:
            value = self._parse_grouped_int(groups["c_num"])
            confidence = settings.text_money_confidence_currency_suffix

        elif groups.get("d_num") is not None:
            value = self._parse_grouped_int(groups["d_num"])
            confidence = settings.text_money_confidence_grouped

        elif groups.get("e_num") is not None:
            value = int(groups["e_num"])
            confidence = settings.text_money_confidence_bare_fallback

        else:
            return None

        if value <= 0:
            return None
        if (
            value < settings.text_money_min_reasonable_amount
            or value > settings.text_money_max_reasonable_amount
        ):
            confidence = min(confidence, 0.5)

        tier = next(name for name, val in groups.items() if val is not None).split("_")[0]
        return ExpenseMoneyCandidate(
            raw_text=match.group(0).strip(),
            value=value,
            start=match.start(),
            end=match.end(),
            tier=tier,
            confidence=round(confidence, 4),
        )

    @staticmethod
    def _parse_grouped_int(token: str) -> int:
        digits = re.sub(r"[.,\s]", "", token)
        return int(digits) if digits.isdigit() else 0

    @staticmethod
    def _decimal_unit_value(int_part: str, frac_part: str, scale: int) -> int:
        """Tinh gia tri cho so thap phan truoc don vi, vd '1.5tr' -> 1_500_000.

        frac_part co 1-2 chu so, dai dien cho phan thap phan cua `scale`
        (vd voi scale=1_000_000: '5' nghia la 0.5 * 1_000_000 = 500_000;
        '25' nghia la 0.25 * 1_000_000 = 250_000).
        """
        base = int(int_part) * scale
        fraction = round(int(frac_part) * scale / (10 ** len(frac_part)))
        return base + fraction
