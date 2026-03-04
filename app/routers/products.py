from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field, validator

from app.database import get_db
from app.dependencies import get_current_user, require_roles
from app.models import User, ProductStatus
from app.services import product_service

router = APIRouter(prefix="/products", tags=["Products"])


# ─── Pydantic Schemas (using generated or inline) ────────────────────────────

class ProductCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=4000)
    price: float = Field(..., gt=0)
    stock: int = Field(..., ge=0)
    category: str = Field(..., min_length=1, max_length=100)
    status: ProductStatus = ProductStatus.ACTIVE


class ProductUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=4000)
    price: Optional[float] = Field(None, gt=0)
    stock: Optional[int] = Field(None, ge=0)
    category: Optional[str] = Field(None, min_length=1, max_length=100)
    status: Optional[ProductStatus] = None


def _product_to_dict(p) -> dict:
    return {
        "id": str(p.id),
        "name": p.name,
        "description": p.description,
        "price": float(p.price),
        "stock": p.stock,
        "category": p.category,
        "status": p.status.value if hasattr(p.status, "value") else p.status,
        "seller_id": str(p.seller_id),
        "created_at": p.created_at.isoformat(),
        "updated_at": p.updated_at.isoformat(),
    }


@router.get("")
async def list_products(
    page: int = Query(0, ge=0),
    size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await product_service.list_products(db, page, size, status, category)
    return {
        "items": [_product_to_dict(p) for p in result["items"]],
        "totalElements": result["totalElements"],
        "page": result["page"],
        "size": result["size"],
    }


@router.post("", status_code=201)
async def create_product(
    body: ProductCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("SELLER", "ADMIN")),
):
    product = await product_service.create_product(db, body.model_dump(), current_user.id)
    return _product_to_dict(product)


@router.get("/{id}")
async def get_product(
    id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    product = await product_service.get_product(db, id)
    return _product_to_dict(product)


@router.put("/{id}")
async def update_product(
    id: UUID,
    body: ProductUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("SELLER", "ADMIN")),
):
    product = await product_service.update_product(db, id, body.model_dump(exclude_none=True), current_user.id, current_user.role)
    return _product_to_dict(product)


@router.delete("/{id}")
async def archive_product(
    id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("SELLER", "ADMIN")),
):
    product = await product_service.archive_product(db, id, current_user.id, current_user.role)
    return _product_to_dict(product)
