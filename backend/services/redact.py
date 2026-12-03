"""Remove configured secrets from text before it is logged, stored, or sent to a browser."""
from config import settings


def _secret_values() -> list[str]:
    """Collect every configured secret that must never appear in an error message."""
    candidates = [
        settings.supabase_key,
        settings.jwt_secret_key,
        settings.openai_api_key,
        settings.gemini_api_key,
        settings.groq_api_key,
    ]
    # Very short values would redact ordinary words, so only treat real keys as secrets.
    return [value for value in candidates if value and len(value) >= 8]


def redact(text: str | None, limit: int = 600) -> str:
    """Return `text` with secrets masked and its length capped for safe display."""
    cleaned = text or ""
    for secret in _secret_values():
        cleaned = cleaned.replace(secret, "[redacted]")
    return cleaned[:limit]
