from datetime import datetime
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field

from app.database import get_db
from app.dependencies import require_roles
from app.models import User
from app.services import promo_service

router = APIRouter(prefix="/promo-codes", tags=["PromoCodes"])


class PromoCodeCreateRequest(BaseModel):
    code: str = Field(..., pattern=r"^[A-Z0-9_]{4,20}$")
    discount_type: str = Field(..., pattern=r"^(PERCENTAGE|FIXED_AMOUNT)$")
    discount_value: float = Field(..., gt=0)
    min_order_amount: float = Field(0.0, ge=0)
    max_uses: int = Field(..., ge=1)
    valid_from: datetime
    valid_until: datetime
    active: bool = True


def _promo_to_dict(p) -> dict:
    return {
        "id": str(p.id),
        "code": p.code,
        "discount_type": p.discount_type,
        "discount_value": float(p.discount_value),
        "min_order_amount": float(p.min_order_amount),
        "max_uses": p.max_uses,
        "current_uses": p.current_uses,
        "valid_from": p.valid_from.isoformat(),
        "valid_until": p.valid_until.isoformat(),
        "active": p.active,
    }


@router.post("", status_code=201)
async def create_promo_code(
    body: PromoCodeCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("SELLER", "ADMIN")),
):
    promo = await promo_service.create_promo_code(db, body.model_dump())
    return _promo_to_dict(promo)
