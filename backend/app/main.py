from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api import auth, catalog, orders, admin
app = FastAPI(title="OKHRENI API", version="1.0.0", description="Nepal-focused calisthenics equipment commerce API")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router, prefix="/api")
app.include_router(catalog.router, prefix="/api")
app.include_router(orders.router, prefix="/api")
app.include_router(admin.router, prefix="/api")
@app.get("/health", tags=["operations"])
def health(): return {"status": "ok", "service": "okhreni-api"}
