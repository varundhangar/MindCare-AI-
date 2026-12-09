"""Emotion detection using Hugging Face with local fallback."""

import logging
from importlib import import_module

logger = logging.getLogger(__name__)

MODEL_NAME = "j-hartmann/emotion-english-distilroberta-base"

_pipeline = None
_load_failed = False

LABEL_MAP = {
    "anger": "anger",
    "disgust": "anger",
    "fear": "fear",
    "joy": "joy",
    "neutral": "neutral",
    "sadness": "sadness",
    "surprise": "neutral",
}


def _load_pipeline():
    """Lazy-load Hugging Face emotion model."""

    global _pipeline, _load_failed

    if _pipeline is not None:
        return _pipeline

    if _load_failed:
        return None

    try:
        pipeline = import_module("transformers").pipeline

        logger.info("Loading emotion model: %s", MODEL_NAME)

        _pipeline = pipeline(
            "text-classification",
            model=MODEL_NAME,
            top_k=None,
            device=-1,
        )

        logger.info("Emotion model loaded successfully.")

        return _pipeline

    except Exception as exc:
        logger.warning("Could not load HF model: %s", exc)

        _load_failed = True

        return None


def _huggingface_emotion(text):
    """Predict emotion using Hugging Face."""

    pipe = _load_pipeline()

    if pipe is None:
        return _fallback_emotion(text)

    try:
        results = pipe(text[:512])[0]

        if not results:
            return _fallback_emotion(text)

        all_scores = {}

        for item in results:

            raw_label = item["label"].lower()

            mapped = LABEL_MAP.get(raw_label, "neutral")

            all_scores[mapped] = max(
                all_scores.get(mapped, 0),
                float(item["score"])
            )

        best_emotion = max(
            all_scores,
            key=all_scores.get
        )

        return {
            "emotion": best_emotion,
            "score": round(all_scores[best_emotion], 3),
            "all_scores": {
                key: round(value, 3)
                for key, value in all_scores.items()
            },
        }

    except Exception as exc:

        logger.warning(
            "HF emotion prediction failed: %s",
            exc
        )

        return _fallback_emotion(text)


def predict_emotion(text):
    """
    Predict emotion using Hugging Face.

    Gemini is intentionally not called here.
    """

    if not text or not text.strip():

        return {
            "emotion": "neutral",
            "score": 0.5,
            "all_scores": {},
        }

    return _huggingface_emotion(text)


def _fallback_emotion(text):
    """Local keyword-based emotion detection."""

    text_lower = text.lower()

    keywords = {

        "sadness": [
            "sad",
            "depressed",
            "lonely",
            "cry",
            "hopeless",
            "down",
            "empty",
            "worthless",
            "broken",
        ],

        "anger": [
            "angry",
            "mad",
            "furious",
            "hate",
            "annoyed",
            "irritated",
        ],

        "fear": [
            "scared",
            "anxious",
            "worried",
            "panic",
            "nervous",
            "afraid",
            "terrified",
        ],

        "joy": [
            "happy",
            "great",
            "excited",
            "wonderful",
            "good",
            "grateful",
            "amazing",
        ],
    }

    scores = {
        "sadness": 0.0,
        "anger": 0.0,
        "fear": 0.0,
        "joy": 0.0,
        "neutral": 0.0,
    }

    for emotion, words in keywords.items():

        for word in words:

            if word in text_lower:
                scores[emotion] += 0.25

    best_emotion = max(
        scores,
        key=scores.get
    )

    if scores[best_emotion] == 0:

        best_emotion = "neutral"
        best_score = 0.5

    else:

        best_score = min(
            0.85,
            scores[best_emotion]
        )

    return {
        "emotion": best_emotion,
        "score": round(best_score, 3),
        "all_scores": scores,
    }