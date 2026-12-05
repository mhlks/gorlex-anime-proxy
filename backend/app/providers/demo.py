from __future__ import annotations

from typing import Dict, List, Optional

import httpx

from app.config import AppSettings
from app.providers.base import BaseProvider, RawAnimeHit, normalize_title
from app.schemas import EpisodeStream, QualityOption, StreamOffer, VoiceVariant

# Public CORS-friendly test HLS/MP4 streams so the custom player & direct-to-origin
# playback work out of the box locally without passing video bytes through FastAPI.
_HLS_MUX_1080 = "https://test-streams.mux.dev/x36xhzz/x36xhzz.m3u8"
_HLS_SINTEL = "https://bitdash-a.akamaihd.net/content/sintel/hls/playlist.m3u8"
_MP4_BUNNY = "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4"
_MP4_ELEPHANT = "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ElephantsDream.mp4"

_DEMO_CATALOG: List[Dict] = [
    {
        "slug": "frieren",
        "shikimori_id": "52991",
        "title": "Провожающая в последний путь Фрирен",
        "title_orig": "Sousou no Frieren",
        "title_en": "Frieren: Beyond Journey's End",
        "aliases": ["фрирен", "frieren", "sousou no frieren", "популярное"],
        "year": 2023,
        "kind": "TV",
        "status": "Вышел",
        "rating": 9.3,
        "total_episodes": 28,
        "poster_url": "https://cdn.myanimelist.net/images/anime/1015/138006l.jpg",
        "description": (
            "Отряд героев одержал победу над Королём демонов, но для бессмертной эльфийки Фрирен "
            "десять лет странствий оказались лишь мгновением. Спустя десятилетия она отправляется "
            "в новое путешествие, чтобы понять людей и их скоротечную жизнь."
        ),
        "description_en": (
            "After a ten-year quest to defeat the Demon King, the elven mage Frieren begins a new "
            "journey decades later to understand humanity and the fleeting nature of mortal life."
        ),
        "genres": ["Приключения", "Драма", "Фэнтези"],
        "voices_primary": [
            ("AniLiberty", "ru", "voice"),
            ("SHIZA Project", "ru", "voice"),
            ("AniDUB", "ru", "voice"),
            ("Subtitles (EN)", "en", "subtitles"),
        ],
        "voices_secondary": [
            ("Dream Cast", "ru", "voice"),
            ("AniStar", "ru", "voice"),
        ],
    },
    {
        "slug": "cyberpunk-edgerunners",
        "shikimori_id": "42310",
        "title": "Киберпанк: Бегущие по краю",
        "title_orig": "Cyberpunk: Edgerunners",
        "title_en": "Cyberpunk: Edgerunners",
        "aliases": ["киберпанк", "cyberpunk", "edgerunners", "бегущие по краю"],
        "year": 2022,
        "kind": "ONA",
        "status": "Вышел",
        "rating": 8.6,
        "total_episodes": 10,
        "poster_url": "https://cdn.myanimelist.net/images/anime/1818/126435l.jpg",
        "description": (
            "В антиутопическом Найт-Сити, одержимом технологиями и модификациями тела, "
            "беспризорник Дэвид Мартинес пытается выжить на улицах, становясь наёмником-киберпанком."
        ),
        "genres": ["Экшен", "Фантастика", "Киберпанк"],
        "voices_primary": [
            ("AniLiberty", "ru", "voice"),
            ("Студийная Банда", "ru", "voice"),
            ("Subtitles (RU)", "ru", "subtitles"),
        ],
        "voices_secondary": [
            ("AniDUB", "ru", "voice"),
            ("English Dub", "en", "voice"),
        ],
    },
    {
        "slug": "attack-on-titan",
        "shikimori_id": "16498",
        "title": "Атака титанов",
        "title_orig": "Shingeki no Kyojin",
        "title_en": "Attack on Titan",
        "aliases": ["атака титанов", "attack on titan", "shingeki", "титаны"],
        "year": 2013,
        "kind": "TV",
        "status": "Вышел",
        "rating": 8.6,
        "total_episodes": 25,
        "poster_url": "https://cdn.myanimelist.net/images/anime/10/47347l.jpg",
        "description": (
            "Столетия назад человечество оказалось на грани вымирания из-за гигантских титанов. "
            "Оставшиеся люди укрылись за тремя колоссальными стенами, но мир рушится в один день."
        ),
        "genres": ["Экшен", "Драма", "Фэнтези"],
        "voices_primary": [
            ("AniDUB", "ru", "voice"),
            ("AniLiberty", "ru", "voice"),
            ("SHIZA Project", "ru", "voice"),
        ],
        "voices_secondary": [
            ("Субтитры (Crunchyroll)", "ru", "subtitles"),
            ("English Dub", "en", "voice"),
        ],
    },
    {
        "slug": "solo-leveling",
        "shikimori_id": "52299",
        "title": "Поднятие уровня в одиночку",
        "title_orig": "Ore dake Level Up na Ken",
        "title_en": "Solo Leveling",
        "aliases": ["поднятие уровня", "solo leveling", "джин ву", "соло левелинг"],
        "year": 2024,
        "kind": "TV",
        "status": "Вышел",
        "rating": 8.3,
        "total_episodes": 12,
        "poster_url": "https://cdn.myanimelist.net/images/anime/1801/142390l.jpg",
        "description": (
            "Десять лет назад открылись врата, соединившие реальный мир с миром монстров. "
            "Слабейший охотник Сон Джин-Ву получает уникальную Систему, позволяющую повышать уровень без предела."
        ),
        "genres": ["Экшен", "Приключения", "Фэнтези"],
        "voices_primary": [
            ("AniLiberty", "ru", "voice"),
            ("Dream Cast", "ru", "voice"),
            ("Студийная Банда", "ru", "voice"),
        ],
        "voices_secondary": [
            ("AniStar", "ru", "voice"),
            ("Subtitles (EN)", "en", "subtitles"),
        ],
    },
    {
        "slug": "jujutsu-kaisen",
        "shikimori_id": "40748",
        "title": "Магическая битва",
        "title_orig": "Jujutsu Kaisen",
        "title_en": "Jujutsu Kaisen",
        "aliases": ["магическая битва", "jujutsu kaisen", "дзюдзюцу", "годжо"],
        "year": 2020,
        "kind": "TV",
        "status": "Вышел",
        "rating": 8.6,
        "total_episodes": 24,
        "poster_url": "https://cdn.myanimelist.net/images/anime/1171/109222l.jpg",
        "description": (
            "Старшеклассник Юдзи Итадори поглощает проклятый артефакт — палец Сукуны — и попадает "
            "в закрытый мир магов, сражающихся с проклятиями."
        ),
        "genres": ["Экшен", "Сверхъестественное", "Сёнен"],
        "voices_primary": [
            ("AniLiberty", "ru", "voice"),
            ("AniDUB", "ru", "voice"),
            ("SHIZA Project", "ru", "voice"),
        ],
        "voices_secondary": [
            ("AniStar", "ru", "voice"),
            ("Subtitles (EN)", "en", "subtitles"),
        ],
    },
    {
        "slug": "steins-gate",
        "shikimori_id": "9253",
        "title": "Врата Штейна",
        "title_orig": "Steins;Gate",
        "title_en": "Steins;Gate",
        "aliases": ["врата штейна", "steins gate", "steins;gate", "окабэ"],
        "year": 2011,
        "kind": "TV",
        "status": "Вышел",
        "rating": 9.1,
        "total_episodes": 24,
        "poster_url": "https://cdn.myanimelist.net/images/anime/1935/127974l.jpg",
        "description": (
            "Эксцентричный учёный Ринтаро Окабэ случайно изобретает способ отправлять сообщения в прошлое, "
            "запуская цепь необратимых изменений мировых линий."
        ),
        "genres": ["Триллер", "Фантастика", "Психологическое"],
        "voices_primary": [
            ("AniDUB", "ru", "voice"),
            ("AniLiberty", "ru", "voice"),
            ("Subtitles (RU)", "ru", "subtitles"),
        ],
        "voices_secondary": [
            ("SHIZA Project", "ru", "voice"),
            ("English Dub", "en", "voice"),
        ],
    },
]


def _build_demo_episodes(
    count: int, stream_type: str, max_res: int, primary_url: str, backup_url: str
) -> List[EpisodeStream]:
    episodes: List[EpisodeStream] = []
    for ep in range(1, count + 1):
        quals: List[QualityOption] = []
        if max_res >= 1080:
            quals.append(QualityOption(label="1080p", resolution=1080, url=primary_url))
        if max_res >= 720:
            quals.append(QualityOption(label="720p", resolution=720, url=primary_url))
        quals.append(QualityOption(label="480p", resolution=480, url=backup_url))

        episodes.append(
            EpisodeStream(
                episode_number=ep,
                title=f"Серия {ep}",
                stream_type=stream_type,  # type: ignore[arg-type]
                qualities=quals,
                default_url=quals[0].url,
                skip_opening=[85, 175] if ep >= 1 else None,
                skip_ending=[1290, 1380] if ep >= 1 else None,
            )
        )
    return episodes


class DemoProvider(BaseProvider):
    """Built-in Demo Mirror provider for local verification & multi-CDN comparison."""

    provider_id = "demo"

    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        cfg = settings.providers.get(self.provider_id)
        self.display_name = cfg.display_name if cfg else "Demo Mirror (Local HLS/MP4)"
        self.probe_url = (
            cfg.cdn_probe_url if cfg else "https://test-streams.mux.dev/x36xhzz/x36xhzz.m3u8"
        )
        self.enabled = settings.enable_demo_provider and (cfg.enabled if cfg else True)

    def is_configured(self) -> bool:
        return self.enabled

    def get_probe_url(self) -> str:
        return self.probe_url

    async def search(
        self,
        query: str,
        client: httpx.AsyncClient,
        limit: int = 10,
        page: int = 1,
        genre_ids: Optional[List[int]] = None,
        genre_names: Optional[List[str]] = None,
        genre_mode: str = "all",
    ) -> List[RawAnimeHit]:
        if not self.enabled or page > 1:
            return []

        q_norm = normalize_title(query)
        matched: List[Dict] = []

        if genre_names:
            target_norms = [normalize_title(gn) for gn in genre_names if normalize_title(gn)]
            for entry in _DEMO_CATALOG:
                entry_genres = [normalize_title(g) for g in entry["genres"]]
                if genre_mode == "any":
                    genre_ok = any(any(tn in eg for eg in entry_genres) for tn in target_norms)
                else:
                    genre_ok = all(any(tn in eg for eg in entry_genres) for tn in target_norms)
                if genre_ok:
                    if not q_norm or q_norm in {"popular", "featured", "top"} or q_norm in normalize_title(entry["title"]):
                        matched.append(entry)
        elif not q_norm or q_norm in {"demo", "test", "featured", "top", "popular"}:
            matched = _DEMO_CATALOG[:limit]
        else:
            tokens = q_norm.split()
            for entry in _DEMO_CATALOG:
                haystack = " ".join(
                    [
                        normalize_title(entry["title"]),
                        normalize_title(entry["title_orig"]),
                        normalize_title(entry["title_en"]),
                        *[normalize_title(a) for a in entry["aliases"]],
                    ]
                )
                if all(t in haystack for t in tokens) or q_norm in haystack:
                    matched.append(entry)

        return [self._to_hit(entry) for entry in matched[:limit]]

    async def get_by_id(
        self, external_id: str, client: httpx.AsyncClient
    ) -> Optional[RawAnimeHit]:
        if not self.enabled:
            return None
        for entry in _DEMO_CATALOG:
            if entry["slug"] == external_id or entry["shikimori_id"] == external_id:
                return self._to_hit(entry)
        return None

    def _to_hit(self, entry: Dict) -> RawAnimeHit:
        slug = entry["slug"]
        total_eps = int(entry["total_episodes"])

        # Offer 1: High-quality HLS edge CDN with full episodes & top Russian dubs
        voices_1 = [
            VoiceVariant(id=f"{slug}-v1-{i}", name=v[0], language=v[1], type=v[2])
            for i, v in enumerate(entry["voices_primary"])
        ]
        eps_by_voice_1 = {
            v.name: _build_demo_episodes(total_eps, "hls", 1080, _HLS_MUX_1080, _HLS_SINTEL)
            for v in voices_1
        }
        offer_hls_fast = StreamOffer(
            offer_id=f"demo-hls:{slug}",
            provider_id="demo",
            provider_name="Demo Edge EU (HLS)",
            provider_url="https://test-streams.mux.dev/x36xhzz/x36xhzz.m3u8",
            stream_type="hls",
            direct_to_origin=True,
            ping_probe_url="https://test-streams.mux.dev/x36xhzz/x36xhzz.m3u8",
            server_status="online",
            episodes_count=total_eps,
            available_episodes=list(range(1, total_eps + 1)),
            voices=voices_1,
            selected_voice=voices_1[0].name,
            qualities=["1080p", "720p", "480p"],
            max_quality=1080,
            episodes_by_voice=eps_by_voice_1,
        )

        # Offer 2: Secondary MP4 CDN with alternative voices & slightly fewer episodes
        partial_eps = max(1, total_eps - 2) if total_eps > 4 else total_eps
        voices_2 = [
            VoiceVariant(id=f"{slug}-v2-{i}", name=v[0], language=v[1], type=v[2])
            for i, v in enumerate(entry["voices_secondary"])
        ]
        eps_by_voice_2 = {
            v.name: _build_demo_episodes(partial_eps, "mp4", 720, _MP4_BUNNY, _MP4_ELEPHANT)
            for v in voices_2
        }
        offer_mp4_cdn = StreamOffer(
            offer_id=f"demo-mp4:{slug}",
            provider_id="demo-cdn",
            provider_name="Demo CDN Storage (MP4)",
            provider_url=_MP4_BUNNY,
            stream_type="mp4",
            direct_to_origin=True,
            ping_probe_url="https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4",
            server_status="online",
            episodes_count=partial_eps,
            available_episodes=list(range(1, partial_eps + 1)),
            voices=voices_2,
            selected_voice=voices_2[0].name,
            qualities=["720p", "480p"],
            max_quality=720,
            episodes_by_voice=eps_by_voice_2,
        )

        return RawAnimeHit(
            provider_id="demo",
            external_id=slug,
            title=entry["title"],
            title_orig=entry["title_orig"],
            title_en=entry["title_en"],
            year=entry["year"],
            kind=entry["kind"],
            status=entry["status"],
            rating=entry["rating"],
            total_episodes=total_eps,
            poster_url=entry["poster_url"],
            description=entry["description"],
            description_en=entry.get("description_en"),
            genres=entry["genres"],
            shikimori_id=entry["shikimori_id"],
            offers=[offer_hls_fast, offer_mp4_cdn],
        )
