"""Groq access through its OpenAI-compatible API, shared by the planner and coder."""
from config import settings

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
# The SDK waits for the server's Retry-After on rate limits (429) and overload (5xx) before each retry.
GROQ_MAX_RETRIES = 5
GROQ_MAX_OUTPUT_TOKENS = 3000


async def groq_json(system: str, user: str) -> str:
    """Ask the configured Groq model for a JSON object and return the raw text."""
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=settings.groq_api_key, base_url=GROQ_BASE_URL, max_retries=GROQ_MAX_RETRIES, timeout=120)
    # Low reasoning effort keeps requests inside the free tier's small tokens-per-minute budget.
    extra = {"reasoning_effort": "low"} if "gpt-oss" in settings.groq_model else None
    response = await client.chat.completions.create(
        model=settings.groq_model,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        max_completion_tokens=GROQ_MAX_OUTPUT_TOKENS,
        temperature=0,
        extra_body=extra,
    )
    return response.choices[0].message.content or "{}"
