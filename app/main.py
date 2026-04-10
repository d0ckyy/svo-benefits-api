from fastapi import FastAPI
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.cors import setup_cors
from app.api.v1.health import router as health_router
from app.api.v1.benefits import router as benefits_router
from app.api.v1.admin import router as admin_router
from app.api.v1.sanatoriums import router as sanatoriums_router
from app.api.v1.admin_sanatoriums import router as admin_sanatoriums_router


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings)

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    setup_cors(app, settings)

    app.include_router(health_router, tags=["health"])
    app.include_router(benefits_router, prefix="/api/v1", tags=["benefits"])
    app.include_router(sanatoriums_router, prefix="/api/v1", tags=["sanatoriums"])
    app.include_router(admin_router, prefix="/api/v1/admin", tags=["admin"])
    app.include_router(admin_sanatoriums_router, prefix="/api/v1/admin", tags=["admin-sanatoriums"])

    return app


app = create_app()
