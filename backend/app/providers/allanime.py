from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

import httpx

from app.config import AppSettings
from app.providers.base import BaseProvider, RawAnimeHit
from app.schemas import EpisodeStream, QualityOption, StreamOffer, VoiceVariant

logger = logging.getLogger(__name__)

_SEARCH_GQL = """
query ($search: SearchInput, $limit: Int, $page: Int, $translationType: VaildTranslationTypeEnumType, $countryOrigin: VaildCountryOriginEnumType) {
  shows(search: $search, limit: $limit, page: $page, translationType: $translationType, countryOrigin: $countryOrigin) {
    edges {
      _id
      name
      englishName
      nativeName
      thumbnail
      score
      status
      type
      availableEpisodes
      episodeDuration
      airedStart
    }
  }
}
"""


class AllAnimeProvider(BaseProvider):
    """International EN Sub/Dub provider via AllAnime GraphQL API."""

    provider_id = "allanime"

    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        cfg = settings.providers.get(self.provider_id)
        self.display_name = cfg.display_name if cfg else "AllAnime (EN)"
        self.base_url = (
            cfg.base_url if cfg else "https://api.allanime.day/api"
        ).rstrip("/")
        self.probe_url = cfg.cdn_probe_url if cfg else "https://allanime.day/favicon.ico"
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
        if not self.enabled or not query.strip() or genre_ids or genre_names:
            return []

        variables = {
            "search": {"allowAdult": False, "allowUnknown": False, "query": query},
            "limit": limit,
            "page": page,
            "translationType": "sub",
            "countryOrigin": "ALL",
        }
        try:
            resp = await client.get(
                self.base_url,
                params={"query": _SEARCH_GQL, "variables": json.dumps(variables)},
                headers={
                    "Referer": "https://allanime.to",
                    "User-Agent": "Mozilla/5.0 GorlexAnimeProxy/1.0",
                },
                timeout=2.5,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("AllAnime search failed for %r: %s", query, exc)
            return []

        edges = ((data.get("data") or {}).get("shows") or {}).get("edges") or []
        hits: List[RawAnimeHit] = []
        for edge in edges[:limit]:
            hit = self._parse_edge(edge)
            if hit:
                hits.append(hit)
        return hits

    def _parse_edge(self, edge: Dict[str, Any]) -> Optional[RawAnimeHit]:
        sid = str(edge.get("_id") or "")
        if not sid:
            return None

        title = edge.get("englishName") or edge.get("name") or f"Show {sid}"
        avail = edge.get("availableEpisodes") or {}
        sub_count = int(avail.get("sub") or 0)
        dub_count = int(avail.get("dub") or 0)

        voices: List[VoiceVariant] = []
        episodes_by_voice: Dict[str, List[EpisodeStream]] = {}

        if sub_count > 0:
            v_name = "Subtitles (EN)"
            voices.append(VoiceVariant(id="sub", name=v_name, language="en", type="subtitles"))
            episodes_by_voice[v_name] = [
                EpisodeStream(
                    episode_number=ep,
                    title=f"Episode {ep}",
                    stream_type="iframe",
                    qualities=[
                        QualityOption(
                            label="1080p",
                            resolution=1080,
                            url=f"https://allanime.to/watch/{sid}/episode-{ep}-sub",
                        )
                    ],
                    default_url=f"https://allanime.to/watch/{sid}/episode-{ep}-sub",
                    iframe_url=f"https://allanime.to/watch/{sid}/episode-{ep}-sub",
                )
                for ep in range(1, min(sub_count, 50) + 1)
            ]

        if dub_count > 0:
            v_name = "English Dub"
            voices.append(VoiceVariant(id="dub", name=v_name, language="en", type="voice"))
            episodes_by_voice[v_name] = [
                EpisodeStream(
                    episode_number=ep,
                    title=f"Episode {ep}",
                    stream_type="iframe",
                    qualities=[
                        QualityOption(
                            label="1080p",
                            resolution=1080,
                            url=f"https://allanime.to/watch/{sid}/episode-{ep}-dub",
                        )
                    ],
                    default_url=f"https://allanime.to/watch/{sid}/episode-{ep}-dub",
                    iframe_url=f"https://allanime.to/watch/{sid}/episode-{ep}-dub",
                )
                for ep in range(1, min(dub_count, 50) + 1)
            ]

        max_eps = max(sub_count, dub_count)
        offers: List[StreamOffer] = []
        if voices:
            offers.append(
                StreamOffer(
                    offer_id=f"allanime:{sid}",
                    provider_id=self.provider_id,
                    provider_name=self.display_name,
                    provider_url=f"https://allanime.to/anime/{sid}",
                    stream_type="iframe",
                    direct_to_origin=True,
                    ping_probe_url=self.probe_url,
                    server_status="online",
                    episodes_count=max_eps,
                    available_episodes=list(range(1, max_eps + 1)),
                    voices=voices,
                    selected_voice=voices[0].name,
                    qualities=["1080p", "720p"],
                    max_quality=1080,
                    episodes_by_voice=episodes_by_voice,
                )
            )

        aired = edge.get("airedStart") or {}
        year = aired.get("year") if isinstance(aired, dict) else None

        return RawAnimeHit(
            provider_id=self.provider_id,
            external_id=sid,
            title=title,
            title_orig=edge.get("nativeName") or edge.get("name"),
            title_en=edge.get("englishName"),
            year=int(year) if year else None,
            kind=edge.get("type"),
            status=edge.get("status"),
            rating=float(edge["score"]) if edge.get("score") else None,
            total_episodes=max_eps or None,
            poster_url=edge.get("thumbnail"),
            offers=offers,
        )
