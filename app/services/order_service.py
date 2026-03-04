from datetime import datetime, timezone
from uuid import UUID
from typing import List, Optional
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    Order, OrderItem, OrderStatus, Product, ProductStatus,
    PromoCode, UserOperation, OperationType,
    CANCELABLE_STATES, ORDER_TRANSITIONS,
)
from app.config import settings
from app import exceptions as ex


async def _check_rate_limit(db: AsyncSession, user_id: UUID, op_type: OperationType):
    """Raise ORDER_LIMIT_EXCEEDED if user performed this operation within N minutes."""
    result = await db.execute(
        select(UserOperation)
        .where(UserOperation.user_id == user_id, UserOperation.operation_type == op_type)
        .order_by(UserOperation.created_at.desc())
        .limit(1)
    )
    last_op = result.scalar_one_or_none()
    if last_op:
        now = datetime.now(timezone.utc)
        last_time = last_op.created_at.replace(tzinfo=timezone.utc)
        elapsed_minutes = (now - last_time).total_seconds() / 60
        if elapsed_minutes < settings.ORDER_RATE_LIMIT_MINUTES:
            raise ex.order_limit_exceeded()


async def _check_no_active_order(db: AsyncSession, user_id: UUID):
    """Raise ORDER_HAS_ACTIVE if user already has CREATED or PAYMENT_PENDING order."""
    result = await db.execute(
        select(Order).where(
            Order.user_id == user_id,
            Order.status.in_([OrderStatus.CREATED, OrderStatus.PAYMENT_PENDING]),
        )
    )
    if result.scalar_one_or_none():
        raise ex.order_has_active()


async def _validate_and_get_products(db: AsyncSession, items: list) -> dict:
    """Return {product_id: Product} dict, raising on missing or inactive products."""
    product_ids = [item["product_id"] for item in items]
    result = await db.execute(select(Product).where(Product.id.in_(product_ids)))
    found = {p.id: p for p in result.scalars().all()}

    for item in items:
        pid = item["product_id"]
        if pid not in found:
            raise ex.product_not_found()
        if found[pid].status != ProductStatus.ACTIVE:
            raise ex.product_inactive()

    return found


async def _check_stock(products: dict, items: list):
    """Raise INSUFFICIENT_STOCK with details if any product has insufficient stock."""
    insufficient = []
    for item in items:
        p = products[item["product_id"]]
        if p.stock < item["quantity"]:
            insufficient.append({
                "product_id": str(item["product_id"]),
                "requested": item["quantity"],
                "available": p.stock,
            })
    if insufficient:
        raise ex.insufficient_stock(insufficient)


async def _apply_promo(
    db: AsyncSession, promo_code_str: Optional[str], subtotal: Decimal
) -> tuple[Optional[PromoCode], Decimal]:
    """Return (promo_code, discount_amount). Validates promo and checks min_order_amount."""
    if not promo_code_str:
        return None, Decimal("0.00")

    result = await db.execute(select(PromoCode).where(PromoCode.code == promo_code_str))
    promo = result.scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if (
        promo is None
        or not promo.active
        or promo.current_uses >= promo.max_uses
        or promo.valid_from.replace(tzinfo=timezone.utc) > now
        or promo.valid_until.replace(tzinfo=timezone.utc) < now
    ):
        raise ex.promo_code_invalid()

    if subtotal < promo.min_order_amount:
        raise ex.promo_code_min_amount(float(promo.min_order_amount))

    if promo.discount_type == "PERCENTAGE":
        discount = subtotal * Decimal(str(promo.discount_value)) / Decimal("100")
        max_discount = subtotal * Decimal("0.70")
        discount = min(discount, max_discount)
    else:  # FIXED_AMOUNT
        discount = min(Decimal(str(promo.discount_value)), subtotal)

    return promo, discount.quantize(Decimal("0.01"))


async def create_order(
    db: AsyncSession,
    user_id: UUID,
    items_data: list,
    promo_code_str: Optional[str],
) -> Order:
    # 1. Rate limit
    await _check_rate_limit(db, user_id, OperationType.CREATE_ORDER)
    # 2. Active order
    await _check_no_active_order(db, user_id)
    # 3. Catalog check
    products = await _validate_and_get_products(db, items_data)
    # 4. Stock check
    await _check_stock(products, items_data)

    # 5. Reserve stock & snapshot prices
    order_items = []
    subtotal = Decimal("0.00")
    for item in items_data:
        p = products[item["product_id"]]
        p.stock -= item["quantity"]
        snapshot_price = Decimal(str(p.price))
        subtotal += snapshot_price * item["quantity"]
        order_items.append(OrderItem(
            product_id=p.id,
            quantity=item["quantity"],
            price_at_order=snapshot_price,
        ))

    # 7. Promo
    promo, discount = await _apply_promo(db, promo_code_str, subtotal)
    if promo:
        promo.current_uses += 1

    total = (subtotal - discount).quantize(Decimal("0.01"))

    # Create order
    order = Order(
        user_id=user_id,
        status=OrderStatus.CREATED,
        promo_code_id=promo.id if promo else None,
        total_amount=total,
        discount_amount=discount,
        items=order_items,
    )
    db.add(order)

    # 8. Record operation
    db.add(UserOperation(user_id=user_id, operation_type=OperationType.CREATE_ORDER))

    await db.commit()
    await db.refresh(order)
    # Reload with items
    result = await db.execute(
        select(Order).where(Order.id == order.id).options(
            selectinload(Order.items).selectinload(OrderItem.product)
        )
    )
    return result.scalar_one()


async def get_order_or_404(db: AsyncSession, order_id: UUID) -> Order:
    result = await db.execute(
        select(Order)
        .where(Order.id == order_id)
        .options(selectinload(Order.items).selectinload(OrderItem.product))
    )
    order = result.scalar_one_or_none()
    if not order:
        raise ex.order_not_found()
    return order


async def get_order(db: AsyncSession, order_id: UUID, user_id: UUID, role: str) -> Order:
    order = await get_order_or_404(db, order_id)
    if role == "USER" and str(order.user_id) != str(user_id):
        raise ex.order_ownership_violation()
    return order


async def update_order(
    db: AsyncSession,
    order_id: UUID,
    user_id: UUID,
    role: str,
    items_data: list,
) -> Order:
    order = await get_order_or_404(db, order_id)

    # 1. Ownership
    if role == "USER" and str(order.user_id) != str(user_id):
        raise ex.order_ownership_violation()

    # 2. State check
    if order.status != OrderStatus.CREATED:
        raise ex.invalid_state_transition(order.status.value)

    # 3. Rate limit
    await _check_rate_limit(db, user_id, OperationType.UPDATE_ORDER)

    # 4. Return old stock
    old_item_ids = [i.product_id for i in order.items]
    if old_item_ids:
        old_products_result = await db.execute(
            select(Product).where(Product.id.in_(old_item_ids))
        )
        old_products = {p.id: p for p in old_products_result.scalars().all()}
        for oi in order.items:
            old_products[oi.product_id].stock += oi.quantity

    # 5. Validate new items and reserve
    products = await _validate_and_get_products(db, items_data)
    await _check_stock(products, items_data)

    # Delete old items
    for oi in list(order.items):
        await db.delete(oi)

    new_items = []
    subtotal = Decimal("0.00")
    for item in items_data:
        p = products[item["product_id"]]
        p.stock -= item["quantity"]
        snapshot_price = Decimal(str(p.price))
        subtotal += snapshot_price * item["quantity"]
        new_items.append(OrderItem(
            order_id=order.id,
            product_id=p.id,
            quantity=item["quantity"],
            price_at_order=snapshot_price,
        ))
    for ni in new_items:
        db.add(ni)

    # 6. Recalculate promo
    old_promo_id = order.promo_code_id
    promo, discount = None, Decimal("0.00")

    if old_promo_id:
        old_promo_result = await db.execute(select(PromoCode).where(PromoCode.id == old_promo_id))
        old_promo = old_promo_result.scalar_one_or_none()
        if old_promo:
            now = datetime.now(timezone.utc)
            if (
                old_promo.active
                and old_promo.current_uses < old_promo.max_uses
                and old_promo.valid_from.replace(tzinfo=timezone.utc) <= now
                and old_promo.valid_until.replace(tzinfo=timezone.utc) >= now
                and subtotal >= old_promo.min_order_amount
            ):
                promo = old_promo
                if promo.discount_type == "PERCENTAGE":
                    d = subtotal * Decimal(str(promo.discount_value)) / Decimal("100")
                    d = min(d, subtotal * Decimal("0.70"))
                    discount = d.quantize(Decimal("0.01"))
                else:
                    discount = min(Decimal(str(promo.discount_value)), subtotal).quantize(Decimal("0.01"))
            else:
                # Promo no longer valid — remove it
                old_promo.current_uses -= 1
                order.promo_code_id = None

    total = (subtotal - discount).quantize(Decimal("0.01"))
    order.total_amount = total
    order.discount_amount = discount
    if promo:
        order.promo_code_id = promo.id

    # 7. Record UPDATE_ORDER
    db.add(UserOperation(user_id=user_id, operation_type=OperationType.UPDATE_ORDER))

    await db.commit()

    result = await db.execute(
        select(Order).where(Order.id == order.id).options(
            selectinload(Order.items).selectinload(OrderItem.product)
        )
    )
    return result.scalar_one()


async def cancel_order(db: AsyncSession, order_id: UUID, user_id: UUID, role: str) -> Order:
    order = await get_order_or_404(db, order_id)

    # 1. Ownership
    if role == "USER" and str(order.user_id) != str(user_id):
        raise ex.order_ownership_violation()

    # 2. State check
    if order.status not in CANCELABLE_STATES:
        raise ex.invalid_state_transition(order.status.value, "CANCELED")

    # 3. Return stock
    product_ids = [i.product_id for i in order.items]
    if product_ids:
        products_result = await db.execute(select(Product).where(Product.id.in_(product_ids)))
        products = {p.id: p for p in products_result.scalars().all()}
        for oi in order.items:
            products[oi.product_id].stock += oi.quantity

    # 4. Decrement promo usage
    if order.promo_code_id:
        promo_result = await db.execute(select(PromoCode).where(PromoCode.id == order.promo_code_id))
        promo = promo_result.scalar_one_or_none()
        if promo:
            promo.current_uses = max(0, promo.current_uses - 1)

    # 5. Cancel
    order.status = OrderStatus.CANCELED
    await db.commit()
    await db.refresh(order)

    result = await db.execute(
        select(Order).where(Order.id == order.id).options(
            selectinload(Order.items).selectinload(OrderItem.product)
        )
    )
    return result.scalar_one()
