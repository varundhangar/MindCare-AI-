import logging
import os

from google import genai

logger = logging.getLogger(__name__)

_client = None


def get_client():
    global _client

    if _client is not None:
        return _client

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        logger.error("GEMINI_API_KEY is not configured.")
        return None

    try:
        _client = genai.Client(api_key=api_key)
        return _client
    except Exception:
        logger.exception("Failed to initialize Gemini client.")
        return None


def ask_gemini(prompt):
    client = get_client()

    if client is None:
        return None

    try:
        interaction = client.interactions.create(
            model="gemini-3.8-flash",
            input=prompt,
        )

        if interaction and interaction.output_text:
            return interaction.output_text.strip()

        return None

    except Exception:
        logger.exception("Gemini request failed.")
        return None