from datetime import datetime
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.security import ensure_user_home, get_current_user, hash_password, require_admin

router = APIRouter(prefix="/api/users", tags=["users"])


class UserDirectoryItem(BaseModel):
    id: int
    username: str
    display_name: str


class UserAdminItem(BaseModel):
    id: int
    username: str
    display_name: str
    role: str
    is_active: bool
    must_change_password: bool
    created_at: datetime


class CreateUserRequest(BaseModel):
    username: str = Field(min_length=2, max_length=64, pattern=r"^[a-zA-Z0-9._-]+$")
    display_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=4, max_length=256)
    role: Literal["admin", "user"] = "user"


class UpdateUserRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    role: Literal["admin", "user"] | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=4, max_length=256)


def _to_admin_item(user: User) -> UserAdminItem:
    return UserAdminItem(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        role=user.role,
        is_active=user.is_active,
        must_change_password=user.must_change_password,
        created_at=user.created_at,
    )


@router.get("/directory", response_model=list[UserDirectoryItem])
def list_user_directory(
    _current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    users = db.scalars(
        select(User).where(User.is_active.is_(True)).order_by(User.display_name.asc())
    ).all()
    return [UserDirectoryItem(id=u.id, username=u.username, display_name=u.display_name) for u in users]


@router.get("", response_model=list[UserAdminItem])
def list_users(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    users = db.scalars(select(User).order_by(User.created_at.asc())).all()
    return [_to_admin_item(u) for u in users]


@router.post("", response_model=UserAdminItem, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: CreateUserRequest,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    username = payload.username.strip().lower()
    existing = db.scalar(select(User).where(User.username == username))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Nome de usuario ja existe")

    user = User(
        username=username,
        display_name=payload.display_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
        must_change_password=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    ensure_user_home(db, user)
    return _to_admin_item(user)


@router.patch("/{user_id}", response_model=UserAdminItem)
def update_user(
    user_id: int,
    payload: UpdateUserRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario nao encontrado")

    if user.id == admin.id and payload.is_active is False:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nao e possivel desativar a propria conta")
    if user.id == admin.id and payload.role == "user":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nao e possivel remover seu proprio papel de administrador")

    if payload.display_name is not None:
        user.display_name = payload.display_name.strip()
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)

    db.commit()
    db.refresh(user)
    return _to_admin_item(user)


@router.delete("/{user_id}")
def delete_user(
    user_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if user_id == admin.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nao e possivel excluir a propria conta")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario nao encontrado")
    db.delete(user)
    db.commit()
    return {"ok": True}
