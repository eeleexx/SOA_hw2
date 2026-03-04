from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Auth"])


class RegisterRequest(BaseModel):
    username: str
    password: str
    role: str = "USER"


class LoginRequest(BaseModel):
    username: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


def _tokens(user: User) -> dict:
    return {
        "access_token": auth_service.create_access_token(str(user.id), user.role),
        "refresh_token": auth_service.create_refresh_token(str(user.id), user.role),
        "token_type": "bearer",
    }


@router.post("/register", status_code=201)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    user = await auth_service.register_user(db, body.username, body.password, body.role)
    return _tokens(user)


@router.post("/login")
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    user = await auth_service.authenticate_user(db, body.username, body.password)
    return _tokens(user)


@router.post("/refresh")
async def refresh(body: RefreshRequest):
    payload = auth_service.decode_token(body.refresh_token, expected_type="refresh")
    return {
        "access_token": auth_service.create_access_token(payload["sub"], payload["role"]),
        "refresh_token": auth_service.create_refresh_token(payload["sub"], payload["role"]),
        "token_type": "bearer",
    }
