import re
import logging

logger = logging.getLogger("zenex.tokens")

try:
    import tiktoken
    _encoding = tiktoken.get_encoding("cl100k_base")
    TIKTOKEN_AVAILABLE = True
except Exception:
    _encoding = None
    TIKTOKEN_AVAILABLE = False
    logger.warning("tiktoken not available, using character estimate")


# Used only when tiktoken is missing
CHARS_PER_TOKEN = 3

CODE_FENCE = re.compile(r"```[\s\S]*?```")

OLD_MESSAGE_CHARS = 600


def estimate_tokens(text):
    """
    Counts tokens with tiktoken when available, otherwise estimates
    from characters. No model or API call is made either way.
    Note: Gemini uses its own tokenizer, so counts are approximate.
    """
    if not text:
        return 1

    if TIKTOKEN_AVAILABLE:
        return max(1, len(_encoding.encode(text, disallowed_special=())))

    return max(1, len(text) // CHARS_PER_TOKEN)


def shorten_old_code(text):
    """Replaces code blocks in older messages with a short placeholder."""
    return CODE_FENCE.sub("[code omitted from an older message]", text)


def compact_history(messages, max_tokens=1500, keep_full_messages=2):
    """
    messages: list of {"role", "content"} dicts, oldest first.

    1. The newest messages are kept exactly as written.
    2. Older messages lose their code blocks and are cut to a short length.
    3. The oldest messages are dropped until the total fits the budget.
    """

    if not messages:
        return []

    total_count = len(messages)
    compacted = []

    for index, message in enumerate(messages):
        content = message.get("content", "") or ""
        role = message.get("role", "")

        is_recent = index >= total_count - keep_full_messages

        if not is_recent:
            content = shorten_old_code(content)

            if len(content) > OLD_MESSAGE_CHARS:
                content = content[:OLD_MESSAGE_CHARS] + " ..."

        compacted.append({"role": role, "content": content})

    kept = []
    used = 0

    for message in reversed(compacted):
        cost = estimate_tokens(message["content"])

        if used + cost > max_tokens:
            break

        kept.append(message)
        used += cost

    return list(reversed(kept))