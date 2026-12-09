
"""Main application entry point for OpsFlow."""

import logging
import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.database import engine
from app.core.logging_config import configure_logging
from app.core.rate_limiter import RateLimiter

from app.api import auth, customers, products, orders, reports


# -------------------------------------------------------------------
# Logging and rate limiting
# -------------------------------------------------------------------

configure_logging(settings.LOG_LEVEL, settings.LOG_FORMAT)

logger = logging.getLogger(__name__)

rate_limiter = RateLimiter(
    limit=settings.RATE_LIMIT_REQUESTS,
    window_seconds=settings.RATE_LIMIT_WINDOW_SECONDS,
)


# -------------------------------------------------------------------
# FastAPI application
# -------------------------------------------------------------------

app = FastAPI(
    title="OpsFlow API",
    description="Python-Based Operations & Data Processing Platform",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/openapi.json",
)


# -------------------------------------------------------------------
# CORS configuration
# -------------------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)


# -------------------------------------------------------------------
# Security headers
# -------------------------------------------------------------------

def apply_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(), geolocation=()"
    )
    return response


# -------------------------------------------------------------------
# Request logging and rate limiting middleware
# -------------------------------------------------------------------

@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    supplied_id = request.headers.get("X-Request-ID", "")

    try:
        request_id = (
            str(uuid.UUID(supplied_id))
            if supplied_id
            else str(uuid.uuid4())
        )
    except (ValueError, AttributeError):
        request_id = str(uuid.uuid4())

    request.state.request_id = request_id

    started_at = time.perf_counter()
    status_code = 500

    client_key = request.client.host if request.client else "unknown"

    allowed, remaining, retry_after = rate_limiter.check(client_key)

    try:
        if not allowed:
            status_code = 429

            response = JSONResponse(
                status_code=429,
                content={
                    "error": {
                        "code": "RATE_LIMIT_EXCEEDED",
                        "message": "Too many requests. Please try again later.",
                        "details": None,
                    },
                    "request_id": request_id,
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-Request-ID": request_id,
                    "X-RateLimit-Limit": str(rate_limiter.limit),
                    "X-RateLimit-Remaining": "0",
                },
            )

            return apply_security_headers(response)

        response = await call_next(request)

        status_code = response.status_code

        response.headers["X-Request-ID"] = request_id
        response.headers["X-RateLimit-Limit"] = str(rate_limiter.limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)

        return apply_security_headers(response)

    finally:
        duration_ms = (time.perf_counter() - started_at) * 1000

        logger.info(
            "HTTP request completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": status_code,
                "duration_ms": round(duration_ms, 2),
            },
        )


# -------------------------------------------------------------------
# HTTP exception handler
# -------------------------------------------------------------------

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
):
    detail = exc.detail

    message = (
        detail
        if isinstance(detail, str)
        else "The request could not be completed."
    )

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": f"HTTP_{exc.status_code}",
                "message": message,
                "details": (
                    jsonable_encoder(detail)
                    if not isinstance(detail, str)
                    else None
                ),
            },
            "request_id": getattr(request.state, "request_id", None),
        },
        headers={
            **(exc.headers or {}),
            "X-Request-ID": getattr(request.state, "request_id", ""),
        },
    )


# -------------------------------------------------------------------
# Validation exception handler
# -------------------------------------------------------------------

@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
):
    errors = [
        {
            "location": error.get("loc", []),
            "message": error.get("msg", "Invalid value"),
            "type": error.get("type", "value_error"),
        }
        for error in exc.errors()
    ]

    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed",
                "details": jsonable_encoder(errors),
            },
            "request_id": getattr(request.state, "request_id", None),
        },
        headers={
            "X-Request-ID": getattr(request.state, "request_id", "")
        },
    )


# -------------------------------------------------------------------
# Unexpected exception handler
# -------------------------------------------------------------------

@app.exception_handler(Exception)
async def unexpected_exception_handler(
    request: Request,
    exc: Exception,
):
    logger.exception(
        "Unhandled API exception",
        extra={
            "request_id": getattr(request.state, "request_id", None)
        },
    )

    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected error occurred.",
                "details": None,
            },
            "request_id": getattr(request.state, "request_id", None),
        },
        headers={
            "X-Request-ID": getattr(request.state, "request_id", "")
        },
    )


# -------------------------------------------------------------------
# Root endpoint
# -------------------------------------------------------------------

@app.get("/", tags=["root"])
async def root():
    return {
        "message": "Welcome to OpsFlow API",
        "version": "0.1.0",
        "docs": "/api/docs",
        "openapi": "/openapi.json",
        "health": "/health",
    }


# -------------------------------------------------------------------
# Health endpoints
# -------------------------------------------------------------------

@app.get("/health", tags=["root"])
async def health_check():
    return {"status": "healthy"}


@app.get("/health/live", tags=["root"])
async def liveness_check():
    return {"status": "alive"}


@app.get("/health/ready", tags=["root"])
async def readiness_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    except Exception:
        logger.warning(
            "Readiness check failed: database is unavailable"
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "Service is not ready because the database "
                "is unavailable."
            ),
        )

    return {
        "status": "ready",
        "checks": {
            "database": "ok"
        },
    }


# -------------------------------------------------------------------
# API routers
# -------------------------------------------------------------------

app.include_router(auth.router)
app.include_router(customers.router)
app.include_router(products.router)
app.include_router(orders.router)
app.include_router(reports.router)


# -------------------------------------------------------------------
# Application startup diagnostics
# -------------------------------------------------------------------

@app.on_event("startup")
async def startup_event():
    logger.info("OpsFlow API started successfully")
    logger.info("Swagger documentation: /api/docs")
    logger.info("OpenAPI schema: /openapi.json")
