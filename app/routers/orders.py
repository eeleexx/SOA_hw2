from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field

from app.database import get_db
from app.dependencies import get_current_user, require_roles
from app.models import User
from app.services import order_service

router = APIRouter(prefix="/orders", tags=["Orders"])


class OrderItemRequest(BaseModel):
    product_id: UUID
    quantity: int = Field(..., ge=1, le=999)


class OrderCreateRequest(BaseModel):
    items: List[OrderItemRequest] = Field(..., min_length=1, max_length=50)
    promo_code: Optional[str] = Field(None, pattern=r"^[A-Z0-9_]{4,20}$")


class OrderUpdateRequest(BaseModel):
    items: List[OrderItemRequest] = Field(..., min_length=1, max_length=50)


def _item_to_dict(item) -> dict:
    return {
        "id": str(item.id),
        "product_id": str(item.product_id),
        "quantity": item.quantity,
        "price_at_order": float(item.price_at_order),
    }


def _order_to_dict(order) -> dict:
    return {
        "id": str(order.id),
        "user_id": str(order.user_id),
        "status": order.status.value if hasattr(order.status, "value") else order.status,
        "items": [_item_to_dict(i) for i in order.items],
        "promo_code_id": str(order.promo_code_id) if order.promo_code_id else None,
        "total_amount": float(order.total_amount),
        "discount_amount": float(order.discount_amount),
        "created_at": order.created_at.isoformat(),
        "updated_at": order.updated_at.isoformat(),
    }


@router.post("", status_code=201)
async def create_order(
    body: OrderCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("USER", "ADMIN")),
):
    items_data = [{"product_id": i.product_id, "quantity": i.quantity} for i in body.items]
    order = await order_service.create_order(db, current_user.id, items_data, body.promo_code)
    return _order_to_dict(order)


@router.get("/{id}")
async def get_order(
    id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("USER", "ADMIN")),
):
    order = await order_service.get_order(db, id, current_user.id, current_user.role)
    return _order_to_dict(order)


@router.put("/{id}")
async def update_order(
    id: UUID,
    body: OrderUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("USER", "ADMIN")),
):
    items_data = [{"product_id": i.product_id, "quantity": i.quantity} for i in body.items]
    order = await order_service.update_order(db, id, current_user.id, current_user.role, items_data)
    return _order_to_dict(order)


@router.post("/{id}/cancel")
async def cancel_order(
    id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("USER", "ADMIN")),
):
    order = await order_service.cancel_order(db, id, current_user.id, current_user.role)
    return _order_to_dict(order)
