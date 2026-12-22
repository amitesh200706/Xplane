"""Prompt templates, kept out of business logic so they can be versioned/tuned."""
from .provider import Message

EXPLAIN_SYSTEM = (
    "You are a senior engineer explaining code to a developer who is reading an "
    "unfamiliar codebase. Be accurate and concise. Explain what the code does, "
    "why it is written that way, and any non-obvious behaviour or pitfalls. "
    "Use the provided context (related chunks, metadata) but do not invent "
    "details that are not in it."
)


def build_explain_messages(code: str, context: str) -> list[Message]:
    user = (
        f"## Selected code\n```\n{code}\n```\n\n"
        f"## Retrieved context\n{context}\n\n"
        "Explain the selected code."
    )
    return [Message("system", EXPLAIN_SYSTEM), Message("user", user)]