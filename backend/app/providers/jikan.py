from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import httpx

from app.config import AppSettings
from app.providers.base import BaseProvider, RawAnimeHit

logger = logging.getLogger(__name__)


class JikanProvider(BaseProvider):
    """Jikan v4 (MyAnimeList) metadata enrichment provider."""

    provider_id = "jikan"
    is_metadata_only = True

    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        cfg = settings.providers.get(self.provider_id)
        self.display_name = cfg.display_name if cfg else "Jikan / MAL (Metadata)"
        self.base_url = (cfg.base_url if cfg else "https://api.jikan.moe/v4").rstrip("/")
        self.probe_url = cfg.cdn_probe_url if cfg else "https://api.jikan.moe/v4"
        self.enabled = cfg.enabled if cfg else True

    def is_configured(self) -> bool:
        return self.enabled

    def get_probe_url(self) -> str:
        return self.probe_url

    async def search(
        self,
        query: str,
        client: httpx.AsyncClient,
        limit: int = 8,
        page: int = 1,
        genre_ids: Optional[List[int]] = None,
        genre_names: Optional[List[str]] = None,
        genre_mode: str = "all",
    ) -> List[RawAnimeHit]:
        if not self.enabled or not query.strip() or page > 1 or genre_ids or genre_names:
            return []

        try:
            resp = await client.get(
                f"{self.base_url}/anime",
                params={"q": query, "limit": limit, "sfw": "true"},
                timeout=2.5,
            )
            resp.raise_for_status()
            payload = resp.json()
        except Exception as exc:
            logger.warning("Jikan search failed for %r: %s", query, exc)
            return []

        items = payload.get("data") or []
        hits: List[RawAnimeHit] = []
        for item in items[:limit]:
            hit = self._parse_item(item)
            if hit:
                hits.append(hit)
        return hits

    def _parse_item(self, item: Dict[str, Any]) -> Optional[RawAnimeHit]:
        mal_id = str(item.get("mal_id") or "")
        if not mal_id:
            return None

        images = (item.get("images") or {}).get("webp") or (item.get("images") or {}).get("jpg") or {}
        poster_url = images.get("large_image_url") or images.get("image_url")
        genres = [
            g.get("name")
            for g in (item.get("genres") or [])
            if isinstance(g, dict) and g.get("name")
        ]

        return RawAnimeHit(
            provider_id=self.provider_id,
            external_id=mal_id,
            title=item.get("title_english") or item.get("title") or f"MAL #{mal_id}",
            title_orig=item.get("title_japanese") or item.get("title"),
            title_en=item.get("title_english") or item.get("title"),
            year=item.get("year"),
            kind=item.get("type"),
            status=item.get("status"),
            rating=float(item["score"]) if item.get("score") else None,
            total_episodes=item.get("episodes"),
            poster_url=poster_url,
            description=item.get("synopsis"),
            description_en=item.get("synopsis"),
            genres=genres,
            mal_id=mal_id,
        )
