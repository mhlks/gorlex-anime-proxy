from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Request

from app.schemas import (
    AnimeDetail,
    BrandingResponse,
    GenresResponse,
    PingResponse,
    SearchResponse,
    SelectBestRequest,
    SelectBestResponse,
)
from app.services.selector import rank_offers

router = APIRouter(prefix="/api", tags=["anime-proxy"])


@router.get("/health")
async def health(request: Request) -> dict:
    settings = request.app.state.settings
    return {
        "status": "ok",
        "app": settings.branding.name,
        "env": settings.app_env,
        "providers_configured": sum(
            1 for p in request.app.state.aggregator.providers if p.is_configured()
        ),
    }


@router.get("/branding", response_model=BrandingResponse)
async def get_branding(request: Request) -> BrandingResponse:
    settings = request.app.state.settings
    return BrandingResponse(
        branding=settings.branding,
        theme=settings.theme,
        seasonal=settings.seasonal,
    )


@router.get("/ping", response_model=PingResponse)
async def ping_providers(
    request: Request,
    force: bool = Query(default=False, description="Bypass 30s ping cache"),
) -> PingResponse:
    return await request.app.state.ping_service.check_all(
        request.app.state.http_client, force=force
    )


@router.get("/genres", response_model=GenresResponse)
async def list_genres(request: Request) -> GenresResponse:
    return await request.app.state.aggregator.get_genres(
        request.app.state.http_client
    )


@router.get("/search", response_model=SearchResponse)
async def search_anime(
    request: Request,
    q: str = Query(default="", max_length=120, description="Search query"),
    genre: Optional[str] = Query(
        default=None,
        max_length=240,
        description="Comma-separated genre slugs, ids, or titles",
    ),
    genre_mode: Literal["all", "any"] = Query(
        default="all",
        description="'all' requires all selected genres; 'any' matches any selected genre",
    ),
    page: int = Query(default=1, ge=1, le=100),
    limit: int = Query(default=12, ge=1, le=30),
) -> SearchResponse:
    query = q.strip() or "popular"
    return await request.app.state.aggregator.search(
        query,
        request.app.state.http_client,
        limit=limit,
        page=page,
        genre=genre,
        genre_mode=genre_mode,
    )


@router.get("/anime/{anime_id}", response_model=AnimeDetail)
async def get_anime_detail(anime_id: str, request: Request) -> AnimeDetail:
    detail = await request.app.state.aggregator.get_detail(
        anime_id, request.app.state.http_client
    )
    if not detail:
        raise HTTPException(status_code=404, detail=f"Anime '{anime_id}' not found")
    return detail


@router.post("/select-best", response_model=SelectBestResponse)
async def select_best_stream(
    payload: SelectBestRequest, request: Request
) -> SelectBestResponse:
    detail = await request.app.state.aggregator.get_detail(
        payload.anime_id, request.app.state.http_client
    )
    if not detail:
        raise HTTPException(
            status_code=404, detail=f"Anime '{payload.anime_id}' not found"
        )

    settings = request.app.state.settings
    return rank_offers(
        anime_id=detail.id,
        offers=detail.offers,
        ranking=settings.ranking,
        client_pings=payload.client_pings,
        preferred_voice=payload.preferred_voice,
        min_quality=payload.min_quality,
        target_episode=payload.target_episode,
    )
