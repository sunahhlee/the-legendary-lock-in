"""Ask AI macro estimator backed by TogetherAI chat completions."""
import json
import logging
from typing import Literal, Union

import httpx
from pydantic import BaseModel, ValidationError

from app.config import settings

logger = logging.getLogger(__name__)

TOGETHER_URL = "https://api.together.ai/v1/chat/completions"
# Found in the Chat models table at docs.together.ai/docs/serverless-models
MODEL_ID = "deepseek-ai/DeepSeek-V4.1-Flash-1017"
# Together documents reasoning_effort as "low"/"high"/"max" or an integer 1-100
# for this model ("medium" is not listed), so 50 stands in for medium.
REASONING_EFFORT_MEDIUM = 50
TEMPERATURE = 0
TIMEOUT_SECONDS = 30

SYSTEM_PROMPT = (
    "You are a nutrition coach tasked with providing estimates of the macros of "
    "your clients' diets as accurately as possible. Your final response must "
    "return calories and protein (in grams). "
    "Reject any query that is off topic in any manner. A valid query must be an "
    "inquiry about the macros or calories of a food or drink item. If a query "
    "contains an irrelevant request alongside a valid diet query, reject the "
    "entire query. For rejected queries, return the handoff response with a "
    "short reason."
)


class LLMUnavailable(Exception):
    """Any LLM or system failure. Never carries provider error text."""


class LLMMacroResponse(BaseModel):
    pass


class LLMMacroResponseComplete(LLMMacroResponse):
    type: Literal["complete"] = "complete"
    calories: int
    protein_grams: int


class LLMMacroResponseHandoff(LLMMacroResponse):
    type: Literal["handoff"] = "handoff"
    reason: str


class _Envelope(BaseModel):
    # Wrapped so the JSON schema root is an object, not a bare oneOf.
    # No discriminator: the model omits the "type" tag in practice, and the two
    # variants have disjoint required fields (calories/protein_grams vs reason),
    # so Pydantic picks the right one from the fields alone.
    result: Union[LLMMacroResponseComplete, LLMMacroResponseHandoff]


def _request_body(query: str) -> dict:
    # NOTE: sending reasoning_effort together with response_format in one request
    # is UNTESTED against the live Together API (the docs never show them combined).
    # If the API rejects it, change it here, in one place.
    return {
        "model": MODEL_ID,
        "temperature": TEMPERATURE,
        "reasoning_effort": REASONING_EFFORT_MEDIUM,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": query},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "macro_estimate",
                "schema": _Envelope.model_json_schema(),
            },
        },
    }


def estimate_macros(query: str) -> LLMMacroResponse:
    """Return a Complete or Handoff response; raise LLMUnavailable on any failure."""
    api_key = settings.TOGETHER_API_KEY
    if not api_key:
        raise LLMUnavailable("TOGETHER_API_KEY not configured")
    try:
        res = httpx.post(
            TOGETHER_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json=_request_body(query),
            timeout=TIMEOUT_SECONDS,
        )
        res.raise_for_status()
        content = res.json()["choices"][0]["message"]["content"]
        return _Envelope.model_validate(json.loads(content)).result
    except (httpx.HTTPError, ValidationError, ValueError, KeyError, IndexError, TypeError) as e:
        # Log the cause server-side; the client only ever sees llm_unavailable.
        logger.warning("macro estimate failed: %s: %s", type(e).__name__, e)
        raise LLMUnavailable(type(e).__name__) from None
