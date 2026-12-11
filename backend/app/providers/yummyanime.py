from __future__ import annotations

import logging
import re
from collections import defaultdict
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx

from app.config import AppSettings
from app.providers.base import BaseProvider, RawAnimeHit
from app.schemas import EpisodeStream, StreamOffer, VoiceVariant

logger = logging.getLogger(__name__)


def _abs_https(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    if url.startswith("//"):
        return f"https:{url}"
    if url.startswith("http://") or url.startswith("https://"):
        return url
    return f"https://{url.lstrip('/')}"


def _clean_dub_name(dub: str) -> str:
    cleaned = dub.strip()
    if cleaned.lower().startswith("озвучка "):
        cleaned = cleaned[8:].strip()
    return cleaned or "Озвучка"


class YummyAnimeProvider(BaseProvider):
    """YummyAnime (api.yani.tv) public RU aggregator with multi-player & multi-dub support."""

    provider_id = "yummyanime"

    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        cfg = settings.providers.get(self.provider_id)
        self.display_name = cfg.display_name if cfg else "YummyAnime (Мультиплеер)"
        self.base_url = (cfg.base_url if cfg else "https://api.yani.tv").rstrip("/")
        self.probe_url = (
            cfg.cdn_probe_url if cfg else "https://api.yani.tv/anime?limit=1"
        )
        self.enabled = cfg.enabled if cfg else True

    def is_configured(self) -> bool:
        return self.enabled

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
        if not self.enabled:
            return []

        q = query.strip()
        is_browse = not q or q.lower() in {"popular", "featured", "top"}
        fetch_limit = min(limit * 3, 36) if (genre_ids and len(genre_ids) > 1 and genre_mode == "all") else limit
        offset = max(page - 1, 0) * fetch_limit
        params: Dict[str, Any] = {"limit": fetch_limit, "offset": offset}

        if genre_ids:
            params["genres"] = ",".join(str(gid) for gid in genre_ids)
        if not is_browse:
            params["q"] = q
        elif not genre_ids:
            params["sort"] = "top"

        try:
            resp = await client.get(
                f"{self.base_url}/anime",
                params=params,
                headers={"User-Agent": "Mozilla/5.0 GorlexAnimeProxy/1.0"},
                timeout=8.0,
            )
            resp.raise_for_status()
            payload = resp.json()
        except Exception as exc:
            logger.warning("YummyAnime search failed for %r: %s", query, exc)
            return []

        items = payload.get("response") or []
        hits: List[RawAnimeHit] = []
        for item in items[:fetch_limit]:
            hit = self._parse_summary(item)
            if hit:
                hits.append(hit)
        return hits

    async def fetch_genres(self, client: httpx.AsyncClient) -> Optional[Dict[str, Any]]:
        if not self.enabled:
            return None
        try:
            resp = await client.get(
                f"{self.base_url}/anime/genres",
                headers={"User-Agent": "Mozilla/5.0 GorlexAnimeProxy/1.0"},
                timeout=6.0,
            )
            resp.raise_for_status()
            return resp.json().get("response")
        except Exception as exc:
            logger.warning("YummyAnime genres fetch failed: %s", exc)
            return None

    async def get_by_id(
        self, external_id: str, client: httpx.AsyncClient
    ) -> Optional[RawAnimeHit]:
        if not self.enabled:
            return None
        try:
            resp = await client.get(
                f"{self.base_url}/anime/{external_id}",
                headers={"User-Agent": "Mozilla/5.0 GorlexAnimeProxy/1.0"},
                timeout=8.0,
            )
            resp.raise_for_status()
            data = resp.json().get("response") or {}
        except Exception as exc:
            logger.warning("YummyAnime detail failed (%s): %s", external_id, exc)
            return None

        hit = self._parse_summary(data)
        if not hit:
            return None
        hit.offers = await self.fetch_player_offers(str(data.get("anime_id") or external_id), client)
        return hit

    async def fetch_viewing_order(
        self, anime_id: str, client: httpx.AsyncClient
    ) -> List[Dict[str, Any]]:
        if not self.enabled or not anime_id:
            return []
        try:
            resp = await client.get(
                f"{self.base_url}/anime/{anime_id}",
                headers={"User-Agent": "Mozilla/5.0 GorlexAnimeProxy/1.0"},
                timeout=6.0,
            )
            resp.raise_for_status()
            data = resp.json().get("response") or {}
        except Exception as exc:
            logger.debug("YummyAnime viewing_order fetch failed (%s): %s", anime_id, exc)
            return []

        vo_list = data.get("viewing_order") or []
        results: List[Dict[str, Any]] = []
        for idx, vo in enumerate(vo_list, start=1):
            vid = str(vo.get("anime_id") or "")
            if not vid:
                continue
            type_obj = vo.get("type") or {}
            kind = type_obj.get("shortname") or type_obj.get("name") if isinstance(type_obj, dict) else None
            rel_data = vo.get("data") or {}
            rel_text = rel_data.get("text") if isinstance(rel_data, dict) else None
            vo_index = rel_data.get("index") if isinstance(rel_data, dict) else None
            status_obj = vo.get("anime_status") or {}
            status_alias = status_obj.get("alias") if isinstance(status_obj, dict) else None
            raw_year = vo.get("year")
            year_int = int(raw_year) if raw_year and int(raw_year) > 0 else None
            results.append(
                {
                    "anime_id": f"yummyanime:{vid}",
                    "ya_id": vid,
                    "season_number": idx,
                    "vo_index": int(vo_index) if vo_index is not None else idx - 1,
                    "title": str(vo.get("title") or f"Part {idx}").strip(),
                    "year": year_int,
                    "kind": str(kind) if kind else None,
                    "relation": str(rel_text) if rel_text else None,
                    "status_alias": str(status_alias) if status_alias else None,
                }
            )
        return results

    async def fetch_player_offers(
        self, anime_id: str, client: httpx.AsyncClient
    ) -> List[StreamOffer]:
        if not self.enabled or not anime_id:
            return []

        try:
            resp = await client.get(
                f"{self.base_url}/anime/{anime_id}/videos",
                headers={"User-Agent": "Mozilla/5.0 GorlexAnimeProxy/1.0"},
                timeout=9.0,
            )
            resp.raise_for_status()
            videos = resp.json().get("response") or []
        except Exception as exc:
            logger.warning("YummyAnime videos fetch failed (%s): %s", anime_id, exc)
            return []

        if not isinstance(videos, list) or not videos:
            return []

        # Group by player name (e.g. "Плеер Aksor", "Плеер Kodik", "Плеер Alloha", etc.)
        by_player: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for v in videos:
            if not isinstance(v, dict) or not v.get("iframe_url"):
                continue
            pdata = v.get("data") or {}
            player_name = str(pdata.get("player") or "Плеер YummyAnime").strip()
            by_player[player_name].append(v)

        offers: List[StreamOffer] = []
        for idx, (player_name, entries) in enumerate(by_player.items()):
            voices_map: Dict[str, List[EpisodeStream]] = defaultdict(list)
            voice_objs: List[VoiceVariant] = []
            seen_voices: set[str] = set()
            all_ep_nums: set[int] = set()
            sample_iframe = ""

            for v in entries:
                pdata = v.get("data") or {}
                raw_dub = str(pdata.get("dubbing") or "Русская озвучка")
                voice_name = _clean_dub_name(raw_dub)
                iframe_url = _abs_https(str(v.get("iframe_url") or "")) or ""
                if not iframe_url:
                    continue
                if not sample_iframe:
                    sample_iframe = iframe_url

                if voice_name not in seen_voices:
                    seen_voices.add(voice_name)
                    is_sub = "субтитр" in raw_dub.lower() or "sub" in raw_dub.lower()
                    voice_objs.append(
                        VoiceVariant(
                            id=f"ya-{idx}-{len(voice_objs)}",
                            name=voice_name,
                            language="ru",
                            type="subtitles" if is_sub else "voice",
                        )
                    )

                num_str = str(v.get("number") or "1").strip()
                ep_num = int(num_str) if num_str.isdigit() else len(voices_map[voice_name]) + 1
                all_ep_nums.add(ep_num)

                # Avoid duplicate episode numbers for the same voice+player
                if any(e.episode_number == ep_num for e in voices_map[voice_name]):
                    continue

                voices_map[voice_name].append(
                    EpisodeStream(
                        episode_number=ep_num,
                        title=f"Серия {ep_num}",
                        stream_type="iframe",
                        qualities=[],
                        default_url=iframe_url,
                        iframe_url=iframe_url,
                    )
                )

            if not voice_objs:
                continue

            for v_key in voices_map:
                voices_map[v_key].sort(key=lambda e: e.episode_number)

            parsed_host = urlparse(sample_iframe)
            probe_url = (
                f"{parsed_host.scheme}://{parsed_host.netloc}/favicon.ico"
                if parsed_host.netloc
                else self.probe_url
            )
            max_eps = max((len(eps) for eps in voices_map.values()), default=0)

            m_res = re.search(r"/(1080|720|480)p(?:[/?#]|$)", sample_iframe.lower())
            max_res = int(m_res.group(1)) if m_res else 1080
            slug_player = "".join(ch.lower() if ch.isalnum() else "-" for ch in player_name).strip("-")
            offers.append(
                StreamOffer(
                    offer_id=f"yummyanime:{anime_id}:{slug_player}",
                    provider_id=f"yummyanime-{slug_player}",
                    provider_name=f"{player_name} (YummyAnime)",
                    provider_url=sample_iframe,
                    stream_type="iframe",
                    direct_to_origin=True,
                    ping_probe_url=probe_url,
                    server_status="online",
                    episodes_count=max_eps,
                    available_episodes=sorted(all_ep_nums),
                    voices=voice_objs,
                    selected_voice=voice_objs[0].name,
                    qualities=[f"до {max_res}p (в плеере)"],
                    max_quality=max_res,
                    episodes_by_voice=dict(voices_map),
                )
            )

        offers.sort(key=lambda o: (o.episodes_count, len(o.voices)), reverse=True)
        return offers

    def _parse_summary(self, item: Dict[str, Any]) -> Optional[RawAnimeHit]:
        if not isinstance(item, dict):
            return None
        yid = str(item.get("anime_id") or "")
        if not yid:
            return None

        poster_obj = item.get("poster") or {}
        poster_raw = (
            poster_obj.get("fullsize")
            or poster_obj.get("big")
            or poster_obj.get("medium")
            or poster_obj.get("small")
        )
        poster_url = _abs_https(poster_raw)

        remote = item.get("remote_ids") or {}
        shiki_id = str(remote["shikimori_id"]) if remote.get("shikimori_id") else None
        mal_id = str(remote["myanimelist_id"]) if remote.get("myanimelist_id") else None

        rating_obj = item.get("rating") or {}
        rating_val = rating_obj.get("average") or rating_obj.get("shikimori_rating") or rating_obj.get("myanimelist_rating")

        type_obj = item.get("type") or {}
        kind_val = type_obj.get("shortname") or type_obj.get("name") if isinstance(type_obj, dict) else None

        status_obj = item.get("anime_status") or {}
        status_val = status_obj.get("title") if isinstance(status_obj, dict) else None

        genres = [
            g.get("title")
            for g in (item.get("genres") or [])
            if isinstance(g, dict) and g.get("title")
        ]

        ep_info = item.get("episodes") or {}
        ep_count = ep_info.get("count") or ep_info.get("aired") if isinstance(ep_info, dict) else None

        # Lightweight placeholder offer for search cards; replaced with real multi-player offers in get_detail()
        placeholder_offer = StreamOffer(
            offer_id=f"yummyanime:{yid}",
            provider_id=self.provider_id,
            provider_name="YummyAnime (Мультиплеер)",
            provider_url=f"https://yummyani.me/catalog/item/{item.get('anime_url') or yid}",
            stream_type="iframe",
            direct_to_origin=True,
            ping_probe_url=self.probe_url,
            server_status="online",
            episodes_count=int(ep_count or 0),
            voices=[VoiceVariant(id="ya-loading", name="Все озвучки (загрузка при открытии)", language="ru", type="voice")],
            selected_voice="Все озвучки (загрузка при открытии)",
            qualities=["в плеере"],
            max_quality=1080,
        )

        other_titles = [
            str(t) for t in (item.get("other_titles") or []) if t
        ]
        # Pick an ASCII / English-looking title from other_titles if available
        en_title = next(
            (t for t in other_titles if t.isascii() and any(ch.isalpha() for ch in t)),
            None,
        )

        return RawAnimeHit(
            provider_id=self.provider_id,
            external_id=yid,
            title=item.get("title") or f"YummyAnime #{yid}",
            title_en=en_title,
            aliases=other_titles,
            year=item.get("year"),
            kind=str(kind_val) if kind_val else None,
            status=str(status_val) if status_val else None,
            rating=round(float(rating_val), 2) if rating_val else None,
            total_episodes=int(ep_count) if ep_count else None,
            poster_url=poster_url,
            description=item.get("description"),
            genres=genres,
            shikimori_id=shiki_id,
            mal_id=mal_id,
            offers=[placeholder_offer],
        )
