from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError, HTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.middleware.logging_middleware import LoggingMiddleware
from app.routers import auth, products, orders, promo_codes

app = FastAPI(
    title="Marketplace API",
    version="1.0.0",
    description="REST API for a Marketplace service with Contract-First approach.",
    openapi_url="/openapi.json",
    docs_url="/docs",
)

# ─── Middleware ───────────────────────────────────────────────────────────────
app.add_middleware(LoggingMiddleware)


# ─── Exception Handlers ───────────────────────────────────────────────────────

@app.exception_handler(StarletteHTTPException)
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc):
    """Override FastAPI's built-in handler so errors are NOT wrapped in {detail:...}."""
    if isinstance(exc.detail, dict):
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"error_code": "ERROR", "message": str(exc.detail), "details": None},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    details = []
    for error in exc.errors():
        details.append({
            "field": ".".join(str(loc) for loc in error["loc"] if loc != "body"),
            "issue": error["msg"],
        })
    return JSONResponse(
        status_code=400,
        content={"error_code": "VALIDATION_ERROR", "message": "Input validation failed", "details": {"fields": details}},
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"error_code": "INTERNAL_ERROR", "message": "Internal server error", "details": None},
    )


# ─── Routers ─────────────────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(products.router)
app.include_router(orders.router)
app.include_router(promo_codes.router)


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok"}

