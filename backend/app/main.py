"""UNIXE FastAPI backend."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .database import init_db
from .rate_limit import limiter
from .routers import admin, ads, auth, monetag_route, premium, referral, withdraw


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="UNIXE API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limits: 60/min per IP on /api generally, 10/min on auth, 120/min on
# the Monetag postback (Monetag retries aggressively; must not 429 it).
RATE_LIMITS = [
    ("/api/monetag/postback", 120, 60),
    ("/api/auth/verify", 10, 60),
    ("/api", 60, 60),
]


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    client_ip = request.client.host if request.client else "unknown"
    for prefix, limit, window in RATE_LIMITS:
        if path.startswith(prefix):
            if not limiter.allow(f"{client_ip}:{prefix}", limit, window):
                return JSONResponse(status_code=429, content={"detail": "rate limit exceeded"})
            break
    return await call_next(request)


@app.get("/api/health")
def health():
    return {"status": "ok"}


app.include_router(auth.router, prefix="/api", tags=["auth"])
app.include_router(ads.router, prefix="/api", tags=["ads"])
app.include_router(premium.router, prefix="/api", tags=["premium"])
app.include_router(referral.router, prefix="/api", tags=["referral"])
app.include_router(withdraw.router, prefix="/api", tags=["withdraw"])
app.include_router(admin.router, prefix="/api", tags=["admin"])
app.include_router(monetag_route.router, prefix="/api", tags=["monetag"])
