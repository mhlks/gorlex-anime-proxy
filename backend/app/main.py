from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.config import PROJECT_ROOT, get_settings
from app.services.aggregator import AnimeAggregator
from app.services.ping import PingService


def _configure_logging(level_name: str) -> None:
    level = getattr(logging, level_name.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
        force=True,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    _configure_logging(settings.log_level)
    logger = logging.getLogger("gorlex.app")

    http_client = httpx.AsyncClient(
        limits=httpx.Limits(max_keepalive_connections=20, max_connections=50),
        follow_redirects=True,
    )
    ping_service = PingService(settings)
    aggregator = AnimeAggregator(settings, ping_service)

    app.state.settings = settings
    app.state.http_client = http_client
    app.state.ping_service = ping_service
    app.state.aggregator = aggregator

    logger.info(
        "Started %s (%s) | providers=%d | demo=%s",
        settings.branding.name,
        settings.app_env,
        len(aggregator.providers),
        settings.enable_demo_provider,
    )
    try:
        yield
    finally:
        await http_client.aclose()
        logger.info("Shutdown complete.")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=f"{settings.branding.name} API",
        description=settings.branding.tagline,
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials="*" not in settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        ms = round((time.perf_counter() - start) * 1000.0, 1)
        logging.getLogger("gorlex.http").info(
            "%s %s -> %d (%.1f ms)",
            request.method,
            request.url.path,
            response.status_code,
            ms,
        )
        return response

    app.include_router(api_router)

    # Optional static serving if built frontend exists alongside backend
    dist_dir = Path(PROJECT_ROOT / "frontend" / "dist")
    if dist_dir.exists() and (dist_dir / "index.html").is_file():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa_fallback(full_path: str):
            candidate = dist_dir / full_path
            if full_path and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()
