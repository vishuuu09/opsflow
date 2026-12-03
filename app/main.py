"""Main application entry point for OpsFlow."""

from fastapi import FastAPI
from app.core.config import settings

app = FastAPI(
    title="OpsFlow API",
    description="Python-Based Operations & Data Processing Platform",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# Root endpoint
@app.get("/", tags=["root"])
async def root():
    """Root endpoint returning API info."""
    return {
        "message": "Welcome to OpsFlow API",
        "version": "0.1.0",
        "docs": "/api/docs",
    }

# Health check
@app.get("/health", tags=["root"])
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}

# Include API routers
from app.api import customers, products, orders, reports  # noqa: F401

app.include_router(customers.router)
app.include_router(products.router)
app.include_router(orders.router)
app.include_router(reports.router)