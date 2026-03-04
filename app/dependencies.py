from typing import Optional
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models import User
from app.services.auth_service import decode_token
from app import exceptions as ex

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not credentials:
        raise ex.token_invalid()
    payload = decode_token(credentials.credentials, expected_type="access")
    user_id = payload.get("sub")
    if not user_id:
        raise ex.token_invalid()
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise ex.token_invalid()
    
    request.state.user_id = str(user.id)
    return user


def require_roles(*roles: str):
    """Dependency factory that restricts endpoint to given roles."""
    async def _check(user: User = Depends(get_current_user)):
        if user.role not in roles:
            raise ex.access_denied()
        return user
    return _check


def require_seller_or_admin():
    return require_roles("SELLER", "ADMIN")

def require_admin():
    return require_roles("ADMIN")

def require_user_or_admin():
    return require_roles("USER", "ADMIN")
