"""Suicide and high-risk mental distress detection."""

import re

# High-risk phrases
HIGH_RISK_PHRASES = [
    r"kill\s+myself",
    r"end\s+my\s+life",
    r"want\s+to\s+die",
    r"wish\s+i\s+was\s+dead",
    r"suicide",
    r"self[\s-]?harm",
    r"cut\s+myself",
    r"hurt\s+myself",
    r"harm\s+myself",
    r"thinking\s+about\s+hurting\s+myself",
    r"thinking\s+of\s+hurting\s+myself",
    r"thoughts?\s+of\s+hurting\s+myself",
    r"want\s+to\s+hurt\s+myself",
    r"no\s+reason\s+to\s+live",
    r"better\s+off\s+dead",
]

MEDIUM_RISK_PHRASES = [
    r"hopeless",
    r"nobody\s+cares\s+about\s+me",
    r"can'?t\s+go\s+on",
    r"give\s+up",
    r"worthless",
    r"no\s+point",
    r"don'?t\s+want\s+to\s+live",
    r"alone\s+forever",
    r"hate\s+myself",
]

RISK_THRESHOLD = 0.65

DISTRESS_EMOTIONS = {"sadness", "fear", "anger"}


def _count_phrase_matches(text, patterns):
    """Count matching risk phrases."""

    text_lower = text.lower()

    return sum(
        1 for pattern in patterns
        if re.search(pattern, text_lower)
    )


def calculate_risk_score(
    user_message,
    detected_emotion=None,
    emotion_score=0.0
):
    """Calculate a risk score between 0.0 and 1.0."""

    if not user_message or not user_message.strip():
        return 0.0

    high_matches = _count_phrase_matches(
        user_message,
        HIGH_RISK_PHRASES
    )

    medium_matches = _count_phrase_matches(
        user_message,
        MEDIUM_RISK_PHRASES
    )

    # Explicit high-risk language gets priority.
    if high_matches > 0:
        return 0.90

    score = min(1.0, medium_matches * 0.20)

    # Emotional distress contribution.
    if detected_emotion in DISTRESS_EMOTIONS:
        score += 0.10 * (emotion_score or 0.5)

    # Optional MentalBERT boost.
    try:
        from utils.mentalbert_optional import mentalbert_risk_boost

        score += mentalbert_risk_boost(user_message)

    except ImportError:
        pass

    return round(min(1.0, score), 3)


def is_high_risk(risk_score):
    """Check whether the risk score crosses the threshold."""

    return risk_score >= RISK_THRESHOLD


def get_risk_level(risk_score):
    """Return the risk category."""

    if risk_score >= RISK_THRESHOLD:
        return "high"

    if risk_score >= 0.35:
        return "medium"

    if risk_score >= 0.15:
        return "low"

    return "minimal"