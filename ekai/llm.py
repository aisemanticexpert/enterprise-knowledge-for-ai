"""ekai.llm - the tiny LLM helper used throughout the book.

Every chapter that calls a model does `from ekai.llm import chat, MODEL` (and
friends) so that model names and the API client live in exactly one place.
It is the same helper as in the author's first book, packaged inside `ekai`.

Offline testing: run `python dev/mock_openai_server.py` and set
OPENAI_API_KEY=sk-test and OPENAI_BASE_URL=http://127.0.0.1:8765/v1.
"""
import os
from pathlib import Path

from dotenv import find_dotenv, load_dotenv
from openai import OpenAI

# Load OPENAI_API_KEY (and optional overrides) from a .env file. We look
# upwards from the current working directory first, so a chapter folder works,
# and fall back to the repository root, so imports from anywhere work.
_REPO_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(find_dotenv(usecwd=True) or _REPO_ROOT / ".env")

# One client for the whole program. It already retries transient errors
# (429 rate limits, 5xx, timeouts) twice with exponential backoff.
# OPENAI_BASE_URL, if set, is picked up automatically (e.g. the mock server).
client = OpenAI(max_retries=2, timeout=60)

# Model tiers (September 2026). Override any of them with environment variables.
CHEAP_MODEL = os.getenv("OPENAI_CHEAP_MODEL", "gpt-5.4-nano")  # fast, very cheap
MODEL = os.getenv("OPENAI_MODEL", "gpt-5.4-mini")  # default workhorse
STRONG_MODEL = os.getenv("OPENAI_STRONG_MODEL", "gpt-6-sol")  # hardest tasks
EMBED_MODEL = os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small")  # 1536 dims


def chat(messages, model: str = MODEL, **kwargs) -> str:
    """Send a list of chat messages and return the assistant's text reply.

    GPT-5.x and GPT-6 are reasoning models: do not pass `temperature`.
    """
    if isinstance(messages, str):  # convenience: allow a plain string prompt
        messages = [{"role": "user", "content": messages}]
    response = client.chat.completions.create(
        model=model, messages=messages, **kwargs
    )
    return response.choices[0].message.content or ""


def embed(texts: list[str], model: str = EMBED_MODEL) -> list[list[float]]:
    """Return one embedding vector per input text."""
    response = client.embeddings.create(model=model, input=texts)
    return [item.embedding for item in response.data]
