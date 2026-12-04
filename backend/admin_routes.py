from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.database import SessionLocal
from backend.auth_routes import get_current_user


router = APIRouter(
    prefix="/admin",
    tags=["Admin"]
)

VALID_ROLES = {"admin", "user"}


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def require_admin(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Allows the request only if the logged-in user has the admin role."""

    role = db.execute(
        text("SELECT role FROM users WHERE id = :user_id"),
        {"user_id": current_user["id"]}
    ).scalar()

    if role != "admin":
        raise HTTPException(status_code=403, detail="Admins only.")

    return current_user


class RoleUpdate(BaseModel):
    role: str


@router.get("/users")
def list_users(
    admin=Depends(require_admin),
    db: Session = Depends(get_db)
):
    rows = db.execute(
        text("""
            SELECT id, username, email, role, created_at
            FROM users
            ORDER BY id ASC
        """)
    ).mappings().all()

    return {
        "users": [
            {
                "id": row["id"],
                "username": row["username"],
                "email": row["email"],
                "role": row["role"],
                "created_at": row["created_at"].isoformat() if row["created_at"] else None,
            }
            for row in rows
        ]
    }


@router.put("/users/{user_id}/role")
def change_role(
    user_id: int,
    data: RoleUpdate,
    admin=Depends(require_admin),
    db: Session = Depends(get_db)
):
    if data.role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="Role must be admin or user.")

    # Stops an admin from removing their own admin access by mistake
    if user_id == admin["id"] and data.role != "admin":
        raise HTTPException(status_code=400, detail="You cannot remove your own admin role.")

    result = db.execute(
        text("UPDATE users SET role = :role WHERE id = :user_id"),
        {"role": data.role, "user_id": user_id}
    )
    db.commit()

    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="User not found.")

    return {"success": True, "user_id": user_id, "role": data.role}