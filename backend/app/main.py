import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, engine
from app.routers import auth, me

_STARTUP_RETRIES = 10
_STARTUP_DELAY_SEC = 1.5


@asynccontextmanager
async def lifespan(_app: FastAPI):
    last_error: Exception | None = None
    for attempt in range(_STARTUP_RETRIES):
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            last_error = None
            break
        except Exception as exc:
            last_error = exc
            if attempt < _STARTUP_RETRIES - 1:
                await asyncio.sleep(_STARTUP_DELAY_SEC)
    if last_error is not None:
        raise last_error
    yield
    await engine.dispose()


def _cors_origins() -> list[str]:
    raw = get_settings().cors_origins.strip()
    if raw == "*":
        return ["*"]
    return [o.strip() for o in raw.split(",") if o.strip()]


app = FastAPI(
    title="HAPP VPN API",
    version="0.1.0",
    lifespan=lifespan,
)

_cors = _cors_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors,
    # A wildcard origin cannot be combined with credentials; this API authenticates
    # with bearer tokens (not cookies), so only enable credentials for an explicit list.
    allow_credentials=_cors != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(me.router, prefix="/api", tags=["me"])
