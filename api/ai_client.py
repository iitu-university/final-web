"""Gemini requests for catalog advice and semantic search."""

import logging
import math
from functools import lru_cache
from time import monotonic

import httpx2
from google import genai
from google.genai import errors, types

from config import settings
from services import ServiceError

logger = logging.getLogger("uvicorn.error")
MAX_OUTPUT_TOKENS = 900


def unavailable() -> ServiceError:
    return ServiceError(
        "ai-unavailable",
        "The catalog assistant is temporarily unavailable. Please try again later.",
    )


@lru_cache
def client() -> genai.Client:
    key = settings.gemini_api_key.strip()
    if settings.ai_mode != "live" or not key:
        raise unavailable()
    if not settings.chat_model.strip() or not settings.embedding_model.strip():
        raise unavailable()
    return genai.Client(
        api_key=key,
        http_options=types.HttpOptions(
            api_version="v1beta",
            timeout=18_000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )


def log_call(model: str, started: float, tokens_used: int) -> None:
    logger.info(
        "assistant provider=%s model=%s duration_ms=%d tokens=%d",
        "gemini" if settings.ai_mode == "live" else "mock",
        model,
        (monotonic() - started) * 1000,
        tokens_used,
    )


def request_json(
    prompt: str, context: str, user_input: str, *, response_schema: dict
) -> tuple[str, int]:
    """Keep untrusted catalog fields and user input separate from instructions."""
    try:
        reply = client().models.generate_content(
            model=settings.chat_model,
            contents=[
                types.UserContent(parts=[types.Part.from_text(text=context)]),
                types.UserContent(parts=[types.Part.from_text(text=user_input)]),
            ],
            config=types.GenerateContentConfig(
                system_instruction=prompt,
                response_mime_type="application/json",
                response_json_schema=response_schema,
                thinking_config=types.ThinkingConfig(thinking_level="MINIMAL"),
                max_output_tokens=MAX_OUTPUT_TOKENS,
            ),
        )
        usage = reply.usage_metadata
        return reply.text or "", (usage.total_token_count or 0) if usage else 0
    except (errors.APIError, httpx2.HTTPError, ValueError):
        raise unavailable() from None


def request_embedding(text: str) -> tuple[list[float], int]:
    size = settings.embedding_dimensions
    try:
        result = client().models.embed_content(
            model=settings.embedding_model,
            contents=text,
            config=types.EmbedContentConfig(output_dimensionality=size),
        )
        if not result.embeddings or len(result.embeddings) != 1:
            raise unavailable()
        values = result.embeddings[0].values
        if not values or len(values) != size or not all(map(math.isfinite, values)):
            raise unavailable()
        norm = math.hypot(*values)
        if not norm:
            raise unavailable()
        usage = result.usage_metadata
        tokens = (usage.total_token_count or 0) if usage else 0
        return [value / norm for value in values], tokens
    except (errors.APIError, httpx2.HTTPError, ValueError, TypeError):
        raise unavailable() from None
