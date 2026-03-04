from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.models import PromoCode
from app import exceptions as ex


async def create_promo_code(db: AsyncSession, data: dict) -> PromoCode:
    # Check uniqueness
    result = await db.execute(select(PromoCode).where(PromoCode.code == data["code"]))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=409,
            detail={"error_code": "PROMO_CODE_EXISTS", "message": "Promo code already exists", "details": None}
        )
    promo = PromoCode(**data)
    db.add(promo)
    await db.commit()
    await db.refresh(promo)
    return promo
