"""Gom cac OCR block thanh dong (line) dua tren bounding box.

Hai block duoc coi la cung dong neu:
    abs(center_y_a - center_y_b) <= line_y_tolerance

Neu client khong gui blocks (chi gui raw_text), fallback sang gom dong
theo ky tu xuong dong cua normalized_text, voi vi tri duoc uoc luong theo
thu tu dong.
"""

from __future__ import annotations

from app.domain.entities import OCRLine
from app.models.receipt_request import OCRBlock
from app.services.receipt_parser.text_normalizer import ReceiptTextNormalizer


class OCRBlockLineGrouper:
    """Gom OCR block thanh cac OCRLine theo bounding box."""

    def __init__(self, text_normalizer: ReceiptTextNormalizer) -> None:
        self._normalizer = text_normalizer

    def group_blocks(
        self, blocks: list[OCRBlock], line_y_tolerance: float
    ) -> list[OCRLine]:
        if not blocks:
            return []

        indexed = list(enumerate(blocks))
        indexed.sort(
            key=lambda item: (
                item[1].bounding_box.y + item[1].bounding_box.height / 2,
                item[1].bounding_box.x,
            )
        )

        raw_lines: list[list[tuple[int, OCRBlock]]] = []
        reference_y: list[float] = []
        for block_index, block in indexed:
            center_y = block.bounding_box.y + block.bounding_box.height / 2
            if raw_lines and abs(center_y - reference_y[-1]) <= line_y_tolerance:
                raw_lines[-1].append((block_index, block))
            else:
                raw_lines.append([(block_index, block)])
                reference_y.append(center_y)

        lines: list[OCRLine] = []
        for line_index, entries in enumerate(raw_lines):
            entries_sorted = sorted(entries, key=lambda item: item[1].bounding_box.x)
            block_indices = [index for index, _ in entries_sorted]
            raw_text = " ".join(block.text for _, block in entries_sorted).strip()
            normalized_text = self._normalizer.normalize_text(raw_text)
            match_key = self._normalizer.build_match_key(normalized_text)

            confidences = [block.confidence for _, block in entries_sorted]
            x_min = min(block.bounding_box.x for _, block in entries_sorted)
            x_max = max(
                block.bounding_box.x + block.bounding_box.width
                for _, block in entries_sorted
            )
            y_min = min(block.bounding_box.y for _, block in entries_sorted)
            y_max = max(
                block.bounding_box.y + block.bounding_box.height
                for _, block in entries_sorted
            )

            lines.append(
                OCRLine(
                    line_index=line_index,
                    text=raw_text,
                    normalized_text=normalized_text,
                    match_key=match_key,
                    block_indices=block_indices,
                    avg_confidence=sum(confidences) / len(confidences),
                    min_confidence=min(confidences),
                    x_min=x_min,
                    x_max=x_max,
                    y_min=y_min,
                    y_max=y_max,
                    y_center=(y_min + y_max) / 2,
                )
            )
        return lines

    def group_plain_text(self, normalized_text: str) -> list[OCRLine]:
        """Fallback khi client khong gui blocks: gom dong tu normalized_text."""
        raw_lines = [line for line in normalized_text.split("\n") if line.strip()]
        total = len(raw_lines) or 1

        lines: list[OCRLine] = []
        for line_index, text in enumerate(raw_lines):
            match_key = self._normalizer.build_match_key(text)
            y_min = line_index / total
            y_max = (line_index + 1) / total
            lines.append(
                OCRLine(
                    line_index=line_index,
                    text=text,
                    normalized_text=text,
                    match_key=match_key,
                    block_indices=[],
                    avg_confidence=1.0,
                    min_confidence=1.0,
                    x_min=0.0,
                    x_max=1.0,
                    y_min=y_min,
                    y_max=y_max,
                    y_center=(y_min + y_max) / 2,
                )
            )
        return lines
