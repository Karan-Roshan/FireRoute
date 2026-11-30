"""FastAPI application factory and process entry point."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import router as v1_router
from app.core.settings import settings
from app.db.database import SessionLocal, engine
from app.db.seed import seed_fire_stations
from app.exceptions.handlers import InternalErrorMiddleware, register_exception_handlers
from app.models import Base

logging.basicConfig(
    level=logging.WARNING if settings.is_production else logging.INFO,
    format="%(asctime)s %(levelname)-5s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Prepare the database on startup and dispose the pool on shutdown.

    Table creation and seeding are both opt-in so production, where the schema
    is owned by migrations, does neither.
    """
    if settings.db_create_tables:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables verified")

    if settings.seed_sample_data:
        with SessionLocal() as db:
            seed_fire_stations(db)

    yield

    engine.dispose()


def create_app() -> FastAPI:
    """Build the application.

    Written as a factory so tests can construct an isolated instance rather
    than importing shared global state.
    """
    app = FastAPI(
        title="FireRoute API",
        description=(
            "Finds the best fire station for an incident - open, with a truck "
            "free, and quickest to reach - and the road route between them."
        ),
        version=settings.app_version,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # Added before CORS, which makes it the inner of the two: an unhandled
    # exception is turned into the standard error body here, then travels back
    # out through CORS and picks up the headers a browser needs to read it.
    app.add_middleware(InternalErrorMiddleware)

    # Allowed origins come from configuration so dev, staging and production can
    # differ without a code change.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_origin_regex=settings.allowed_origin_regex,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["Authorization"],
        max_age=3600,
    )

    register_exception_handlers(app)
    app.include_router(v1_router, prefix=settings.api_prefix)

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.server_host,
        port=settings.server_port,
        reload=not settings.is_production,
    )
