from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx

from app.config import AppSettings
from app.providers.base import BaseProvider, RawAnimeHit
from app.schemas import EpisodeStream, QualityOption, StreamOffer, VoiceVariant

logger = logging.getLogger(__name__)


def _abs_url(base_origin: str, path: Optional[str]) -> Optional[str]:
    if not path:
        return None
    if path.startswith("http://") or path.startswith("https://"):
        return path
    if path.startswith("//"):
        return f"https:{path}"
    return f"{base_origin.rstrip('/')}/{path.lstrip('/')}"


class AniLibertyProvider(BaseProvider):
    """AniLiberty (formerly AniLibria) v1 REST adapter with direct HLS .m3u8 streams."""

    provider_id = "aniliberty"

    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        cfg = settings.providers.get(self.provider_id)
        self.display_name = cfg.display_name if cfg else "AniLiberty (AniLibria)"
        self.base_url = (
            cfg.base_url if cfg else "https://aniliberty.top/api/v1"
        ).rstrip("/")
        self.probe_url = (
            cfg.cdn_probe_url if cfg else "https://aniliberty.top/favicon.ico"
        )
        self.enabled = cfg.enabled if cfg else True

    def is_configured(self) -> bool:
        return self.enabled

    def get_probe_url(self) -> str:
        return self.probe_url

    def _origin(self) -> str:
        parsed = urlparse(self.base_url)
        return f"{parsed.scheme}://{parsed.netloc}"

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
        if not self.enabled:
            return []

        q = query.strip()
        is_browse = not q or q.lower() in {"popular", "featured", "top"}

        if not is_browse and page > 1:
            return []

        if is_browse and not genre_names:
            url = f"{self.base_url}/anime/catalog/releases"
            params: Dict[str, Any] = {"limit": limit, "page": page}
        elif is_browse and genre_names:
            if page > 1:
                return []
            url = f"{self.base_url}/app/search/releases"
            params = {"query": genre_names[0]}
        else:
            url = f"{self.base_url}/app/search/releases"
            params = {"query": q}

        try:
            resp = await client.get(
                url,
                params=params,
                headers={"User-Agent": "Mozilla/5.0 GorlexAnimeProxy/1.0"},
                timeout=8.0,
            )
            resp.raise_for_status()
            payload = resp.json()
        except Exception as exc:
            logger.warning("AniLiberty search failed for %r: %s", query, exc)
            return []

        items = payload if isinstance(payload, list) else payload.get("data", [])
        hits: List[RawAnimeHit] = []
        for item in items[:limit]:
            hit = self._parse_v1_release(item)
            if hit:
                hits.append(hit)
        return hits

    async def get_by_id(
        self, external_id: str, client: httpx.AsyncClient
    ) -> Optional[RawAnimeHit]:
        if not self.enabled:
            return None
        url = f"{self.base_url}/anime/releases/{external_id}"
        try:
            resp = await client.get(
                url,
                headers={"User-Agent": "Mozilla/5.0 GorlexAnimeProxy/1.0"},
                timeout=8.0,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            logger.warning("AniLiberty detail fetch failed (%s): %s", external_id, exc)
            return None

        return self._parse_v1_release(data)

    async def fetch_franchise(
        self, release_id: str, client: httpx.AsyncClient
    ) -> List[Dict[str, Any]]:
        if not self.enabled or not release_id:
            return []
        url = f"{self.base_url}/anime/franchises/release/{release_id}"
        try:
            resp = await client.get(
                url,
                headers={"User-Agent": "Mozilla/5.0 GorlexAnimeProxy/1.0"},
                timeout=6.0,
            )
            resp.raise_for_status()
            payload = resp.json()
        except Exception as exc:
            logger.debug("AniLiberty franchise fetch failed (%s): %s", release_id, exc)
            return []

        if not isinstance(payload, list) or not payload:
            return []

        _SEASON_ORDER = {"winter": 1, "spring": 2, "summer": 3, "autumn": 4}
        releases = payload[0].get("franchise_releases") or []
        results: List[Dict[str, Any]] = []
        for idx, item in enumerate(
            sorted(releases, key=lambda x: int(x.get("sort_order") or 0)), start=1
        ):
            rel = item.get("release") or {}
            rid = str(rel.get("id") or "")
            if not rid:
                continue
            name_obj = rel.get("name") or {}
            shiki = rel.get("shikimori") or {}
            shiki_id = str(shiki["id"]) if isinstance(shiki, dict) and shiki.get("id") else None
            type_obj = rel.get("type") or {}
            kind = type_obj.get("value") if isinstance(type_obj, dict) else None
            season_obj = rel.get("season") or {}
            season_val = (
                str(season_obj.get("value") or "").lower()
                if isinstance(season_obj, dict)
                else ""
            )
            results.append(
                {
                    "anime_id": f"shiki:{shiki_id}" if shiki_id else f"aniliberty:{rid}",
                    "al_id": rid,
                    "shiki_id": shiki_id,
                    "season_number": idx,
                    "sort_order": int(item.get("sort_order") or idx),
                    "season_order": _SEASON_ORDER.get(season_val, 5),
                    "title": (name_obj.get("main") or name_obj.get("english") or f"Season {idx}").strip(),
                    "title_en": name_obj.get("english"),
                    "title_orig": name_obj.get("alternative") or name_obj.get("english"),
                    "year": rel.get("year"),
                    "kind": str(kind) if kind else None,
                    "episodes_total": rel.get("episodes_total"),
                }
            )
        return results

    def _parse_v1_release(self, item: Dict[str, Any]) -> Optional[RawAnimeHit]:
        if not isinstance(item, dict):
            return None

        origin = self._origin()
        rid = str(item.get("id") or item.get("alias") or "")
        if not rid:
            return None

        name_obj = item.get("name") or {}
        if isinstance(name_obj, str):
            title_main = name_obj
            title_en = None
            title_orig = None
        else:
            title_main = (
                name_obj.get("main")
                or name_obj.get("english")
                or name_obj.get("alternative")
                or f"Release #{rid}"
            )
            title_en = name_obj.get("english")
            title_orig = name_obj.get("alternative") or name_obj.get("english")

        poster_obj = item.get("poster") or {}
        poster_path = (
            (poster_obj.get("optimized") or {}).get("src")
            or poster_obj.get("src")
            or poster_obj.get("thumbnail")
        )
        poster_url = _abs_url(origin, poster_path)

        genres_raw = item.get("genres") or []
        genres = [
            g.get("name") if isinstance(g, dict) else str(g)
            for g in genres_raw
            if g
        ]

        shiki_obj = item.get("shikimori") or {}
        mal_obj = item.get("mal") or {}
        shiki_id = str(shiki_obj["id"]) if isinstance(shiki_obj, dict) and shiki_obj.get("id") else None
        mal_id = str(mal_obj["id"]) if isinstance(mal_obj, dict) and mal_obj.get("id") else None

        rating_val = None
        if isinstance(mal_obj, dict) and mal_obj.get("rating"):
            rating_val = float(mal_obj["rating"])
        elif isinstance(shiki_obj, dict) and shiki_obj.get("rating"):
            rating_val = float(shiki_obj["rating"])

        episodes_raw = item.get("episodes") or []
        parsed_episodes: List[EpisodeStream] = []
        available_eps: List[int] = []
        qualities_found: set[str] = set()
        max_q = 720
        cdn_probe = self.probe_url

        for idx, ep in enumerate(episodes_raw, start=1):
            if not isinstance(ep, dict):
                continue
            ep_num = int(ep.get("ordinal") or ep.get("episode") or idx)
            q_list: List[QualityOption] = []

            hls_dict = ep.get("hls") if isinstance(ep.get("hls"), dict) else {}
            candidates = [
                ("1080p", 1080, ep.get("hls_1080") or hls_dict.get("fhd") or hls_dict.get("1080")),
                ("720p", 720, ep.get("hls_720") or hls_dict.get("hd") or hls_dict.get("720")),
                ("480p", 480, ep.get("hls_480") or hls_dict.get("sd") or hls_dict.get("480")),
            ]
            for label, res, raw_u in candidates:
                full_u = _abs_url(origin, raw_u)
                if full_u:
                    q_list.append(QualityOption(label=label, resolution=res, url=full_u))
                    qualities_found.add(label)
                    if res > max_q:
                        max_q = res

            if not q_list:
                continue

            if cdn_probe == self.probe_url:
                p = urlparse(q_list[0].url)
                if p.netloc:
                    cdn_probe = f"{p.scheme}://{p.netloc}/favicon.ico"

            opening = ep.get("opening") or {}
            ending = ep.get("ending") or {}
            skip_op = (
                [int(opening["start"]), int(opening["stop"])]
                if isinstance(opening, dict) and opening.get("start") is not None and opening.get("stop") is not None
                else None
            )
            skip_ed = (
                [int(ending["start"]), int(ending["stop"])]
                if isinstance(ending, dict) and ending.get("start") is not None and ending.get("stop") is not None
                else None
            )

            available_eps.append(ep_num)
            parsed_episodes.append(
                EpisodeStream(
                    episode_number=ep_num,
                    title=ep.get("name") or f"Серия {ep_num}",
                    stream_type="hls",
                    qualities=q_list,
                    default_url=q_list[0].url,
                    skip_opening=skip_op,
                    skip_ending=skip_ed,
                )
            )

        voice_name = "AniLiberty"
        ep_total = item.get("episodes_total") or len(parsed_episodes) or None
        offers: List[StreamOffer] = []
        if parsed_episodes or ep_total or rid:
            sorted_quals = sorted(
                qualities_found or {"1080p", "720p", "480p"},
                key=lambda q: int(q.rstrip("p")) if q.rstrip("p").isdigit() else 0,
                reverse=True,
            )
            offers.append(
                StreamOffer(
                    offer_id=f"aniliberty:{rid}",
                    provider_id=self.provider_id,
                    provider_name=self.display_name,
                    provider_url=f"{origin}/anime/releases/release/{item.get('alias') or rid}",
                    stream_type="hls",
                    direct_to_origin=True,
                    ping_probe_url=cdn_probe,
                    server_status="online",
                    episodes_count=len(parsed_episodes) or int(ep_total or 0),
                    available_episodes=sorted(available_eps),
                    voices=[
                        VoiceVariant(
                            id="aniliberty",
                            name=voice_name,
                            language="ru",
                            type="voice",
                        )
                    ],
                    selected_voice=voice_name,
                    qualities=sorted_quals,
                    max_quality=max_q if qualities_found else 1080,
                    episodes_by_voice={voice_name: parsed_episodes} if parsed_episodes else {},
                )
            )

        kind_val = item.get("type")
        if isinstance(kind_val, dict):
            kind_val = kind_val.get("value") or kind_val.get("description")

        return RawAnimeHit(
            provider_id=self.provider_id,
            external_id=rid,
            title=title_main,
            title_orig=title_orig,
            title_en=title_en,
            year=item.get("year"),
            kind=str(kind_val) if kind_val else None,
            status="Онгоинг" if item.get("is_ongoing") else "Вышел",
            rating=rating_val,
            total_episodes=int(ep_total) if ep_total else None,
            poster_url=poster_url,
            description=item.get("description"),
            genres=genres,
            shikimori_id=shiki_id,
            mal_id=mal_id,
            offers=offers,
        )
