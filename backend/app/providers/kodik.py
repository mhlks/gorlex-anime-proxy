from __future__ import annotations

import logging
import re
from collections import defaultdict
from typing import Any, Dict, List, Optional

import httpx

from app.config import AppSettings
from app.providers.base import BaseProvider, RawAnimeHit, normalize_title
from app.schemas import EpisodeStream, QualityOption, StreamOffer, VoiceVariant

logger = logging.getLogger(__name__)


def _extract_resolution(quality_str: Optional[str]) -> int:
    if not quality_str:
        return 720
    m = re.search(r"(\d{3,4})p", quality_str.lower())
    return int(m.group(1)) if m else 720


def _abs_https(link: str) -> str:
    if link.startswith("//"):
        return f"https:{link}"
    if link.startswith("http"):
        return link
    return f"https://{link.lstrip('/')}"


class KodikProvider(BaseProvider):
    """Kodik API adapter (requires KODIK_API_TOKEN in .env)."""

    provider_id = "kodik"

    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        cfg = settings.providers.get(self.provider_id)
        self.display_name = cfg.display_name if cfg else "Kodik"
        self.base_url = (cfg.base_url if cfg else "https://kodik-api.com").rstrip("/")
        self.probe_url = cfg.cdn_probe_url if cfg else "https://kodik.info/favicon.ico"
        self.enabled = cfg.enabled if cfg else True
        self.token = settings.kodik_api_token

    def is_configured(self) -> bool:
        return self.enabled and bool(self.token)

    def get_probe_url(self) -> str:
        return self.probe_url

    async def search(
        self,
        query: str,
        client: httpx.AsyncClient,
        limit: int = 12,
        page: int = 1,
        genre_ids: Optional[List[int]] = None,
        genre_names: Optional[List[str]] = None,
        genre_mode: str = "all",
    ) -> List[RawAnimeHit]:
        if not self.is_configured() or not query.strip() or page > 1 or genre_ids or genre_names:
            return []

        url = f"{self.base_url}/search"
        try:
            resp = await client.get(
                url,
                params={
                    "token": self.token,
                    "title": query,
                    "types": "anime,anime-serial",
                    "with_episodes": "true",
                    "with_material_data": "true",
                    "limit": min(limit * 4, 60),
                },
                timeout=5.0,
            )
            resp.raise_for_status()
            payload = resp.json()
        except Exception as exc:
            logger.warning("Kodik search failed for %r: %s", query, exc)
            return []

        results = payload.get("results") or []
        grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for item in results:
            key = (
                str(item.get("shikimori_id"))
                if item.get("shikimori_id")
                else normalize_title(item.get("title_orig") or item.get("title"))
            )
            if key:
                grouped[key].append(item)

        hits: List[RawAnimeHit] = []
        for group_key, items in list(grouped.items())[:limit]:
            hit = self._build_hit(group_key, items)
            if hit:
                hits.append(hit)
        return hits

    def _build_hit(
        self, group_key: str, items: List[Dict[str, Any]]
    ) -> Optional[RawAnimeHit]:
        primary = items[0]
        mat = primary.get("material_data") or {}
        title = primary.get("title") or mat.get("title") or "Unknown"
        title_orig = primary.get("title_orig") or mat.get("title_en")
        shiki_id = str(primary["shikimori_id"]) if primary.get("shikimori_id") else None

        voices: List[VoiceVariant] = []
        episodes_by_voice: Dict[str, List[EpisodeStream]] = {}
        all_eps: set[int] = set()
        qualities_set: set[str] = set()
        max_res = 720
        seen_voices: set[str] = set()

        for item in items:
            tr = item.get("translation") or {}
            v_name = tr.get("title") or "Неизвестная озвучка"
            if v_name in seen_voices:
                continue
            seen_voices.add(v_name)

            v_type = "subtitles" if tr.get("type") == "subtitles" else "voice"
            voices.append(
                VoiceVariant(
                    id=str(tr.get("id") or v_name),
                    name=v_name,
                    language="ru",
                    type=v_type,
                )
            )

            res = _extract_resolution(item.get("quality"))
            if res > max_res:
                max_res = res
            q_label = f"{res}p"
            qualities_set.add(q_label)

            base_link = _abs_https(item.get("link") or "")
            ep_streams: List[EpisodeStream] = []

            seasons = item.get("seasons") or {}
            if seasons and isinstance(seasons, dict):
                last_season_key = sorted(seasons.keys())[-1]
                eps_map = (seasons[last_season_key] or {}).get("episodes") or {}
                for ep_k, ep_url in sorted(
                    eps_map.items(),
                    key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else 0,
                ):
                    if not str(ep_k).isdigit():
                        continue
                    ep_num = int(ep_k)
                    all_eps.add(ep_num)
                    abs_ep = _abs_https(str(ep_url))
                    ep_streams.append(
                        EpisodeStream(
                            episode_number=ep_num,
                            title=f"Серия {ep_num}",
                            stream_type="iframe",
                            qualities=[
                                QualityOption(label=q_label, resolution=res, url=abs_ep)
                            ],
                            default_url=abs_ep,
                            iframe_url=abs_ep,
                        )
                    )
            else:
                ep_count = int(item.get("episodes_count") or item.get("last_episode") or 1)
                for ep_num in range(1, ep_count + 1):
                    all_eps.add(ep_num)
                    ep_url = f"{base_link}?episode={ep_num}" if base_link else ""
                    ep_streams.append(
                        EpisodeStream(
                            episode_number=ep_num,
                            title=f"Серия {ep_num}",
                            stream_type="iframe",
                            qualities=[
                                QualityOption(label=q_label, resolution=res, url=ep_url)
                            ],
                            default_url=ep_url,
                            iframe_url=ep_url,
                        )
                    )

            episodes_by_voice[v_name] = ep_streams

        if not voices:
            return None

        sorted_quals = sorted(
            qualities_set or {"720p"},
            key=lambda q: int(q.rstrip("p")) if q.rstrip("p").isdigit() else 0,
            reverse=True,
        )
        offer = StreamOffer(
            offer_id=f"kodik:{group_key}",
            provider_id=self.provider_id,
            provider_name=self.display_name,
            provider_url=_abs_https(primary.get("link") or "https://kodik.info"),
            stream_type="iframe",
            direct_to_origin=True,
            ping_probe_url=self.probe_url,
            server_status="online",
            episodes_count=max((len(v) for v in episodes_by_voice.values()), default=0),
            available_episodes=sorted(all_eps),
            voices=voices,
            selected_voice=voices[0].name,
            qualities=sorted_quals,
            max_quality=max_res,
            episodes_by_voice=episodes_by_voice,
        )

        return RawAnimeHit(
            provider_id=self.provider_id,
            external_id=group_key,
            title=title,
            title_orig=title_orig,
            year=primary.get("year") or mat.get("year"),
            kind=mat.get("anime_kind") or primary.get("type"),
            status=mat.get("anime_status"),
            rating=mat.get("shikimori_rating"),
            total_episodes=mat.get("episodes_total") or offer.episodes_count,
            poster_url=mat.get("poster_url"),
            description=mat.get("description"),
            genres=list(mat.get("anime_genres") or []),
            shikimori_id=shiki_id,
            offers=[offer],
        )
