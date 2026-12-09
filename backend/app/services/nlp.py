"""
NLP extraction service — TenderGuard AI (mid-semester prototype).

Given raw tender text this module extracts:
  • vendor_names   — ORG entities (companies, agencies)
  • amounts        — MONEY entities + regex fallback for bare numbers with
                     currency symbols / K/M/B suffixes
  • dates          — DATE entities
  • departments    — GPE/ORG entities whose text matches a known department
                     keyword list, plus a rule-based phrase matcher

The module-level `nlp_service` singleton lazy-loads the spaCy model on first
use so the import cost is paid once per worker process, not per request.

All public surface:
    nlp_service.extract(text: str) -> NLPExtractionResult
    nlp_service.extract_and_serialize(text: str) -> str   # JSON string
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field, asdict
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Result dataclass — plain Python, no ORM/Pydantic dependency here
# ---------------------------------------------------------------------------

@dataclass
class NLPExtractionResult:
    vendor_names: list[str] = field(default_factory=list)
    amounts:      list[str] = field(default_factory=list)
    dates:        list[str] = field(default_factory=list)
    departments:  list[str] = field(default_factory=list)
    # Human-readable one-liner generated from the above
    summary:      str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)


# ---------------------------------------------------------------------------
# Regex helpers (used when spaCy NER misses bare monetary expressions)
# ---------------------------------------------------------------------------

# Matches:  $1,234,567  |  USD 500,000  |  1.5M  |  $2.3 billion  etc.
_MONEY_RE = re.compile(
    r"""
    (?:
        (?:USD|KES|ZAR|GBP|EUR|NGN|GHS|UGX|TZS|ZMW)\s*   # ISO prefix
        [\d,]+(?:\.\d+)?                                   # digits
        (?:\s*(?:million|billion|thousand|[KMBkmb]))?      # optional suffix
    |
        [\$£€₦]\s*[\d,]+(?:\.\d+)?                        # symbol + digits
        (?:\s*(?:million|billion|thousand|[KMBkmb]))?
    |
        [\d,]+(?:\.\d+)?\s*(?:million|billion|thousand)   # bare + suffix
    )
    """,
    re.VERBOSE | re.IGNORECASE,
)

# Department / ministry keyword fragments
_DEPT_KEYWORDS = [
    "ministry", "department", "office", "authority", "agency",
    "commission", "board", "bureau", "secretariat", "directorate",
    "municipality", "council", "prefecture", "division",
]


def _is_department_like(text: str) -> bool:
    """Return True if the phrase looks like a government department."""
    lower = text.lower()
    return any(kw in lower for kw in _DEPT_KEYWORDS)


def _dedupe(items: list[str]) -> list[str]:
    """Remove duplicates while preserving order."""
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        clean = item.strip()
        if clean and clean.lower() not in seen:
            seen.add(clean.lower())
            out.append(clean)
    return out


# ---------------------------------------------------------------------------
# Service class
# ---------------------------------------------------------------------------

class NLPService:
    """
    Wraps spaCy extraction.  The model is loaded lazily on first call so
    container startup stays fast even when the model is large.
    """

    _MODEL_NAME = "en_core_web_sm"

    def __init__(self) -> None:
        self._nlp = None   # loaded on first use

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _load(self):
        """Load the spaCy model once per process."""
        if self._nlp is not None:
            return
        import spacy  # type: ignore
        try:
            self._nlp = spacy.load(self._MODEL_NAME)
            logger.info("spaCy model %r loaded.", self._MODEL_NAME)
        except OSError:
            logger.warning(
                "spaCy model %r not found — running in stub mode. "
                "Run: python -m spacy download %s",
                self._MODEL_NAME, self._MODEL_NAME,
            )
            self._nlp = None

    def _regex_amounts(self, text: str) -> list[str]:
        return [m.group().strip() for m in _MONEY_RE.finditer(text)]

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def extract(self, text: str) -> NLPExtractionResult:
        """
        Run NER + rule-based extraction on *text*.

        Returns an NLPExtractionResult even if spaCy is unavailable
        (falls back to regex-only).
        """
        if not text or not text.strip():
            return NLPExtractionResult(summary="No text provided.")

        self._load()

        vendor_names: list[str] = []
        amounts:      list[str] = []
        dates:        list[str] = []
        departments:  list[str] = []

        # ── spaCy NER ────────────────────────────────────────────────────
        if self._nlp is not None:
            # Truncate to 100 000 chars to avoid memory issues on huge PDFs
            doc = self._nlp(text[:100_000])

            for ent in doc.ents:
                label = ent.label_
                span  = ent.text.strip()

                if label == "MONEY":
                    amounts.append(span)

                elif label == "DATE":
                    dates.append(span)

                elif label in ("ORG", "GPE", "FAC"):
                    # Split: ORG/GPE that look like departments go to departments,
                    # others go to vendor_names.
                    if _is_department_like(span):
                        departments.append(span)
                    else:
                        vendor_names.append(span)

        # ── Regex amount fallback (catches what NER misses) ──────────────
        regex_amounts = self._regex_amounts(text)
        amounts.extend(regex_amounts)

        # ── De-duplicate all lists ────────────────────────────────────────
        vendor_names = _dedupe(vendor_names)
        amounts      = _dedupe(amounts)
        dates        = _dedupe(dates)
        departments  = _dedupe(departments)

        # ── Build a brief human summary ───────────────────────────────────
        parts: list[str] = []
        if departments:
            parts.append(f"Department: {departments[0]}")
        if vendor_names:
            sample = vendor_names[:3]
            parts.append("Vendors: " + ", ".join(sample)
                         + (" …" if len(vendor_names) > 3 else ""))
        if amounts:
            parts.append("Amounts: " + ", ".join(amounts[:3])
                         + (" …" if len(amounts) > 3 else ""))
        if dates:
            parts.append("Dates: " + ", ".join(dates[:3])
                         + (" …" if len(dates) > 3 else ""))
        summary = " | ".join(parts) if parts else "No entities extracted."

        return NLPExtractionResult(
            vendor_names = vendor_names,
            amounts      = amounts,
            dates        = dates,
            departments  = departments,
            summary      = summary,
        )

    def extract_and_serialize(self, text: str) -> str:
        """Convenience wrapper — returns a JSON string ready to store in the DB."""
        return self.extract(text).to_json()

    def compute_document_similarity(
        self,
        target_id: int,
        documents: list[dict[str, Any]],
        limit: int = 5,
        min_similarity: float = 0.10,
        near_duplicate_threshold: float = 0.85,
    ) -> dict[str, Any]:
        """
        Reusable TF-IDF + cosine similarity engine for tender documents and
        near-duplicate specification detection.
        """
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        def _doc_text(doc: dict[str, Any]) -> str:
            return " ".join(
                str(p) for p in (doc.get("title"), doc.get("description"), doc.get("extracted_text")) if p
            ).strip()

        docs = [_doc_text(d) for d in documents]
        target_idx = next((i for i, d in enumerate(documents) if d.get("id") == target_id), None)
        if target_idx is None or not docs[target_idx] or len(documents) < 2:
            return {"tender_id": target_id, "matches": [], "near_duplicates_count": 0}

        vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=5000)
        tfidf = vec.fit_transform(docs)
        sims = cosine_similarity(tfidf[target_idx:target_idx + 1], tfidf).ravel()

        matches = []
        for idx, sim in enumerate(sims):
            row = documents[idx]
            if row.get("id") == target_id or sim < min_similarity:
                continue
            rs = row.get("risk_score")
            matches.append({
                "tender_id": row.get("id"),
                "title": row.get("title"),
                "department": row.get("department"),
                "category": row.get("category") or "other",
                "cosine_similarity": round(float(sim), 4),
                "is_near_duplicate": bool(sim >= near_duplicate_threshold),
                "risk_score": round(float(rs * 100.0 if rs <= 1.0 else rs), 1) if rs is not None else None,
            })

        matches.sort(key=lambda m: -m["cosine_similarity"])
        return {
            "tender_id": target_id,
            "matches": matches[:limit],
            "near_duplicates_count": sum(1 for m in matches if m["is_near_duplicate"]),
        }


# ---------------------------------------------------------------------------
# Module-level singleton — import this everywhere
# ---------------------------------------------------------------------------

nlp_service = NLPService()
