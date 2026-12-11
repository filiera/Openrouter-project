"""Kontrakty Pydantic dla Etapu 1 (Triage) i Etapu 2 (Ekstrakcja strukturalna)."""

from __future__ import annotations

from enum import Enum


class Intent(str, Enum):
    """Klasy intencji rozpoznawane przez Etap 1 (Triage)."""

    TRADE_OFFER = "TRADE_OFFER"
    PRICE_CHECK_VALUATION = "PRICE_CHECK_VALUATION"
    DECK_ADVICE = "DECK_ADVICE"
    SCAM_OR_FAKE_ALERT = "SCAM_OR_FAKE_ALERT"
    SPAM_OR_OFF_TOPIC = "SPAM_OR_OFF_TOPIC"


class CardCondition(str, Enum):
    """Standardowe stany kolekcjonerskie kart TCG."""

    NM = "NM"
    LP = "LP"
    MP = "MP"
    HP = "HP"
    UNKNOWN = "UNKNOWN"


# TODO(Etap 1): Zdefiniowac TriageResult, ExtractedCardItem, ExtractionResult
