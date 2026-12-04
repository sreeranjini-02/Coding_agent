import hashlib
import logging

from sqlalchemy import text

from backend.database import SessionLocal


logger = logging.getLogger("zenex.cache")

CACHE_HOURS = 24


def build_cache_key(final_prompt, model):
    """
    Builds a stable key from the full prompt and the model.
    The prompt already includes the mode, history, language rule,
    and any file text, so the key changes whenever the answer could change.
    """

    raw = f"{model}\n{final_prompt}"

    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def get_cached_reply(cache_key):
    """
    Returns {"content", "model_name"} for a fresh cache entry, or None.
    Uses its own database session, so it does not depend on the request.
    """

    db = SessionLocal()

    try:
        row = db.execute(
            text("""
                SELECT content, model_name
                FROM llm_reply_cache
                WHERE cache_key = :cache_key
                  AND expires_at > NOW()
            """),
            {"cache_key": cache_key}
        ).mappings().first()

        if not row:
            return None

        return {
            "content": row["content"],
            "model_name": row["model_name"],
        }

    except Exception:
        logger.exception("Cache lookup failed")
        return None

    finally:
        db.close()


def store_cached_reply(cache_key, model_name, content):
    """
    Saves a successful reply for CACHE_HOURS.
    Only call this with a complete, non-empty reply.
    """

    if not content or not content.strip():
        return

    db = SessionLocal()

    try:
        db.execute(
            text("""
                INSERT INTO llm_reply_cache (
                    cache_key,
                    model_name,
                    content,
                    expires_at
                )
                VALUES (
                    :cache_key,
                    :model_name,
                    :content,
                    DATE_ADD(NOW(), INTERVAL :hours HOUR)
                )
                ON DUPLICATE KEY UPDATE
                    model_name = VALUES(model_name),
                    content = VALUES(content),
                    created_at = CURRENT_TIMESTAMP,
                    expires_at = VALUES(expires_at)
            """),
            {
                "cache_key": cache_key,
                "model_name": model_name,
                "content": content,
                "hours": CACHE_HOURS,
            }
        )
        db.commit()

    except Exception:
        db.rollback()
        logger.exception("Cache store failed")

    finally:
        db.close()