from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.identity.dependencies import CurrentUser
from app.core.config import settings
from app.core.database import get_db
from app.identity.models import User
from app.identity import service
from app.identity.schemas import ResponsibilitiesRead, Token, UserRead
from app.identity import passwords, tokens

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: Annotated[Session, Depends(get_db)]):
    """Logowanie formularzem OAuth2: w polu `username` podaj e-mail."""
    user = db.scalar(select(User).where(User.email == form.username.strip().lower()))
    password_ok = passwords.verify_password(form.password, user.hashed_password if user else None)

    # Ten sam komunikat dla złego hasła, nieznanego e-maila i konta nieaktywnego – nie zdradzamy, które konta istnieją.
    if user is None or not password_ok or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Nieprawidłowy e-mail lub hasło",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = tokens.create_access_token(
        str(user.id),
        role=user.role.value,
        secret=settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
        expires_minutes=settings.access_token_expire_minutes,
    )
    return Token(access_token=token, expires_in=settings.access_token_expire_minutes * 60)


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser):
    return service.present(user, user)


@router.get("/me/responsibilities", response_model=ResponsibilitiesRead)
def my_responsibilities(user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    """Twoje odpowiedzialności: aktywa, których jesteś właścicielem, ryzyka i zadania (sekcja „Moje”)."""
    return service.my_responsibilities(db, user)
