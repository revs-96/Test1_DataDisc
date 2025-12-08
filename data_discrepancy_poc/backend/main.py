"""
Main FastAPI Application
Data Discrepancy Detection POC
"""

import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.api.ingestion_api import router as ingestion_router
from backend.api.discrepancy_api import router as discrepancy_router
from backend.api.destination_api import router as destination_router
from backend.db.connection import DatabaseConnection, test_connection
from backend.worker.discrepancy_worker import start_worker, stop_worker
from backend.utils.config import config
from backend.utils.logger import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    logger.info("Starting Data Discrepancy Detection Application...")
    
    try:
        DatabaseConnection.initialize_pool()
        if test_connection():
            logger.info("Database connection successful")
        else:
            logger.warning("Database connection test failed - check your configuration")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        logger.warning("Application will start but database operations will fail")
    
    try:
        start_worker()
        logger.info("Background worker started")
    except Exception as e:
        logger.error(f"Failed to start worker: {e}")
    
    yield
    
    logger.info("Shutting down application...")
    stop_worker()
    DatabaseConnection.close_pool()
    logger.info("Application shutdown complete")


app = FastAPI(
    title="Data Discrepancy Detection API",
    description="""
    AI/ML-powered data discrepancy detection system with human-in-the-loop feedback.
    
    ## Features
    - Data ingestion from multiple source systems
    - Rule-based and ML-based discrepancy detection
    - Human review interface for discrepancy resolution
    - Continuous model improvement from feedback
    
    ## API Endpoints
    - `/api/ingest` - Ingest source data
    - `/api/discrepancies/open` - Get open discrepancies
    - `/api/discrepancies/resolve` - Resolve a discrepancy
    - `/api/destination` - Manage canonical data
    """,
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.api.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingestion_router, prefix="/api")
app.include_router(discrepancy_router, prefix="/api")
app.include_router(destination_router, prefix="/api")

frontend_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")


@app.get("/")
async def root():
    """Serve the frontend UI."""
    index_path = os.path.join(frontend_path, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return JSONResponse({
        "message": "Data Discrepancy Detection API",
        "docs": "/docs",
        "health": "/health"
    })


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    db_healthy = False
    try:
        db_healthy = test_connection()
    except Exception:
        pass
    
    return {
        "status": "healthy" if db_healthy else "degraded",
        "database": "connected" if db_healthy else "disconnected",
        "version": "1.0.0"
    }


@app.get("/api/health")
async def api_health():
    """API health check."""
    return {"status": "ok", "api": "running"}


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler."""
    logger.error(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "Internal server error",
            "detail": str(exc) if config.api.debug else "An error occurred"
        }
    )


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "backend.main:app",
        host=config.api.host,
        port=config.api.port,
        reload=config.api.debug,
        log_level="info"
    )
