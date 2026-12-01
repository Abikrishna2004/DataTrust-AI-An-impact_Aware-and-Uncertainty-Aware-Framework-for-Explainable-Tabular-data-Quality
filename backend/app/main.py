from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.api.v1 import api_router
from app.api.v1.endpoints import analyses, auth, datasets, health, issues
from app.core.config import settings
from app.core.logging import setup_logging
from app.core.middleware import RequestIDMiddleware
from app.db.session import async_engine
from app.models.base import Base


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan setup and teardown."""
    setup_logging()

    # If using local SQLite database, auto-initialize all 16 tables
    if "sqlite" in settings.SQLALCHEMY_DATABASE_URI and async_engine:
        async with async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
    lifespan=lifespan,
)

# Request ID & Logging Middleware
app.add_middleware(RequestIDMiddleware)

# CORS Middleware
if settings.EFFECTIVE_CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.EFFECTIVE_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# Include API v1 Router (/api/v1/...)
app.include_router(api_router, prefix=settings.API_V1_STR)

# Direct root-level mounts requested for convenience
app.include_router(health.router, tags=["health"])
app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(datasets.router, prefix="/datasets", tags=["datasets"])
app.include_router(analyses.router, prefix="/analyses", tags=["analyses"])
app.include_router(issues.router, prefix="/issues", tags=["issues"])


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Return JSON 500 inside ExceptionMiddleware so CORSMiddleware headers are preserved."""
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    """Root endpoint redirecting to health."""
    return {"message": "Data Trust API", "docs": f"{settings.API_V1_STR}/docs"}
