from fastapi import HTTPException, status


class AppError(HTTPException):
    def __init__(self, status_code: int, error_code: str, message: str, details=None):
        self.error_code = error_code
        self.app_message = message
        self.details = details
        super().__init__(status_code=status_code, detail={"error_code": error_code, "message": message, "details": details})


# 400
def validation_error(details=None):
    return AppError(400, "VALIDATION_ERROR", "Input validation failed", details)

# 401
def token_expired():
    return AppError(401, "TOKEN_EXPIRED", "Access token has expired")

def token_invalid():
    return AppError(401, "TOKEN_INVALID", "Access token is invalid")

def refresh_token_invalid():
    return AppError(401, "REFRESH_TOKEN_INVALID", "Refresh token is invalid or expired")

# 403
def access_denied(message="You do not have permission to perform this action"):
    return AppError(403, "ACCESS_DENIED", message)

def order_ownership_violation():
    return AppError(403, "ORDER_OWNERSHIP_VIOLATION", "This order belongs to another user")

# 404
def product_not_found():
    return AppError(404, "PRODUCT_NOT_FOUND", "Product not found")

def order_not_found():
    return AppError(404, "ORDER_NOT_FOUND", "Order not found")

# 409
def product_inactive():
    return AppError(409, "PRODUCT_INACTIVE", "Product is not available for ordering")

def order_has_active():
    return AppError(409, "ORDER_HAS_ACTIVE", "You already have an active order")

def invalid_state_transition(from_state: str, to_state: str = None):
    msg = f"Order cannot transition from state {from_state}"
    if to_state:
        msg += f" to {to_state}"
    return AppError(409, "INVALID_STATE_TRANSITION", msg)

def insufficient_stock(items: list):
    return AppError(409, "INSUFFICIENT_STOCK", "Insufficient stock for one or more items", {"items": items})

# 422
def promo_code_invalid():
    return AppError(422, "PROMO_CODE_INVALID", "Promo code is invalid, expired, or exhausted")

def promo_code_min_amount(min_amount: float):
    return AppError(422, "PROMO_CODE_MIN_AMOUNT", f"Order total is below the minimum required (${min_amount:.2f})")

# 429
def order_limit_exceeded():
    return AppError(429, "ORDER_LIMIT_EXCEEDED", "You must wait before creating or updating another order")
