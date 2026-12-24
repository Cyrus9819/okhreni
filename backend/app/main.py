from fastapi import FastAPI
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    accounts,
    admin,
    auth,
    cart,
    catalog,
    inventory,
    guest,
    media,
    operations,
    orders,
)
from app.core.config import settings

app = FastAPI(
    title="OKHRENI API",
    version="1.0.0",
    description="Nepal-focused calisthenics equipment commerce API",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Admin-Session",
        "X-Customer-Session",
    ],
)
app.include_router(accounts.router, prefix="/api")
app.include_router(inventory.router, prefix="/api")
app.include_router(media.router)
app.include_router(guest.router, prefix="/api")
app.include_router(cart.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(catalog.router, prefix="/api")
app.include_router(operations.router, prefix="/api")
app.include_router(orders.router, prefix="/api")
app.include_router(admin.router, prefix="/api")


@app.get("/health", tags=["operations"])
def health():
    return {"status": "ok", "service": "okhreni-api"}


@app.middleware("http")
async def private_responses(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith(
        (
            "/api/guest",
            "/api/cart",
            "/api/auth/",
            "/api/customer",
            "/api/orders",
            "/api/admin/",
        )
    ):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(RequestValidationError)
async def safe_validation(request, exc):
    if request.url.path.startswith(
        (
            "/api/guest",
            "/api/cart",
            "/api/auth/",
            "/api/customer",
            "/api/orders",
            "/api/admin/",
            "/api/products",
        )
    ):
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Invalid request",
                "fields": [
                    {"location": err["loc"], "code": err["type"]}
                    for err in exc.errors()
                ],
            },
        )
    return await request_validation_exception_handler(request, exc)
