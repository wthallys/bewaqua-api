from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import reports, beaches, analysis
from app.core.config import settings
from app.core.logging import get_logger, setup_logging

setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    from app.db.connection import initialize_schema
    initialize_schema()
    logger.info("Bewaqua API started on %s:%s", settings.api_host, settings.api_port)
    yield
    # Shutdown (nothing to do yet)


app = FastAPI(
    title="Bewaqua API",
    description=(
        "Beach water quality data for Alagoas (Brazil), "
        "sourced from IMA-AL weekly reports."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(reports.router)
app.include_router(beaches.router)
app.include_router(analysis.router)


@app.get("/", tags=["Status"])
def root():
    """API status and database summary."""
    from app.db import repository as repo
    return {
        "api":     "Bewaqua",
        "version": "1.0.0",
        "docs":    "/docs",
        "db":      repo.get_db_status(),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True,
    )
