from __future__ import annotations

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.config import BrandingConfig, SeasonalConfig, ThemeConfig


StreamKind = Literal["hls", "mp4", "iframe"]
ServerStatus = Literal["online", "degraded", "offline", "requires_token"]


class BrandingResponse(BaseModel):
    branding: BrandingConfig
    theme: ThemeConfig
    seasonal: SeasonalConfig = Field(default_factory=SeasonalConfig)


class QualityOption(BaseModel):
    label: str
    resolution: int
    url: str


class VoiceVariant(BaseModel):
    id: str
    name: str
    language: str = "ru"
    type: Literal["voice", "subtitles"] = "voice"


class EpisodeStream(BaseModel):
    episode_number: int
    title: Optional[str] = None
    stream_type: StreamKind = "hls"
    qualities: List[QualityOption] = Field(default_factory=list)
    default_url: str
    iframe_url: Optional[str] = None
    skip_opening: Optional[List[int]] = None
    skip_ending: Optional[List[int]] = None


class StreamOffer(BaseModel):
    offer_id: str
    provider_id: str
    provider_name: str
    provider_url: str
    stream_type: StreamKind = "hls"
    direct_to_origin: bool = True
    ping_probe_url: str
    server_ping_ms: Optional[float] = None
    server_status: ServerStatus = "online"
    episodes_count: int = 0
    available_episodes: List[int] = Field(default_factory=list)
    voices: List[VoiceVariant] = Field(default_factory=list)
    selected_voice: str = "Original"
    qualities: List[str] = Field(default_factory=list)
    max_quality: int = 720
    episodes_by_voice: Dict[str, List[EpisodeStream]] = Field(default_factory=dict)
    score: float = 0.0
    is_recommended: bool = False
    selection_reason: Optional[str] = None


class AnimeSummary(BaseModel):
    id: str
    title: str
    title_orig: Optional[str] = None
    title_en: Optional[str] = None
    year: Optional[int] = None
    kind: Optional[str] = None
    status: Optional[str] = None
    rating: Optional[float] = None
    total_episodes: Optional[int] = None
    poster_url: Optional[str] = None
    description: Optional[str] = None
    description_en: Optional[str] = None
    genres: List[str] = Field(default_factory=list)
    providers_matched: List[str] = Field(default_factory=list)
    best_quality: Optional[str] = None
    voices_preview: List[str] = Field(default_factory=list)
    offers_count: int = 0


class SeasonInfo(BaseModel):
    anime_id: str
    season_number: int
    title: str
    title_en: Optional[str] = None
    year: Optional[int] = None
    kind: Optional[str] = None
    relation: Optional[str] = None
    is_current: bool = False


class AnimeDetail(BaseModel):
    id: str
    title: str
    title_orig: Optional[str] = None
    title_en: Optional[str] = None
    year: Optional[int] = None
    kind: Optional[str] = None
    status: Optional[str] = None
    rating: Optional[float] = None
    total_episodes: Optional[int] = None
    poster_url: Optional[str] = None
    backdrop_url: Optional[str] = None
    description: Optional[str] = None
    description_en: Optional[str] = None
    genres: List[str] = Field(default_factory=list)
    providers_matched: List[str] = Field(default_factory=list)
    best_offer_id: Optional[str] = None
    offers: List[StreamOffer] = Field(default_factory=list)
    seasons: List[SeasonInfo] = Field(default_factory=list)


class SearchResponse(BaseModel):
    query: str
    genre: Optional[str] = None
    genres: List[str] = Field(default_factory=list)
    genre_mode: Literal["all", "any"] = "all"
    page: int = 1
    has_more: bool = False
    total: int
    took_ms: float
    results: List[AnimeSummary]
    provider_diagnostics: Dict[str, str] = Field(default_factory=dict)


class GenreItem(BaseModel):
    id: str
    title: str
    slug: str
    group_id: int = -2
    group_title: str = "Классические"
    yani_id: Optional[int] = None


class GenreGroup(BaseModel):
    id: int
    title: str


class GenresResponse(BaseModel):
    featured: List[GenreItem]
    groups: List[GenreGroup]
    genres: List[GenreItem]


class ProviderPingInfo(BaseModel):
    provider_id: str
    display_name: str
    language: str
    stream_type: str
    enabled: bool
    configured: bool
    status: ServerStatus
    server_ping_ms: Optional[float] = None
    probe_url: str
    base_url: str
    note: Optional[str] = None


class PingResponse(BaseModel):
    checked_at: str
    providers: List[ProviderPingInfo]


class SelectBestRequest(BaseModel):
    anime_id: str
    client_pings: Dict[str, Optional[float]] = Field(
        default_factory=dict,
        description="Map of provider_id or offer_id -> client-measured RTT in ms",
    )
    preferred_voice: Optional[str] = None
    min_quality: Optional[int] = None
    target_episode: Optional[int] = None


class SelectBestResponse(BaseModel):
    anime_id: str
    best_offer_id: Optional[str] = None
    reason: str
    ranked_offers: List[StreamOffer]
