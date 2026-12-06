from __future__ import annotations

import os
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Literal, Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field

SeasonalTheme = Literal["none", "winter", "halloween", "summer"]


def _find_project_root() -> Path:
    """Locate project root containing config.toml or fallback to backend parent."""
    here = Path(__file__).resolve()
    for parent in [here.parent.parent, here.parent.parent.parent, Path.cwd()]:
        if (parent / "config.toml").exists():
            return parent
    return here.parent.parent.parent


PROJECT_ROOT = _find_project_root()
ENV_FILE = Path(os.getenv("ENV_FILE", str(PROJECT_ROOT / ".env")))
if ENV_FILE.exists():
    load_dotenv(ENV_FILE, override=False)


class ThemeConfig(BaseModel):
    background: str = "#4D3443"
    foreground: str = "#F2E6EA"
    accent: str = "#C98A9A"
    surface: str = "#3F2936"
    surface_elevated: str = "#5A3D4F"
    border: str = "#704E63"


class SeasonalConfig(BaseModel):
    enabled: bool = True
    theme: SeasonalTheme = "winter"


class BrandingConfig(BaseModel):
    name: str = "gorlex-anime-proxy"
    short_name: str = "GORLEX"
    tagline: str = "Умный прокси-навигатор с прямым стримингом от первоисточника"
    tagline_en: str = "Smart anime proxy with direct-to-origin streaming"
    logo_text: str = "✦"
    footer_note: str = "Видеопоток идет напрямую: Клиент → Сервер первоисточника"
    footer_note_en: str = "Direct video stream: Client → Origin Server"
    default_language: str = "ru"


class RankingConfig(BaseModel):
    weight_ping: float = 0.35
    weight_quality: float = 0.30
    weight_episodes: float = 0.25
    weight_dub_match: float = 0.10
    ping_timeout_ms: int = 3500
    cache_ttl_seconds: int = 180


class ProviderConfig(BaseModel):
    enabled: bool = True
    display_name: str
    base_url: str
    cdn_probe_url: str
    language: str = "ru"
    stream_type: str = "hls"
    priority: int = 50
    requires_token: bool = False
    mirrors: List[str] = Field(default_factory=list)


class AppSettings(BaseModel):
    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    log_level: str = "INFO"
    cors_origins: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
        ]
    )
    kodik_api_token: str = ""
    shikimori_token: str = ""
    shikimori_user_agent: str = "GorlexAnimeProxy/1.0"
    enable_demo_provider: bool = True

    branding: BrandingConfig = Field(default_factory=BrandingConfig)
    theme: ThemeConfig = Field(default_factory=ThemeConfig)
    seasonal: SeasonalConfig = Field(default_factory=SeasonalConfig)
    ranking: RankingConfig = Field(default_factory=RankingConfig)
    providers: Dict[str, ProviderConfig] = Field(default_factory=dict)


def _load_toml_config() -> dict:
    config_path = Path(os.getenv("CONFIG_PATH", str(PROJECT_ROOT / "config.toml")))
    if not config_path.exists():
        return {}
    with config_path.open("rb") as f:
        return tomllib.load(f)


def _parse_bool(val: Optional[str], default: bool) -> bool:
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    raw = _load_toml_config()

    branding_raw = dict(raw.get("branding", {}))
    if os.getenv("BRAND_NAME"):
        branding_raw["name"] = os.environ["BRAND_NAME"]
    if os.getenv("BRAND_SHORT_NAME"):
        branding_raw["short_name"] = os.environ["BRAND_SHORT_NAME"]
    if os.getenv("BRAND_TAGLINE"):
        branding_raw["tagline"] = os.environ["BRAND_TAGLINE"]
    if os.getenv("BRAND_TAGLINE_EN"):
        branding_raw["tagline_en"] = os.environ["BRAND_TAGLINE_EN"]
    if os.getenv("BRAND_FOOTER_NOTE"):
        branding_raw["footer_note"] = os.environ["BRAND_FOOTER_NOTE"]
    if os.getenv("BRAND_FOOTER_NOTE_EN"):
        branding_raw["footer_note_en"] = os.environ["BRAND_FOOTER_NOTE_EN"]
    if os.getenv("BRAND_LOGO_TEXT"):
        branding_raw["logo_text"] = os.environ["BRAND_LOGO_TEXT"]

    theme_raw = dict(raw.get("theme", {}))
    if os.getenv("THEME_BACKGROUND"):
        theme_raw["background"] = os.environ["THEME_BACKGROUND"]
    if os.getenv("THEME_FOREGROUND"):
        theme_raw["foreground"] = os.environ["THEME_FOREGROUND"]
    if os.getenv("THEME_ACCENT"):
        theme_raw["accent"] = os.environ["THEME_ACCENT"]

    seasonal_raw = dict(raw.get("seasonal", {}))
    if os.getenv("SEASONAL_ENABLED") is not None:
        seasonal_raw["enabled"] = _parse_bool(os.getenv("SEASONAL_ENABLED"), True)
    if os.getenv("SEASONAL_THEME"):
        candidate_season = os.environ["SEASONAL_THEME"].strip().lower()
        if candidate_season in {"none", "winter", "halloween", "summer"}:
            seasonal_raw["theme"] = candidate_season

    ranking_raw = dict(raw.get("ranking", {}))
    providers_raw = {
        key: ProviderConfig(**cfg)
        for key, cfg in raw.get("providers", {}).items()
    }

    cors_env = os.getenv("CORS_ORIGINS")
    cors_origins = (
        [o.strip() for o in cors_env.split(",") if o.strip()]
        if cors_env
        else [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
        ]
    )

    enable_demo = _parse_bool(os.getenv("ENABLE_DEMO_PROVIDER"), True)
    if "demo" in providers_raw:
        providers_raw["demo"].enabled = providers_raw["demo"].enabled and enable_demo

    return AppSettings(
        app_env=os.getenv("APP_ENV", "development"),
        api_host=os.getenv("API_HOST", "0.0.0.0"),
        api_port=int(os.getenv("API_PORT", "8000")),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        cors_origins=cors_origins,
        kodik_api_token=os.getenv("KODIK_API_TOKEN", "").strip(),
        shikimori_token=os.getenv("SHIKIMORI_TOKEN", "").strip(),
        shikimori_user_agent=os.getenv("SHIKIMORI_USER_AGENT", "GorlexAnimeProxy/1.0"),
        enable_demo_provider=enable_demo,
        branding=BrandingConfig(**branding_raw),
        theme=ThemeConfig(**theme_raw),
        seasonal=SeasonalConfig(**seasonal_raw),
        ranking=RankingConfig(**ranking_raw),
        providers=providers_raw,
    )


def clear_settings_cache() -> None:
    get_settings.cache_clear()
