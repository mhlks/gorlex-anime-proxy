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
