"""Keep tests independent of whatever keys are in the developer's local .env."""
import pytest
from config import settings


@pytest.fixture(autouse=True)
def _no_groq_key(monkeypatch):
    monkeypatch.setattr(settings, "groq_api_key", "")
