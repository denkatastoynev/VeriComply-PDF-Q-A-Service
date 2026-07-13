"""LLM interaction via Groq API (llama-3.1-8b-instant).

Falls back to a hardcoded mock answer if GROQ_API_KEY is not set.
"""

import os
from typing import List
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

_GROQ_API_KEY = os.getenv("GROQ_API_KEY")
_MODEL = "llama-3.1-8b-instant"

# Module-level singleton — one HTTP client for the lifetime of the process.
# Creating a new client per request is wasteful; this is the correct pattern.
_client: Groq | None = None


def _get_client() -> Groq:
    global _client
    if _client is None:
        _client = Groq(api_key=_GROQ_API_KEY)
    return _client


_SYSTEM_TEMPLATE = """You are a compliance document assistant.
Answer the user's question using ONLY the context excerpts provided below.
If the context does not contain enough information to answer, say so clearly.

Context:
{context}
"""


def answer_question(question: str, context_chunks: List[str]) -> str:
    """Generate an answer using Groq. Falls back to mock if no API key."""
    context = "\n\n---\n\n".join(context_chunks)

    if not _GROQ_API_KEY:
        return (
            "[MOCK RESPONSE — set GROQ_API_KEY in .env to enable real answers]\n\n"
            f"Based on the retrieved context, here is a simulated answer to: '{question}'"
        )

    response = _get_client().chat.completions.create(
        model=_MODEL,
        messages=[
            {"role": "system", "content": _SYSTEM_TEMPLATE.format(context=context)},
            {"role": "user", "content": question},
        ],
        temperature=0.2,
        max_tokens=512,
    )
    return response.choices[0].message.content
