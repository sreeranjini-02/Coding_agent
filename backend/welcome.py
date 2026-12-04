from sqlalchemy import text

from backend.database import SessionLocal


TOOL_TIPS = {
    "generate": "Describe what you want to build, and I'll write the code.",
    "debug": "Paste the code and the error message, and I'll find the fix.",
    "explain": "Paste code and I'll walk through what it does.",
    "review": "Paste code and I'll check it for issues and security risks.",
    "optimize": "Paste code and I'll return a shorter version with a summary.",
    "tests": "Paste a function or class and I'll write test cases for it.",
    "convert": "Paste code and choose a target language in the dropdown.",
}


def build_welcome(user_id):
    """
    Returns a fixed welcome message with a tool tip.
    No username or chat count is shown, and no model is called.
    """

    db = SessionLocal()

    try:
        last_mode = db.execute(
            text("""
                SELECT mode
                FROM conversations
                WHERE user_id = :user_id
                ORDER BY updated_at DESC
                LIMIT 1
            """),
            {"user_id": user_id}
        ).scalar()

    except Exception:
        last_mode = None

    finally:
        db.close()

    tip = TOOL_TIPS.get(last_mode or "generate", TOOL_TIPS["generate"])

    return {
        "greeting": "Welcome to ZENEX.",
        "detail": "",
        "tip": tip,
    }