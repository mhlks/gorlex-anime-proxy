from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import RankingConfig, clear_settings_cache, get_settings
from app.main import create_app
from app.schemas import StreamOffer, VoiceVariant
from app.services.selector import rank_offers


def test_branding_and_theme_defaults():
    clear_settings_cache()
    settings = get_settings()
    assert settings.theme.background == "#4D3443"
    assert settings.theme.foreground == "#F2E6EA"
    assert settings.theme.accent == "#C98A9A"
    assert settings.branding.name


def test_rank_offers_prefers_client_ping_quality_and_dub():
    ranking = RankingConfig()
    offer_slow = StreamOffer(
        offer_id="slow:1",
        provider_id="slow",
        provider_name="Slow Server",
        provider_url="https://slow.example/stream.m3u8",
        stream_type="hls",
        ping_probe_url="https://slow.example/ping",
        server_ping_ms=420.0,
        server_status="online",
        episodes_count=12,
        available_episodes=list(range(1, 13)),
        voices=[VoiceVariant(id="1", name="AniDUB", language="ru", type="voice")],
        selected_voice="AniDUB",
        qualities=["720p"],
        max_quality=720,
    )
    offer_fast = StreamOffer(
        offer_id="fast:1",
        provider_id="fast",
        provider_name="Fast Edge",
        provider_url="https://fast.example/stream.m3u8",
        stream_type="hls",
        ping_probe_url="https://fast.example/ping",
        server_ping_ms=220.0,
        server_status="online",
        episodes_count=12,
        available_episodes=list(range(1, 13)),
        voices=[
            VoiceVariant(id="1", name="AniLiberty", language="ru", type="voice"),
            VoiceVariant(id="2", name="SHIZA Project", language="ru", type="voice"),
        ],
        selected_voice="AniLiberty",
        qualities=["1080p", "720p"],
        max_quality=1080,
    )

    result = rank_offers(
        anime_id="test:1",
        offers=[offer_slow, offer_fast],
        ranking=ranking,
        client_pings={"fast:1": 21.0, "slow:1": 350.0},
        preferred_voice="SHIZA Project",
    )
    assert result.best_offer_id == "fast:1"
    assert result.ranked_offers[0].is_recommended is True
    assert result.ranked_offers[0].selected_voice == "SHIZA Project"


def test_api_endpoints_with_demo_provider(monkeypatch):
    monkeypatch.setenv("ENABLE_DEMO_PROVIDER", "true")
    clear_settings_cache()
    app = create_app()

    with TestClient(app) as client:
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.json()["status"] == "ok"

        r_brand = client.get("/api/branding")
        assert r_brand.status_code == 200
        body = r_brand.json()
        assert body["theme"]["background"] == "#4D3443"
        assert body["theme"]["foreground"] == "#F2E6EA"
        assert body["theme"]["accent"] == "#C98A9A"
        assert body["seasonal"]["theme"] in {"none", "winter", "halloween", "summer"}

        r_search = client.get("/api/search", params={"q": "Frieren"})
        assert r_search.status_code == 200
        data = r_search.json()
        assert data["total"] >= 1
        first = data["results"][0]
        assert first["offers_count"] >= 1

        r_detail = client.get(f"/api/anime/{first['id']}")
        assert r_detail.status_code == 200
        detail = r_detail.json()
        assert len(detail["offers"]) >= 2
        assert all(o["direct_to_origin"] is True for o in detail["offers"])

        r_best = client.post(
            "/api/select-best",
            json={
                "anime_id": first["id"],
                "client_pings": {detail["offers"][1]["offer_id"]: 15.0, detail["offers"][0]["offer_id"]: 280.0},
                "preferred_voice": detail["offers"][0]["voices"][0]["name"],
            },
        )
        assert r_best.status_code == 200
        assert r_best.json()["best_offer_id"] is not None

        r_ping = client.get("/api/ping")
        assert r_ping.status_code == 200
        ping_body = r_ping.json()
        assert len(ping_body["providers"]) >= 1

        r_genres = client.get("/api/genres")
        assert r_genres.status_code == 200
        genres_body = r_genres.json()
        assert len(genres_body["genres"]) >= 5
        assert len(genres_body["featured"]) >= 4
        assert all(g["title"].lower() != "манга" for g in genres_body["genres"])

        r_genre_search = client.get("/api/search", params={"genre": "Экшен,Фэнтези", "genre_mode": "all", "page": 1})
        assert r_genre_search.status_code == 200
        assert r_genre_search.json()["page"] == 1
        assert r_genre_search.json()["genre_mode"] == "all"

        r_genre_any = client.get("/api/search", params={"genre": "Экшен,Комедия", "genre_mode": "any", "page": 1})
        assert r_genre_any.status_code == 200
        assert r_genre_any.json()["genre_mode"] == "any"


def test_title_deduplication_across_aliases():
    from app.providers.base import RawAnimeHit
    from app.services.aggregator import AnimeAggregator
    from app.services.ping import PingService

    clear_settings_cache()
    settings = get_settings()
    agg = AnimeAggregator(settings, PingService(settings))
    h1 = RawAnimeHit(provider_id="p1", external_id="1", title="Провожающая в последний путь Фрирен")
    h2 = RawAnimeHit(provider_id="p2", external_id="2", title="Фрирен, провожающая в последний путь [TV]")
    merged = agg._merge_hits([h1, h2])
    assert len(merged) == 1
    assert set(merged[0].providers_matched) == {"p1", "p2"}


def test_different_seasons_are_not_merged():
    from app.providers.base import RawAnimeHit
    from app.services.aggregator import AnimeAggregator
    from app.services.ping import PingService

    clear_settings_cache()
    settings = get_settings()
    agg = AnimeAggregator(settings, PingService(settings))
    s1 = RawAnimeHit(provider_id="p1", external_id="1", title="Киберпанк: Бегущие по краю")
    s2 = RawAnimeHit(provider_id="p1", external_id="2", title="Киберпанк: Бегущие по краю 2")
    merged = agg._merge_hits([s1, s2])
    assert len(merged) == 2


def test_season_marker_handles_bracketed_tv_parts():
    from app.providers.base import extract_season_marker

    assert extract_season_marker("Фрирен [TV]") is None
    assert extract_season_marker("Рыцари звёздной пыли [ТВ-2]") == "2"
    assert extract_season_marker("Каменный океан | Часть 3") == "3"


def test_build_franchise_seasons_merges_orders_and_filters_noise():
    from app.services.seasons import build_franchise_seasons

    # AniLiberty has only 5 seasons (missing Part 3.1 & Part 4), out-of-order sort_order,
    # and slightly different plural wording ("Невероятные приключения")
    al_fr = [
        {
            "anime_id": "shiki:37991",
            "al_id": "7438",
            "shiki_id": "37991",
            "sort_order": 1,
            "season_order": 4,
            "title": "Невероятные приключения ДжоДжо: Золотой ветер",
            "title_en": "JoJo no Kimyou na Bouken: Ougon no Kaze",
            "year": 2018,
            "kind": "TV",
        },
        {
            "anime_id": "shiki:14719",
            "al_id": "8586",
            "shiki_id": "14719",
            "sort_order": 2,
            "season_order": 4,
            "title": "Невероятные приключения ДжоДжо",
            "title_en": "JoJo no Kimyou na Bouken [TV-1]",
            "year": 2012,
            "kind": "TV",
        },
        {
            "anime_id": "shiki:26055",
            "al_id": "8682",
            "shiki_id": "26055",
            "sort_order": 3,
            "season_order": 1,
            "title": "Невероятные приключения ДжоДжо: Рыцари звёздной пыли [ТВ-2]",
            "title_en": "JoJo no Kimyou na Bouken Part 3: Stardust Crusaders [TV-2]",
            "year": 2014,
            "kind": "TV",
        },
        {
            "anime_id": "shiki:48661",
            "al_id": "9097",
            "shiki_id": "48661",
            "sort_order": 4,
            "season_order": 4,
            "title": "Невероятные приключения ДжоДжо: Каменный океан",
            "title_en": "JoJo no Kimyou na Bouken Part 6: Stone Ocean",
            "year": 2021,
            "kind": "ONA",
        },
        {
            "anime_id": "shiki:61469",
            "al_id": "10172",
            "shiki_id": "61469",
            "sort_order": 5,
            "season_order": 1,
            "title": "Невероятные приключения ДжоДжо: Гонка «Стальной шар»",
            "title_en": "Steel Ball Run: JoJo no Kimyou na Bouken",
            "year": 2026,
            "kind": "ONA",
        },
    ]

    # YummyAnime viewing_order includes pre-reboot OVAs, recaps, side stories, and all main parts
    ya_vo = [
        {"anime_id": "yummyanime:977", "ya_id": "977", "vo_index": 0, "title": "Невероятное приключение ДжоДжо — OVA (1993)", "year": 1993, "kind": "OVA", "relation": "альтернативная история", "status_alias": "released"},
        {"anime_id": "yummyanime:978", "ya_id": "978", "vo_index": 1, "title": "Невероятное приключение ДжоДжо — OVA 2", "year": 2000, "kind": "OVA", "relation": "предыстория", "status_alias": "released"},
        {"anime_id": "yummyanime:12041", "ya_id": "12041", "vo_index": 2, "title": "Невероятное приключение ДжоДжо: Пилот «Призрачная кровь»", "year": 2004, "kind": "спешл", "relation": "дополнение", "status_alias": "released"},
        {"anime_id": "yummyanime:4700", "ya_id": "4700", "vo_index": 3, "title": "Невероятное приключение ДжоДжо", "year": 2012, "kind": "ТВ", "relation": "адаптация манги", "status_alias": "released"},
        {"anime_id": "yummyanime:979", "ya_id": "979", "vo_index": 4, "title": "Невероятное приключение ДжоДжо: Рыцари звёздной пыли", "year": 2014, "kind": "ТВ", "relation": "продолжение", "status_alias": "released"},
        {"anime_id": "yummyanime:981", "ya_id": "981", "vo_index": 5, "title": "Невероятное приключение ДжоДжо: Рыцари звёздной пыли 2", "year": 2015, "kind": "ТВ", "relation": "продолжение", "status_alias": "released"},
        {"anime_id": "yummyanime:982", "ya_id": "982", "vo_index": 6, "title": "Невероятное приключение ДжоДжо: Несокрушимый алмаз", "year": 2016, "kind": "ТВ", "relation": "продолжение", "status_alias": "released"},
        {"anime_id": "yummyanime:983", "ya_id": "983", "vo_index": 7, "title": "Так говорил Кишибэ Рохан", "year": 2017, "kind": "OVA", "relation": "дополнение", "status_alias": "released"},
        {"anime_id": "yummyanime:976", "ya_id": "976", "vo_index": 8, "title": "Невероятное приключение ДжоДжо: Золотой ветер", "year": 2018, "kind": "ТВ", "relation": "продолжение", "status_alias": "released"},
        {"anime_id": "yummyanime:13217", "ya_id": "13217", "vo_index": 9, "title": "Невероятное приключение ДжоДжо: Золотой ветер — Рекапы", "year": 2019, "kind": "спешл", "relation": "компиляция сериала", "status_alias": "released"},
        {"anime_id": "yummyanime:986", "ya_id": "986", "vo_index": 10, "title": "Невероятное приключение ДжоДжо: Каменный океан", "year": 2021, "kind": "ONA", "relation": "продолжение", "status_alias": "released"},
        {"anime_id": "yummyanime:5159", "ya_id": "5159", "vo_index": 11, "title": "Невероятное приключение ДжоДжо: Каменный океан | Часть 2", "year": 2022, "kind": "ONA", "relation": "продолжение", "status_alias": "released"},
        {"anime_id": "yummyanime:4888", "ya_id": "4888", "vo_index": 12, "title": "Невероятное приключение ДжоДжо: Каменный океан | Часть 3", "year": 2022, "kind": "ONA", "relation": "продолжение", "status_alias": "released"},
        {"anime_id": "yummyanime:23330", "ya_id": "23330", "vo_index": 13, "title": "Невероятное приключение ДжоДжо: Гонка «Стальной шар»", "year": 2026, "kind": "ONA", "relation": "продолжение", "status_alias": "ongoing"},
        {"anime_id": "yummyanime:99999", "ya_id": "99999", "vo_index": 14, "title": "ДжоДжо Анонс", "year": None, "kind": "ТВ", "relation": "продолжение", "status_alias": "anons"},
    ]

    seasons, hints = build_franchise_seasons(
        detail_id="shiki:14719",
        detail_title="Невероятные приключения ДжоДжо",
        al_release_ids=["8586"],
        ya_anime_ids=["4700"],
        detail_shiki_id="14719",
        al_seasons_raw=[al_fr],
        ya_seasons_raw=[ya_vo],
    )

    assert len(seasons) == 9
    assert [s.season_number for s in seasons] == list(range(1, 10))
    assert [s.year for s in seasons] == [2012, 2014, 2015, 2016, 2018, 2021, 2022, 2022, 2026]
    assert seasons[0].is_current is True
    assert all(not s.is_current for s in seasons[1:])
    assert "Рыцари звёздной пыли" in seasons[1].title
    assert "Рыцари звёздной пыли 2" in seasons[2].title
    assert "Несокрушимый алмаз" in seasons[3].title
    assert "Каменный океан" in seasons[5].title
    assert "Часть 2" in seasons[6].title
    assert "Часть 3" in seasons[7].title
    assert hints["shiki:26055"]["al_id"] == "8682"
    assert hints["shiki:26055"]["ya_id"] == "981"
    assert hints["yummyanime:982"]["ya_id"] == "982"
