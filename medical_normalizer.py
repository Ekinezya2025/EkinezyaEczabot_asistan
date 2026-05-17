"""Transcript cleaning and lightweight medical normalization."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List


@dataclass
class NormalizationResult:
    original_text: str
    normalized_text: str
    applied_rules: List[str]


class MedicalTranscriptNormalizer:
    """Applies conservative transcript cleanup for medical Q&A."""

    def __init__(self) -> None:
        self._filler_pattern = re.compile(
            r"\b(hm+|umm+|eee+|aaa+|yani|seey|sey|simdi|hadi)\b",
            flags=re.IGNORECASE,
        )

        self._medical_map: Dict[str, str] = {
            "ibupurofen": "ibuprofen",
            "parasetamol": "paracetamol",
            "asetaminofen": "parasetamol",
            "propektus": "prospektus",
            "yan etki ler": "yan etkiler",
        }

        self._unit_map: Dict[str, str] = {
            " mg": " miligram",
            " ml": " mililitre",
            " mcg": " mikrogram",
        }

    def normalize(self, transcript_text: str) -> NormalizationResult:
        """Normalize transcript text before sending it to RAG."""
        original = transcript_text or ""
        text = original.strip()
        applied_rules: List[str] = []

        if not text:
            return NormalizationResult(original, "", applied_rules)

        # Remove common filler words that hurt retrieval quality.
        new_text = self._filler_pattern.sub(" ", text)
        if new_text != text:
            applied_rules.append("remove_fillers")
            text = new_text

        # Normalize spacing/punctuation.
        new_text = re.sub(r"\s+", " ", text)
        new_text = re.sub(r"\s+([,.;!?])", r"\1", new_text)
        if new_text != text:
            applied_rules.append("normalize_whitespace")
            text = new_text

        lower_text = text.lower()

        # Conservative dictionary-based medical typo fixes.
        for src, dst in self._medical_map.items():
            if src in lower_text:
                lower_text = lower_text.replace(src, dst)
                applied_rules.append(f"medical_map:{src}->{dst}")

        # Expand short dosage units for clearer retrieval matches.
        for src, dst in self._unit_map.items():
            if src in lower_text:
                lower_text = lower_text.replace(src, dst)
                applied_rules.append(f"unit_map:{src.strip()}->{dst.strip()}")

        final_text = lower_text.strip()
        return NormalizationResult(original, final_text, applied_rules)
