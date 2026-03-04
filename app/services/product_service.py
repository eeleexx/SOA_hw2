from typing import Optional
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Product, ProductStatus
from app import exceptions as ex


async def get_product_or_404(db: AsyncSession, product_id: UUID) -> Product:
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise ex.product_not_found()
    return product


async def create_product(db: AsyncSession, data: dict, seller_id: UUID) -> Product:
    product = Product(**data, seller_id=seller_id)
    db.add(product)
    await db.commit()
    await db.refresh(product)
    return product


async def get_product(db: AsyncSession, product_id: UUID) -> Product:
    return await get_product_or_404(db, product_id)


async def list_products(
    db: AsyncSession,
    page: int = 0,
    size: int = 20,
    status: Optional[str] = None,
    category: Optional[str] = None,
) -> dict:
    query = select(Product)
    count_query = select(func.count()).select_from(Product)

    if status:
        query = query.where(Product.status == status)
        count_query = count_query.where(Product.status == status)
    if category:
        query = query.where(Product.category == category)
        count_query = count_query.where(Product.category == category)

    total = (await db.execute(count_query)).scalar()
    result = await db.execute(query.offset(page * size).limit(size))
    products = result.scalars().all()

    return {"items": products, "totalElements": total, "page": page, "size": size}


async def update_product(db: AsyncSession, product_id: UUID, data: dict, user_id: UUID, role: str) -> Product:
    product = await get_product_or_404(db, product_id)

    if role == "SELLER" and str(product.seller_id) != str(user_id):
        raise ex.access_denied("You can only update your own products")

    for key, value in data.items():
        if value is not None:
            setattr(product, key, value)

    await db.commit()
    await db.refresh(product)
    return product


async def archive_product(db: AsyncSession, product_id: UUID, user_id: UUID, role: str) -> Product:
    product = await get_product_or_404(db, product_id)

    if role == "SELLER" and str(product.seller_id) != str(user_id):
        raise ex.access_denied("You can only archive your own products")

    product.status = ProductStatus.ARCHIVED
    await db.commit()
    await db.refresh(product)
    return product
