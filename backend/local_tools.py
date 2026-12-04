import io
import logging
import re

logger = logging.getLogger("zenex.local_tools")

try:
    from pyflakes.api import check as pyflakes_check
    from pyflakes.reporter import Reporter
    PYFLAKES_AVAILABLE = True
except ImportError:
    PYFLAKES_AVAILABLE = False

try:
    import black
    BLACK_AVAILABLE = True
except ImportError:
    BLACK_AVAILABLE = False

try:
    from pygments.lexers import guess_lexer
    from pygments.util import ClassNotFound
    PYGMENTS_AVAILABLE = True
except ImportError:
    PYGMENTS_AVAILABLE = False


# Words and short phrases that need no model reply
TRIVIAL_PATTERN = re.compile(
    r"(hi|hello|hey|thanks|thank you|ok|okay|yes|no)[.!?]*",
    re.IGNORECASE,
)


def count_nonempty_lines(code):
    """Counts lines that contain something other than whitespace."""
    return sum(1 for line in (code or "").splitlines() if line.strip())


def optimize_stats(original, optimized):
    """
    Computes Optimize line counts in Python, not with the model.
    These numbers are exact, unlike numbers written by the model.
    """
    original_count = count_nonempty_lines(original)
    optimized_count = count_nonempty_lines(optimized)
    reduced = original_count - optimized_count
    percent = round((reduced / original_count) * 100, 2) if original_count else 0.0

    return {
        "original_lines": original_count,
        "optimized_lines": optimized_count,
        "reduced": reduced,
        "reduction_percent": percent,
    }


def lint_python(code):
    """
    Returns pyflakes warnings (unused imports, undefined names, and so on).
    Returns an empty list if pyflakes is not installed.
    """
    if not PYFLAKES_AVAILABLE:
        return []

    out = io.StringIO()
    err = io.StringIO()
    reporter = Reporter(out, err)
    pyflakes_check(code, "snippet.py", reporter)

    lines = (out.getvalue() + err.getvalue()).strip().splitlines()
    return [line.strip() for line in lines if line.strip()]


def format_python(code):
    """Formats Python with black. Returns the original code if black is missing or fails."""
    if not BLACK_AVAILABLE:
        return code

    try:
        return black.format_str(code, mode=black.Mode())
    except Exception:
        logger.exception("black formatting failed")
        return code


def detect_language(code):
    """
    Guesses the language of an unlabelled code block with pygments.
    Returns "text" if pygments is missing or cannot tell.
    No model call is made.
    """
    if not PYGMENTS_AVAILABLE or not (code or "").strip():
        return "text"

    try:
        return guess_lexer(code).name
    except ClassNotFound:
        return "text"


def is_trivial_prompt(text):
    """
    True for prompts that need no model call: very short input,
    or a plain greeting or acknowledgement.
    """
    stripped = (text or "").strip()

    if len(stripped) < 3:
        return True

    return TRIVIAL_PATTERN.fullmatch(stripped) is not None