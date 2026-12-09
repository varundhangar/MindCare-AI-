"""
Emotion detection using Hugging Face with local fallback.
Includes model preloading to reduce first-message delay.
"""

import logging
import time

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
    """Load and initialize emotion model only once."""

    global _pipeline, _load_failed

    if _pipeline is not None:
        return _pipeline

    if _load_failed:
        return None

    try:

        start = time.time()

        logger.info("Loading emotion model: %s", MODEL_NAME)

        pipeline = import_module("transformers").pipeline

        _pipeline = pipeline(
            "text-classification",
            model=MODEL_NAME,
            top_k=None,
            device=-1,
        )

        # Warm-up prediction
        _pipeline("This is a warm-up message.")

        logger.info(
            "Emotion model loaded and warmed up in %.2f seconds",
            time.time() - start
        )

        return _pipeline

    except Exception as exc:

        logger.exception(
            "Could not load HF model: %s",
            exc
        )

        _load_failed = True

        return None


def load_emotion_model():
    """
    Preload emotion model during application startup.

    This prevents the first chatbot message from waiting
    for the Hugging Face model to load.
    """

    logger.info("Preloading emotion detection model...")

    start = time.time()

    pipe = _load_pipeline()

    if pipe is not None:

        logger.info(
            "Emotion model preload completed in %.2f seconds",
            time.time() - start
        )

    else:

        logger.warning(
            "Emotion model unavailable. Using local fallback."
        )

    return pipe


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

            mapped = LABEL_MAP.get(
                raw_label,
                "neutral"
            )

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
            "score": round(
                all_scores[best_emotion],
                3
            ),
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
    """Return emotion prediction with performance logging."""

    start = time.time()

    if not text or not text.strip():

        return {
            "emotion": "neutral",
            "score": 0.5,
            "all_scores": {}
        }

    result = _huggingface_emotion(text)

    elapsed = time.time() - start

    logger.info(
        "Emotion detection time: %.2f seconds",
        elapsed
    )

    return result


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