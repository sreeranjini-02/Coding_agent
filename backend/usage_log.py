import logging

from sqlalchemy import text

from backend.database import SessionLocal


logger = logging.getLogger("zenex.usage")

# Estimated tokens allowed per user per day. Tune after checking llm_usage.
DAILY_TOKEN_LIMIT = 200000


def tokens_used_today(user_id):
    """Returns the estimated tokens this user has used since midnight."""

    db = SessionLocal()

    try:
        total = db.execute(
            text("""
                SELECT COALESCE(SUM(input_tokens + output_tokens), 0)
                FROM llm_usage
                WHERE user_id = :user_id
                  AND created_at >= CURDATE()
            """),
            {"user_id": user_id}
        ).scalar()

        return int(total or 0)

    except Exception:
        logger.exception("Could not read today's usage")
        return 0

    finally:
        db.close()


def within_daily_limit(user_id, extra_tokens):
    """True if this request keeps the user under the daily limit."""

    return tokens_used_today(user_id) + extra_tokens <= DAILY_TOKEN_LIMIT


def record_usage(
    user_id,
    conversation_id,
    model_name,
    mode,
    input_tokens,
    output_tokens,
    cache_status="miss"
):
    """Saves one row of estimated token use to llm_usage."""

    db = SessionLocal()

    try:
        db.execute(
            text("""
                INSERT INTO llm_usage (
                    user_id,
                    conversation_id,
                    model_name,
                    mode,
                    input_tokens,
                    output_tokens,
                    cache_status
                )
                VALUES (
                    :user_id,
                    :conversation_id,
                    :model_name,
                    :mode,
                    :input_tokens,
                    :output_tokens,
                    :cache_status
                )
            """),
            {
                "user_id": user_id,
                "conversation_id": conversation_id,
                "model_name": model_name,
                "mode": mode,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cache_status": cache_status,
            }
        )
        db.commit()

    except Exception:
        db.rollback()
        logger.exception("Could not record usage")

    finally:
        db.close()