import math
import re
from collections import Counter


# Words that are too common to help match a question to a file section
WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")

STOP_WORDS = {
    "the", "and", "for", "this", "that", "with", "what", "how", "why",
    "are", "was", "from", "can", "you", "please", "explain", "show",
    "give", "tell", "about", "into", "when", "where", "which", "does",
}


def chunk_text(text, size=1200, overlap=150):
    """Splits text into overlapping pieces so no sentence is cut off completely."""
    chunks = []
    start = 0

    while start < len(text):
        chunk = text[start:start + size].strip()

        if chunk:
            chunks.append(chunk)

        start += size - overlap

    return chunks


def select_relevant_text(text, question, budget_chars=6000):
    """
    Returns the whole text if it fits the budget.
    Otherwise returns the chunks whose words best match the question,
    kept in their original order. No model call is made.
    """

    if len(text) <= budget_chars:
        return text

    terms = {
        word.lower()
        for word in WORD.findall(question or "")
        if word.lower() not in STOP_WORDS
    }

    # No useful words in the question: return the start of the file
    if not terms:
        return text[:budget_chars]

    chunks = chunk_text(text)
    scored = []

    for index, chunk in enumerate(chunks):
        words = [word.lower() for word in WORD.findall(chunk)]
        counts = Counter(words)
        matches = sum(counts[term] for term in terms)

        # Divide by length so long chunks don't win just by being long
        score = matches / math.sqrt(len(words) + 1)

        scored.append((score, index, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)

    picked = []
    used = 0

    for score, index, chunk in scored:
        if used + len(chunk) > budget_chars:
            continue

        picked.append((index, chunk))
        used += len(chunk)

    # Restore the original order so the text still reads naturally
    picked.sort(key=lambda item: item[0])

    return "\n...\n".join(chunk for _, chunk in picked)