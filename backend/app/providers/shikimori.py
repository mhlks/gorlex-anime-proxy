from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

import httpx

from app.config import AppSettings
from app.providers.base import BaseProvider, RawAnimeHit

logger = logging.getLogger(__name__)

_BB_TAG_RE = re.compile(r"\[/?[^\]]+\]")


def _clean_description(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    return _BB_TAG_RE.sub("", text).strip()


class ShikimoriProvider(BaseProvider):
    """Shikimori metadata provider (RU titles, posters, episode counts, ratings)."""

    provider_id = "shikimori"
    is_metadata_only = True

    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        cfg = settings.providers.get(self.provider_id)
        self.display_name = cfg.display_name if cfg else "Shikimori (Metadata)"
        self.base_url = (cfg.base_url if cfg else "https://shikimori.one/api").rstrip("/")
        self.probe_url = cfg.cdn_probe_url if cfg else "https://shikimori.one/favicon.ico"
        self.enabled = cfg.enabled if cfg else True
        self.user_agent = settings.shikimori_user_agent
        self.token = settings.shikimori_token

    def is_configured(self) -> bool:
        return self.enabled

    def get_probe_url(self) -> str:
        return self.probe_url

    def _headers(self) -> Dict[str, str]:
        headers = {"User-Agent": self.user_agent}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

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
        if not self.enabled or genre_ids or genre_names:
            return []
        q = query.strip()
        if not q or q.lower() in {"popular", "featured", "top"}:
            params: Dict[str, Any] = {"limit": limit, "page": page, "order": "popularity"}
        else:
            if page > 1:
                return []
            params = {"search": q, "limit": limit, "order": "popularity"}

        url = f"{self.base_url}/animes"
        try:
            resp = await client.get(
                url,
                params=params,
                headers=self._headers(),
                timeout=3.5,
            )
            resp.raise_for_status()
            items = resp.json()
        except Exception as exc:
            logger.warning("Shikimori search failed for %r: %s", query, exc)
            return []

        if not isinstance(items, list):
            return []

        hits: List[RawAnimeHit] = []
        for item in items[:limit]:
            sid = str(item.get("id") or "")
            if not sid:
                continue
            image = item.get("image") or {}
            poster_path = image.get("original") or image.get("preview")
            poster_url = (
                f"https://shikimori.one{poster_path}"
                if poster_path and poster_path.startswith("/")
                else poster_path
            )
            aired = item.get("aired_on") or ""
            year = int(aired[:4]) if len(aired) >= 4 and aired[:4].isdigit() else None
            score_raw = item.get("score")
            rating = float(score_raw) if score_raw and str(score_raw) != "0.0" else None

            hits.append(
                RawAnimeHit(
                    provider_id=self.provider_id,
                    external_id=sid,
                    title=item.get("russian") or item.get("name") or f"Anime #{sid}",
                    title_orig=item.get("name"),
                    title_en=item.get("name"),
                    year=year,
                    kind=item.get("kind"),
                    status=item.get("status"),
                    rating=rating,
                    total_episodes=item.get("episodes") or item.get("episodes_aired") or None,
                    poster_url=poster_url,
                    shikimori_id=sid,
                    mal_id=sid,
                )
            )
        return hits

    async def get_by_id(
        self, external_id: str, client: httpx.AsyncClient
    ) -> Optional[RawAnimeHit]:
        if not self.enabled:
            return None
        try:
            resp = await client.get(
                f"{self.base_url}/animes/{external_id}",
                headers=self._headers(),
                timeout=4.5,
            )
            resp.raise_for_status()
            item: Dict[str, Any] = resp.json()
        except Exception as exc:
            logger.warning("Shikimori detail failed (%s): %s", external_id, exc)
            return None

        image = item.get("image") or {}
        poster_path = image.get("original") or image.get("preview")
        poster_url = (
            f"https://shikimori.one{poster_path}"
            if poster_path and poster_path.startswith("/")
            else poster_path
        )
        genres = [
            g.get("russian") or g.get("name")
            for g in (item.get("genres") or [])
            if isinstance(g, dict) and (g.get("russian") or g.get("name"))
        ]
        aired = item.get("aired_on") or ""
        year = int(aired[:4]) if len(aired) >= 4 and aired[:4].isdigit() else None
        score_raw = item.get("score")

        return RawAnimeHit(
            provider_id=self.provider_id,
            external_id=str(item.get("id") or external_id),
            title=item.get("russian") or item.get("name") or f"Anime #{external_id}",
            title_orig=item.get("name"),
            title_en=item.get("name"),
            year=year,
            kind=item.get("kind"),
            status=item.get("status"),
            rating=float(score_raw) if score_raw and str(score_raw) != "0.0" else None,
            total_episodes=item.get("episodes") or item.get("episodes_aired") or None,
            poster_url=poster_url,
            description=_clean_description(item.get("description")),
            genres=genres,
            shikimori_id=str(item.get("id") or external_id),
            mal_id=str(item.get("id") or external_id),
        )

    async def fetch_related(
        self, shiki_id: str, client: httpx.AsyncClient
    ) -> List[Dict[str, Any]]:
        if not self.enabled or not shiki_id:
            return []
        try:
            resp = await client.get(
                f"{self.base_url}/animes/{shiki_id}/related",
                headers=self._headers(),
                timeout=4.0,
            )
            resp.raise_for_status()
            rows = resp.json()
        except Exception as exc:
            logger.debug("Shikimori related failed (%s): %s", shiki_id, exc)
            return []

        if not isinstance(rows, list):
            return []

        results: List[Dict[str, Any]] = []
        for item in rows:
            anime = item.get("anime") if isinstance(item, dict) else None
            if not isinstance(anime, dict) or not anime.get("id"):
                continue
            sid = str(anime["id"])
            aired = anime.get("aired_on") or ""
            year = int(aired[:4]) if len(aired) >= 4 and aired[:4].isdigit() else None
            month = int(aired[5:7]) if len(aired) >= 7 and aired[5:7].isdigit() else 0
            results.append(
                {
                    "anime_id": f"shiki:{sid}",
                    "shiki_id": sid,
                    "title": (anime.get("russian") or anime.get("name") or f"Anime #{sid}").strip(),
                    "title_en": anime.get("name"),
                    "year": year,
                    "month": month,
                    "aired_on": aired or None,
                    "kind": anime.get("kind"),
                    "relation": item.get("relation_russian") or item.get("relation"),
                    "status_alias": anime.get("status"),
                }
            )
        return results
