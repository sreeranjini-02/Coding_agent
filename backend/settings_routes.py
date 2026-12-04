from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.database import SessionLocal
from backend.auth_routes import get_current_user


router = APIRouter(
    prefix="/settings",
    tags=["Settings"]
)


# --------------------------------------------------
# ALLOWED VALUES (must match the rest of the app)
# --------------------------------------------------

ALLOWED_MODELS = {
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-3.7-flash",
    "gemini-3.8-flash",
}

VALID_REPLY_LANGUAGES = {
    "English",
    "Tamil",
    "Hindi",
    "Telugu",
    "Malayalam",
    "Kannada",
}

VALID_THEMES = {"light", "dark"}


# Used when a user has not saved any settings yet.
# Auto fallback is off, so one message makes one model call by default.
DEFAULTS = {
    "default_model": "gemini-3.5-flash-lite",
    "auto_fallback": False,
    "default_reply_language": "English",
    "theme": "light",
}


# --------------------------------------------------
# DATABASE
# --------------------------------------------------

def get_db():
    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()


# --------------------------------------------------
# REQUEST MODEL
# --------------------------------------------------

class SettingsUpdate(BaseModel):
    default_model: str = Field(..., max_length=50)
    auto_fallback: bool
    default_reply_language: str = Field(..., max_length=20)
    theme: str = Field(..., max_length=10)


# --------------------------------------------------
# GET SETTINGS
# --------------------------------------------------

@router.get("")
def get_settings(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):

    row = db.execute(
        text("""
            SELECT
                default_model,
                auto_fallback,
                default_reply_language,
                theme
            FROM user_preferences
            WHERE user_id = :user_id
        """),
        {"user_id": current_user["id"]}
    ).mappings().first()

    if not row:
        return DEFAULTS

    return {
        "default_model": row["default_model"],
        "auto_fallback": bool(row["auto_fallback"]),
        "default_reply_language": row["default_reply_language"],
        "theme": row["theme"],
    }


# --------------------------------------------------
# SAVE SETTINGS
# --------------------------------------------------

@router.put("")
def save_settings(
    data: SettingsUpdate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):

    if data.default_model not in ALLOWED_MODELS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported model."
        )

    if data.default_reply_language not in VALID_REPLY_LANGUAGES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported reply language."
        )

    if data.theme not in VALID_THEMES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported theme."
        )

    try:

        db.execute(
            text("""
                INSERT INTO user_preferences (
                    user_id,
                    default_model,
                    auto_fallback,
                    default_reply_language,
                    theme
                )
                VALUES (
                    :user_id,
                    :default_model,
                    :auto_fallback,
                    :default_reply_language,
                    :theme
                )
                ON DUPLICATE KEY UPDATE
                    default_model = VALUES(default_model),
                    auto_fallback = VALUES(auto_fallback),
                    default_reply_language = VALUES(default_reply_language),
                    theme = VALUES(theme)
            """),
            {
                "user_id": current_user["id"],
                "default_model": data.default_model,
                "auto_fallback": data.auto_fallback,
                "default_reply_language": data.default_reply_language,
                "theme": data.theme,
            }
        )

        db.commit()

    except Exception:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not save settings."
        )

    return {
        "success": True,
        **data.model_dump()
    }