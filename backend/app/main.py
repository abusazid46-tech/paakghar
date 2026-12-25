"""PAAKGHAR (পাকঘৰ) — FastAPI Application Entrypoint."""
import os
from contextlib import asynccontextmanager
import jwt
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded

from app.api.v1.router import api_v1_router
from app.core.config import settings
from app.core.database import AsyncSessionLocal, Base, engine
from app.core.events import ws_manager
from app.core import models_registry  # noqa: F401
from app.core.rate_limit import limiter, rate_limit_exceeded_handler
from app.core.security import decode_token
from app.core.seed import seed_platform_defaults


@asynccontextmanager
async def lifespan(app: FastAPI):
    # In production/staging, schema is managed strictly via `alembic upgrade head`.
    if settings.APP_ENV == "development" and settings.DATABASE_URL.startswith("sqlite"):
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as db:
        await seed_platform_defaults(db)
    yield


app = FastAPI(
    title="PAAKGHAR (পাকঘৰ) API",
    description="The Complete Multi-Tenant Restaurant Operating System by Jajabor AI",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.APP_ENV != "production" else None,
    redoc_url="/redoc" if settings.APP_ENV != "production" else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)


@app.get("/health", tags=["Health"])
async def root_health():
    return {"status": "ok", "app": settings.APP_NAME, "env": settings.APP_ENV}


app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)

os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")


@app.websocket(f"{settings.API_V1_PREFIX}/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(...),
    branch_id: str | None = Query(default=None),
):
    try:
        payload = decode_token(token)
        if payload.get("type") != "access" or not payload.get("tenant_id"):
            await websocket.close(code=4401)
            return
    except jwt.PyJWTError:
        await websocket.close(code=4401)
        return

    tenant_id = str(payload["tenant_id"])
    await ws_manager.connect(websocket, tenant_id=tenant_id, branch_id=branch_id)
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, tenant_id=tenant_id, branch_id=branch_id)

