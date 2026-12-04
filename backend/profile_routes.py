from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.database import SessionLocal
from backend.auth_routes import get_current_user


router = APIRouter(
    prefix="/profile",
    tags=["Profile Details"]
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Fields that count toward profile completeness
COMPLETENESS_FIELDS = [
    "first_name", "last_name", "display_name", "phone", "gender",
    "date_of_birth", "street", "country", "state", "city", "bio",
]


class ProfileUpdate(BaseModel):
    first_name: str = Field("", max_length=100)
    last_name: str = Field("", max_length=100)
    display_name: str = Field("", max_length=150)
    phone: str = Field("", max_length=20)
    gender: str = Field("", max_length=30)
    date_of_birth: str | None = None
    street: str = Field("", max_length=255)
    country: str = Field("", max_length=100)
    state: str = Field("", max_length=100)
    city: str = Field("", max_length=100)
    language: str = Field("English", max_length=50)
    timezone: str = Field("Asia/Kolkata", max_length=60)
    bio: str = Field("", max_length=500)


def _completeness(data):
    filled = sum(1 for key in COMPLETENESS_FIELDS if data.get(key))
    return round(filled * 100 / len(COMPLETENESS_FIELDS))


@router.get("/details")
def get_details(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    row = db.execute(
        text("""
            SELECT id, username, email, password_hash, created_at,
                   first_name, last_name, display_name, phone, gender,
                   date_of_birth, street, country, state, city,
                   language, timezone, bio
            FROM users
            WHERE id = :user_id
        """),
        {"user_id": current_user["id"]}
    ).mappings().first()

    if not row:
        raise HTTPException(status_code=404, detail="User not found.")

    data = {
        "first_name": row["first_name"] or "",
        "last_name": row["last_name"] or "",
        "display_name": row["display_name"] or "",
        "phone": row["phone"] or "",
        "gender": row["gender"] or "",
        "date_of_birth": row["date_of_birth"].isoformat() if row["date_of_birth"] else "",
        "street": row["street"] or "",
        "country": row["country"] or "",
        "state": row["state"] or "",
        "city": row["city"] or "",
        "language": row["language"] or "English",
        "timezone": row["timezone"] or "Asia/Kolkata",
        "bio": row["bio"] or "",
    }

    return {
        "id": row["id"],
        "username": row["username"],
        "email": row["email"],
        "joined_at": row["created_at"].isoformat() if row["created_at"] else None,
        "sign_in_method": "Email and password" if row["password_hash"] else "Google or Microsoft",
        "completeness": _completeness(data),
        **data,
    }


@router.put("/details")
def save_details(
    data: ProfileUpdate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    values = data.model_dump()

    # An empty date means "not set"
    if not values["date_of_birth"]:
        values["date_of_birth"] = None

    try:
        db.execute(
            text("""
                UPDATE users SET
                    first_name = :first_name,
                    last_name = :last_name,
                    display_name = :display_name,
                    phone = :phone,
                    gender = :gender,
                    date_of_birth = :date_of_birth,
                    street = :street,
                    country = :country,
                    state = :state,
                    city = :city,
                    language = :language,
                    timezone = :timezone,
                    bio = :bio
                WHERE id = :user_id
            """),
            {**values, "user_id": current_user["id"]}
        )
        db.commit()

    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not save profile.")

    return {"success": True, "completeness": _completeness(values)}