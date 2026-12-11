from __future__ import annotations

import asyncio
import logging
import time
from typing import Dict, List, Optional, Set, Tuple

import httpx

from app.config import AppSettings
from app.providers.allanime import AllAnimeProvider
from app.providers.aniliberty import AniLibertyProvider
from app.providers.base import (
    BaseProvider,
    RawAnimeHit,
    canonical_alias_key,
    extract_season_marker,
    load_title_alias_data,
    normalize_title,
    titles_fuzzy_match,
)
from app.providers.demo import DemoProvider
from app.providers.jikan import JikanProvider
from app.providers.kodik import KodikProvider
from app.providers.shikimori import ShikimoriProvider
from app.providers.yummyanime import YummyAnimeProvider
from app.schemas import (
    AnimeDetail,
    AnimeSummary,
    GenreGroup,
    GenreItem,
    GenresResponse,
    SearchResponse,
    SeasonInfo,
    StreamOffer,
)
from app.services.ping import PingService
from app.services.seasons import build_franchise_seasons
from app.services.selector import rank_offers

logger = logging.getLogger(__name__)

_FEATURED_GENRE_TITLES = [
    "Экшен",
    "Фэнтези",
    "Приключения",
    "Романтика",
    "Комедия",
    "Драма",
    "Фантастика",
    "Триллер",
]

_EXCLUDED_GENRES = {
    "манга",
    "манхва",
    "маньхуа",
    "ёнкома",
    "веб-манга",
    "ранобэ",
    "комикс",
    "manga",
}


class AnimeAggregator:
    """Coordinates parallel provider searches, genre discovery, deduplication, and caching."""

    def __init__(self, settings: AppSettings, ping_service: PingService) -> None:
        self.settings = settings
        self.ping_service = ping_service
        self.aniliberty = AniLibertyProvider(settings)
        self.yummyanime = YummyAnimeProvider(settings)
        self.shikimori = ShikimoriProvider(settings)
        self.providers: List[BaseProvider] = [
            self.aniliberty,
            self.yummyanime,
            KodikProvider(settings),
            AllAnimeProvider(settings),
            self.shikimori,
            JikanProvider(settings),
            DemoProvider(settings),
        ]
        self._detail_cache: Dict[str, Tuple[float, bool, AnimeDetail]] = {}
        self._genres_cache: Optional[Tuple[float, GenresResponse]] = None
        self._season_hints: Dict[str, Dict[str, Optional[str]]] = {}

    def _get_cached_detail(
        self, anime_id: str
    ) -> Optional[Tuple[bool, AnimeDetail]]:
        entry = self._detail_cache.get(anime_id)
        if not entry:
            return None
        ts, enriched, detail = entry
        if (time.monotonic() - ts) > self.settings.ranking.cache_ttl_seconds:
            return None
        return enriched, detail

    def _put_cached_detail(self, detail: AnimeDetail, enriched: bool = False) -> None:
        self._detail_cache[detail.id] = (time.monotonic(), enriched, detail)

    async def get_genres(self, client: httpx.AsyncClient) -> GenresResponse:
        if self._genres_cache and (time.monotonic() - self._genres_cache[0]) < 3600:
            return self._genres_cache[1]

        raw_ya = await self.yummyanime.fetch_genres(client)
        groups: List[GenreGroup] = []
        genres: List[GenreItem] = []

        if raw_ya and isinstance(raw_ya, dict):
            group_map: Dict[int, str] = {}
            for g in raw_ya.get("groups") or []:
                gid = int(g.get("id", -2))
                gtitle = str(g.get("title") or "Жанры")
                group_map[gid] = gtitle
                groups.append(GenreGroup(id=gid, title=gtitle))

            for item in raw_ya.get("genres") or []:
                title = str(item.get("title") or "").strip()
                if not title or title.lower() in _EXCLUDED_GENRES:
                    continue
                gid = int(item.get("group_id", -2))
                val = int(item.get("value", 0))
                slug = str(item.get("href") or title.lower())
                genres.append(
                    GenreItem(
                        id=slug,
                        title=title,
                        slug=slug,
                        group_id=gid,
                        group_title=group_map.get(gid, "Другие жанры"),
                        yani_id=val if val else None,
                    )
                )

        if not genres:
            fallback = load_title_alias_data().get("fallback_genres") or []
            seen_groups: Dict[int, str] = {}
            for fg in fallback:
                gid = int(fg.get("group_id", -2))
                gt = str(fg.get("group_title", "Классические"))
                seen_groups[gid] = gt
                genres.append(
                    GenreItem(
                        id=str(fg["id"]),
                        title=str(fg["title"]),
                        slug=str(fg["id"]),
                        group_id=gid,
                        group_title=gt,
                        yani_id=fg.get("yani_id"),
                    )
                )
            groups = [GenreGroup(id=k, title=v) for k, v in seen_groups.items()]

        genres.sort(key=lambda g: g.title)
        featured: List[GenreItem] = []
        for ft in _FEATURED_GENRE_TITLES:
            match = next((g for g in genres if g.title.lower() == ft.lower()), None)
            if match:
                featured.append(match)
        if not featured:
            featured = genres[:8]

        resp = GenresResponse(featured=featured, groups=groups, genres=genres)
        self._genres_cache = (time.monotonic(), resp)
        return resp

    async def _resolve_genres(
        self, genre_param: Optional[str], client: httpx.AsyncClient
    ) -> Tuple[List[int], List[str]]:
        if not genre_param or not genre_param.strip():
            return [], []

        raw_parts = [p.strip() for p in genre_param.split(",") if p.strip()]
        if not raw_parts:
            return [], []

        genres_resp = await self.get_genres(client)
        ids: List[int] = []
        names: List[str] = []
        seen_names: Set[str] = set()

        for part in raw_parts:
            matched = next(
                (
                    item
                    for item in genres_resp.genres
                    if item.slug.lower() == part.lower()
                    or item.id.lower() == part.lower()
                    or item.title.lower() == part.lower()
                    or (item.yani_id is not None and str(item.yani_id) == part)
                ),
                None,
            )
            if matched:
                if matched.yani_id is not None and matched.yani_id not in ids:
                    ids.append(matched.yani_id)
                if matched.title not in seen_names:
                    seen_names.add(matched.title)
                    names.append(matched.title)
            elif part.isdigit():
                val = int(part)
                if val not in ids:
                    ids.append(val)
            elif part not in seen_names:
                seen_names.add(part)
                names.append(part)

        return ids, names

    async def search(
        self,
        query: str,
        client: httpx.AsyncClient,
        limit: int = 12,
        page: int = 1,
        genre: Optional[str] = None,
        genre_mode: str = "all",
    ) -> SearchResponse:
        t0 = time.perf_counter()
        diagnostics: Dict[str, str] = {}
        allow_demo_override = query.strip().lower() in {"demo", "test"}
        mode = "any" if genre_mode == "any" else "all"

        await self.ping_service.check_all(client, force=False)
        genre_ids, genre_names = await self._resolve_genres(genre, client)

        async def _run_provider(p: BaseProvider) -> List[RawAnimeHit]:
            if not p.is_configured():
                diagnostics[p.provider_id] = (
                    "requires_token" if p.provider_id == "kodik" else "disabled"
                )
                return []
            try:
                hits = await p.search(
                    query,
                    client,
                    limit=limit,
                    page=page,
                    genre_ids=genre_ids,
                    genre_names=genre_names,
                    genre_mode=mode,
                )
                diagnostics[p.provider_id] = f"ok ({len(hits)})"
                return hits
            except Exception as exc:
                logger.warning("Provider %s error: %s", p.provider_id, exc)
                diagnostics[p.provider_id] = f"error: {type(exc).__name__}"
                return []

        nested_hits = await asyncio.gather(*(_run_provider(p) for p in self.providers))
        all_hits = [h for sub in nested_hits for h in sub]

        merged_details = self._merge_hits(all_hits, keep_demo_when_real=allow_demo_override)

        if genre_names:
            target_norms = [normalize_title(gn) for gn in genre_names if normalize_title(gn)]
            if target_norms:
                filtered: List[AnimeDetail] = []
                for d in merged_details:
                    d_genres = [normalize_title(g) for g in d.genres]
                    if mode == "any":
                        ok = any(any(tn in dg for dg in d_genres) for tn in target_norms)
                    else:
                        ok = all(any(tn in dg for dg in d_genres) for tn in target_norms)
                    if ok:
                        filtered.append(d)
                merged_details = filtered

        summaries: List[AnimeSummary] = []
        seen_summary_keys: Set[str] = set()

        for detail in merged_details:
            dedup_key = detail.id if detail.id.startswith("shiki:") else normalize_title(detail.title)
            if dedup_key and dedup_key in seen_summary_keys:
                continue
            if dedup_key:
                seen_summary_keys.add(dedup_key)

            self._attach_cached_pings(detail)
            ranked = rank_offers(detail.id, detail.offers, self.settings.ranking)
            detail.offers = ranked.ranked_offers
            detail.best_offer_id = ranked.best_offer_id
            self._put_cached_detail(detail, enriched=False)

            voices_preview: List[str] = []
            seen_v: set[str] = set()
            best_q: Optional[str] = None
            max_q_num = 0
            for off in detail.offers:
                if off.max_quality > max_q_num:
                    max_q_num = off.max_quality
                    best_q = f"{off.max_quality}p"
                for v in off.voices:
                    if v.name not in seen_v:
                        seen_v.add(v.name)
                        voices_preview.append(v.name)

            summaries.append(
                AnimeSummary(
                    id=detail.id,
                    title=detail.title,
                    title_orig=detail.title_orig,
                    title_en=detail.title_en,
                    year=detail.year,
                    kind=detail.kind,
                    status=detail.status,
                    rating=detail.rating,
                    total_episodes=detail.total_episodes,
                    poster_url=detail.poster_url,
                    description=detail.description,
                    description_en=detail.description_en,
                    genres=detail.genres,
                    providers_matched=detail.providers_matched,
                    best_quality=best_q,
                    voices_preview=voices_preview[:5],
                    offers_count=len(detail.offers),
                )
            )

        def _sort_key(s: AnimeSummary) -> tuple:
            has_real = any(p not in {"demo", "shikimori", "jikan"} for p in s.providers_matched)
            is_released = bool(s.year and s.year > 0 and (s.status or "").lower() not in {"анонс", "anons"})
            has_playable = (s.total_episodes or 0) > 0
            return (
                1 if s.offers_count > 0 else 0,
                1 if has_real else 0,
                1 if is_released else 0,
                1 if has_playable else 0,
                s.rating or 0.0,
            )

        summaries.sort(key=_sort_key, reverse=True)

        is_browse = not query.strip() or query.strip().lower() in {"popular", "featured", "top"}
        # Determine if infinite scroll can fetch another page
        provider_hit_counts = [len(sub) for sub in nested_hits]
        has_more = any(c >= limit for c in provider_hit_counts) or (
            is_browse and len(summaries) >= max(limit // 2, 4)
        )

        took_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return SearchResponse(
            query=query,
            genre=", ".join(genre_names) if genre_names else None,
            genres=genre_names,
            genre_mode=mode,  # type: ignore[arg-type]
            page=page,
            has_more=has_more,
            total=len(summaries[:limit]),
            took_ms=took_ms,
            results=summaries[:limit],
            provider_diagnostics=diagnostics,
        )

    def _attach_cached_pings(self, detail: AnimeDetail) -> None:
        for offer in detail.offers:
            cached_ping = self.ping_service.get_cached_ping(offer.provider_id)
            if not cached_ping and offer.provider_id.startswith("yummyanime"):
                cached_ping = self.ping_service.get_cached_ping("yummyanime")
            if not cached_ping and offer.provider_id.startswith("demo"):
                cached_ping = self.ping_service.get_cached_ping("demo")
            if cached_ping:
                if cached_ping.server_ping_ms is not None:
                    offer.server_ping_ms = cached_ping.server_ping_ms
                if cached_ping.status != "offline" or not offer.episodes_by_voice:
                    offer.server_status = cached_ping.status

    async def _enrich_detail(
        self, detail: AnimeDetail, client: httpx.AsyncClient
    ) -> AnimeDetail:
        """Lazily load full episode/player payloads and franchise seasons."""
        tasks = []
        replace_map: Dict[str, List[StreamOffer]] = {}
        al_release_ids: List[str] = []
        ya_anime_ids: List[str] = []

        for offer in detail.offers:
            if offer.provider_id == "aniliberty":
                rid = offer.offer_id.split(":", 1)[1]
                al_release_ids.append(rid)
                if not offer.episodes_by_voice:
                    async def _load_al(oid: str = offer.offer_id, release_id: str = rid) -> None:
                        full_hit = await self.aniliberty.get_by_id(release_id, client)
                        if full_hit and full_hit.offers:
                            replace_map[oid] = full_hit.offers

                    tasks.append(_load_al())

            elif offer.provider_id.startswith("yummyanime"):
                parts = offer.offer_id.split(":")
                if len(parts) >= 2:
                    ya_anime_ids.append(parts[1])
                if offer.provider_id == "yummyanime" and not offer.episodes_by_voice:
                    yid = parts[1]

                    async def _load_ya(oid: str = offer.offer_id, anime_yid: str = yid) -> None:
                        real_offers = await self.yummyanime.fetch_player_offers(anime_yid, client)
                        if real_offers:
                            replace_map[oid] = real_offers

                    tasks.append(_load_ya())

        al_seasons_raw: List[List[Dict]] = []
        ya_seasons_raw: List[List[Dict]] = []
        shiki_related_raw: List[Dict] = []

        detail_shiki_id: Optional[str] = None
        if detail.id.startswith("shiki:"):
            detail_shiki_id = detail.id.split(":", 1)[1]
        elif self._season_hints.get(detail.id, {}).get("shiki_id"):
            detail_shiki_id = self._season_hints[detail.id]["shiki_id"]

        if al_release_ids:
            async def _load_al_fr(rid: str = al_release_ids[0]) -> None:
                res = await self.aniliberty.fetch_franchise(rid, client)
                if res:
                    al_seasons_raw.append(res)

            tasks.append(_load_al_fr())

        if ya_anime_ids:
            async def _load_ya_vo(yid: str = ya_anime_ids[0]) -> None:
                res = await self.yummyanime.fetch_viewing_order(yid, client)
                if res:
                    ya_seasons_raw.append(res)

            tasks.append(_load_ya_vo())
        elif self.yummyanime.is_configured():
            async def _fallback_ya_lookup() -> None:
                search_q = detail.title.split(":", 1)[0].strip() or detail.title
                ya_hits = await self.yummyanime.search(search_q, client, limit=8)
                cur_marker = extract_season_marker(detail.title)
                cur_keys = {
                    normalize_title(s)
                    for s in (detail.title, detail.title_orig, detail.title_en)
                    if normalize_title(s)
                }
                matched_ya = None
                for yh in ya_hits:
                    if detail_shiki_id and yh.shikimori_id and yh.shikimori_id == detail_shiki_id:
                        matched_ya = yh
                        break
                    yh_marker = extract_season_marker(yh.title)
                    if cur_marker != yh_marker:
                        continue
                    if detail.year and yh.year and abs(detail.year - yh.year) > 1:
                        continue
                    yh_keys = {
                        normalize_title(s)
                        for s in (yh.title, yh.title_orig, yh.title_en, *yh.aliases)
                        if normalize_title(s)
                    }
                    if titles_fuzzy_match(cur_keys, yh_keys):
                        matched_ya = yh
                        break
                if matched_ya:
                    ya_anime_ids.append(matched_ya.external_id)
                    vo_res, player_offers = await asyncio.gather(
                        self.yummyanime.fetch_viewing_order(matched_ya.external_id, client),
                        self.yummyanime.fetch_player_offers(matched_ya.external_id, client),
                    )
                    if vo_res:
                        ya_seasons_raw.append(vo_res)
                    if player_offers:
                        replace_map["__append_ya__"] = player_offers

            tasks.append(_fallback_ya_lookup())

        if detail_shiki_id and not ya_anime_ids:
            async def _load_shiki_rel(sid: str = detail_shiki_id) -> None:
                res = await self.shikimori.fetch_related(sid, client)
                if res:
                    shiki_related_raw.extend(res)

            tasks.append(_load_shiki_rel())

        if tasks:
            await asyncio.gather(*tasks)

        if replace_map:
            new_offers: List[StreamOffer] = []
            seen_oid: set[str] = {o.offer_id for o in detail.offers if o.offer_id not in replace_map}
            for offer in detail.offers:
                if offer.offer_id in replace_map:
                    for rep in replace_map[offer.offer_id]:
                        if rep.offer_id not in seen_oid:
                            seen_oid.add(rep.offer_id)
                            new_offers.append(rep)
                else:
                    new_offers.append(offer)
            for extra in replace_map.get("__append_ya__", []):
                if extra.offer_id not in seen_oid:
                    seen_oid.add(extra.offer_id)
                    new_offers.append(extra)

            has_real_playable = any(
                not o.provider_id.startswith("demo") and o.episodes_by_voice
                for o in new_offers
            )
            if has_real_playable:
                new_offers = [o for o in new_offers if not o.provider_id.startswith("demo")]

            detail.offers = new_offers
            self._attach_cached_pings(detail)
            ranked = rank_offers(detail.id, detail.offers, self.settings.ranking)
            detail.offers = ranked.ranked_offers
            detail.best_offer_id = ranked.best_offer_id

        # Merge, filter, and chronologically sort seasons across all providers
        seasons_list, new_hints = build_franchise_seasons(
            detail_id=detail.id,
            detail_title=detail.title,
            al_release_ids=al_release_ids,
            ya_anime_ids=ya_anime_ids,
            detail_shiki_id=detail_shiki_id,
            al_seasons_raw=al_seasons_raw,
            ya_seasons_raw=ya_seasons_raw,
            shiki_related_raw=shiki_related_raw,
        )
        self._season_hints.update(new_hints)
        if len(seasons_list) > 1:
            detail.seasons = seasons_list

        return detail

    async def get_detail(
        self, anime_id: str, client: httpx.AsyncClient
    ) -> Optional[AnimeDetail]:
        cached_tuple = self._get_cached_detail(anime_id)
        if cached_tuple:
            enriched, detail = cached_tuple
            if enriched:
                return detail
            enriched_detail = await self._enrich_detail(detail, client)
            self._put_cached_detail(enriched_detail, enriched=True)
            return enriched_detail

        # Check season hint first for instant multi-provider lookup across seasons
        hint = self._season_hints.get(anime_id)
        if hint:
            hint_tasks = []
            if hint.get("al_id"):
                hint_tasks.append(self.aniliberty.get_by_id(hint["al_id"] or "", client))
            if hint.get("ya_id"):
                hint_tasks.append(self.yummyanime.get_by_id(hint["ya_id"] or "", client))
            if hint_tasks:
                found_hits = [h for h in await asyncio.gather(*hint_tasks) if h is not None]
                if found_hits:
                    merged = self._merge_hits(found_hits)
                    if merged:
                        detail_obj = merged[0]
                        detail_obj.id = anime_id
                        enriched_detail = await self._enrich_detail(detail_obj, client)
                        self._put_cached_detail(enriched_detail, enriched=True)
                        return enriched_detail
            if hint.get("title"):
                search_resp = await self.search(hint["title"] or "", client, limit=8)
                for item in search_resp.results:
                    c = self._get_cached_detail(item.id)
                    if c and (
                        c[1].id == anime_id
                        or normalize_title(c[1].title) == normalize_title(hint["title"])
                    ):
                        enriched_detail = await self._enrich_detail(c[1], client)
                        self._put_cached_detail(enriched_detail, enriched=True)
                        return enriched_detail

        if ":" in anime_id:
            prefix, ext_id = anime_id.split(":", 1)
            for p in self.providers:
                if p.provider_id == prefix or (prefix == "shiki" and p.provider_id == "shikimori"):
                    hit = await p.get_by_id(ext_id, client)
                    if hit:
                        search_resp = await self.search(hit.title_en or hit.title, client, limit=8)
                        for item in search_resp.results:
                            c = self._get_cached_detail(item.id)
                            if c and (c[1].id == anime_id or normalize_title(c[1].title) == normalize_title(hit.title)):
                                enriched_detail = await self._enrich_detail(c[1], client)
                                self._put_cached_detail(enriched_detail, enriched=True)
                                return enriched_detail
                        merged = self._merge_hits([hit])
                        if merged:
                            enriched_detail = await self._enrich_detail(merged[0], client)
                            self._put_cached_detail(enriched_detail, enriched=True)
                            return enriched_detail
        return None

    def _merge_hits(
        self, hits: List[RawAnimeHit], keep_demo_when_real: bool = False
    ) -> List[AnimeDetail]:
        """Group hits representing the same anime across providers with JSON aliases + fuzzy matching."""
        buckets: List[Dict] = []

        for hit in hits:
            candidate_strings = [
                hit.title,
                hit.title_orig,
                hit.title_en,
                *hit.aliases,
            ]
            hit_keys = {normalize_title(s) for s in candidate_strings if normalize_title(s)}
            hit_season = extract_season_marker(hit.title) or extract_season_marker(hit.title_en)
            alias_keys = (
                {
                    canonical_alias_key(s)
                    for s in candidate_strings
                    if canonical_alias_key(s)
                }
                if not hit_season
                else set()
            )

            matched_bucket = None
            for b in buckets:
                # Never merge different Shikimori/MAL IDs or distinct seasons
                if hit.shikimori_id and b["shiki_ids"] and hit.shikimori_id not in b["shiki_ids"]:
                    continue
                if hit.mal_id and b["mal_ids"] and hit.mal_id not in b["mal_ids"]:
                    continue
                if hit_season != b["season_marker"]:
                    continue

                if hit.shikimori_id and hit.shikimori_id in b["shiki_ids"]:
                    matched_bucket = b
                    break
                if hit.mal_id and hit.mal_id in b["mal_ids"]:
                    matched_bucket = b
                    break
                if alias_keys and (alias_keys & b["alias_keys"]):
                    matched_bucket = b
                    break
                if titles_fuzzy_match(hit_keys, b["title_keys"]):
                    matched_bucket = b
                    break

            if not matched_bucket:
                matched_bucket = {
                    "hits": [],
                    "shiki_ids": set(),
                    "mal_ids": set(),
                    "title_keys": set(),
                    "alias_keys": set(),
                    "season_marker": hit_season,
                }
                buckets.append(matched_bucket)

            matched_bucket["hits"].append(hit)
            if hit.shikimori_id:
                matched_bucket["shiki_ids"].add(hit.shikimori_id)
            if hit.mal_id:
                matched_bucket["mal_ids"].add(hit.mal_id)
            matched_bucket["title_keys"].update(hit_keys)
            matched_bucket["alias_keys"].update(alias_keys)

        details: List[AnimeDetail] = []
        for b in buckets:
            group: List[RawAnimeHit] = b["hits"]
            ru_hits = [
                h
                for h in group
                if h.provider_id in {"aniliberty", "yummyanime", "shikimori", "kodik", "demo"}
            ]
            primary = ru_hits[0] if ru_hits else group[0]

            canonical_id = (
                f"shiki:{next(iter(b['shiki_ids']))}"
                if b["shiki_ids"]
                else f"{primary.provider_id}:{primary.external_id}"
            )

            offers: List[StreamOffer] = []
            seen_offer_ids: set[str] = set()
            providers_matched: List[str] = []
            genres: List[str] = []
            seen_genres: set[str] = set()

            title = primary.title
            title_orig = primary.title_orig
            title_en = primary.title_en
            poster_url = primary.poster_url
            description = primary.description
            description_en = primary.description_en
            rating = primary.rating
            year = primary.year
            kind = primary.kind
            status = primary.status
            total_episodes = primary.total_episodes

            for h in group:
                if h.provider_id not in providers_matched:
                    providers_matched.append(h.provider_id)
                if not poster_url and h.poster_url:
                    poster_url = h.poster_url
                elif h.poster_url and h.provider_id in {"aniliberty", "yummyanime"}:
                    poster_url = h.poster_url
                if not description and h.description:
                    description = h.description
                elif h.description and h.provider_id in {"shikimori", "yummyanime", "aniliberty"}:
                    description = h.description
                if not description_en and h.description_en:
                    description_en = h.description_en
                if not rating and h.rating:
                    rating = h.rating
                if not year and h.year:
                    year = h.year
                if not kind and h.kind:
                    kind = h.kind
                if not status and h.status:
                    status = h.status
                if not total_episodes and h.total_episodes:
                    total_episodes = h.total_episodes
                if not title_orig and h.title_orig:
                    title_orig = h.title_orig
                if not title_en and h.title_en:
                    title_en = h.title_en
                for g in h.genres:
                    if g not in seen_genres:
                        seen_genres.add(g)
                        genres.append(g)
                for off in h.offers:
                    if off.offer_id not in seen_offer_ids:
                        seen_offer_ids.add(off.offer_id)
                        offers.append(off)

            if not keep_demo_when_real:
                real_offers = [o for o in offers if not o.provider_id.startswith("demo")]
                if real_offers:
                    offers = real_offers

            details.append(
                AnimeDetail(
                    id=canonical_id,
                    title=title,
                    title_orig=title_orig,
                    title_en=title_en,
                    year=year,
                    kind=kind,
                    status=status,
                    rating=rating,
                    total_episodes=total_episodes,
                    poster_url=poster_url,
                    description=description,
                    description_en=description_en,
                    genres=genres[:8],
                    providers_matched=providers_matched,
                    offers=offers,
                )
            )

        return details
