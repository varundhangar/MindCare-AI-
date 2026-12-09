"""
Optional MentalBERT integration for enhanced suicide risk scoring.

MentalBERT is disabled by default.
If unavailable, the application safely returns 0.0 risk boost.
"""

import logging
import os
from importlib import import_module

logger = logging.getLogger(__name__)

USE_MENTALBERT = os.environ.get("USE_MENTALBERT", "false").lower() == "true"

_classifier = None


def _load_classifier():
    """Lazy-load MentalBERT classifier if explicitly enabled."""
    global _classifier

    if _classifier is not None:
        return _classifier

    try:
        pipeline = import_module("transformers").pipeline

        _classifier = pipeline(
            "text-classification",
            model="mental/mental-bert-base-uncased",
            device=-1,
        )

        return _classifier

    except Exception as exc:
        logger.warning("MentalBERT unavailable: %s", exc)
        return None


def mentalbert_risk_boost(text):
    """
    Return an additional risk boost between 0.0 and 0.3.

    MentalBERT is disabled unless USE_MENTALBERT=true.
    If the model is unavailable, return 0.0.
    """

    if not USE_MENTALBERT or not text:
        return 0.0

    classifier = _load_classifier()

    if classifier is None:
        return 0.0

    try:
        result = classifier(text[:512])[0]

        score = float(result.get("score", 0.0))
        label = str(result.get("label", "")).lower()

        if "stress" in label or "negative" in label:
            return min(0.3, score * 0.3)

    except Exception as exc:
        logger.debug("MentalBERT inference skipped: %s", exc)

    return 0.0