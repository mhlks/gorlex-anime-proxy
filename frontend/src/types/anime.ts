export type StreamKind = "hls" | "mp4" | "iframe";
export type ServerStatus = "online" | "degraded" | "offline" | "requires_token";
export type SeasonalTheme = "none" | "winter" | "halloween" | "summer";

export interface SeasonalConfig {
  enabled: boolean;
  theme: SeasonalTheme;
}

export interface ThemeConfig {
  background: string;
  foreground: string;
  accent: string;
  surface: string;
  surface_elevated: string;
  border: string;
}

export interface BrandingConfig {
  name: string;
  short_name: string;
  tagline: string;
  tagline_en?: string;
  logo_text: string;
  footer_note: string;
  footer_note_en?: string;
  default_language: string;
}

export interface BrandingResponse {
  branding: BrandingConfig;
  theme: ThemeConfig;
  seasonal?: SeasonalConfig;
}

export interface QualityOption {
  label: string;
  resolution: number;
  url: string;
}

export interface VoiceVariant {
  id: string;
  name: string;
  language: string;
  type: "voice" | "subtitles";
}

export interface EpisodeStream {
  episode_number: number;
  title?: string | null;
  stream_type: StreamKind;
  qualities: QualityOption[];
  default_url: string;
  iframe_url?: string | null;
  skip_opening?: number[] | null;
  skip_ending?: number[] | null;
}

export interface StreamOffer {
  offer_id: string;
  provider_id: string;
  provider_name: string;
  provider_url: string;
  stream_type: StreamKind;
  direct_to_origin: boolean;
  ping_probe_url: string;
  server_ping_ms: number | null;
  server_status: ServerStatus;
  episodes_count: number;
  available_episodes: number[];
  voices: VoiceVariant[];
  selected_voice: string;
  qualities: string[];
  max_quality: number;
  episodes_by_voice: Record<string, EpisodeStream[]>;
  score: number;
  is_recommended: boolean;
  selection_reason?: string | null;
}

export interface AnimeSummary {
  id: string;
  title: string;
  title_orig?: string | null;
  title_en?: string | null;
  year?: number | null;
  kind?: string | null;
  status?: string | null;
  rating?: number | null;
  total_episodes?: number | null;
  poster_url?: string | null;
  description?: string | null;
  description_en?: string | null;
  genres: string[];
  providers_matched: string[];
  best_quality?: string | null;
  voices_preview: string[];
  offers_count: number;
}

export interface SeasonInfo {
  anime_id: string;
  season_number: number;
  title: string;
  title_en?: string | null;
  year?: number | null;
  kind?: string | null;
  relation?: string | null;
  is_current: boolean;
}

export interface AnimeDetail {
  id: string;
  title: string;
  title_orig?: string | null;
  title_en?: string | null;
  year?: number | null;
  kind?: string | null;
  status?: string | null;
  rating?: number | null;
  total_episodes?: number | null;
  poster_url?: string | null;
  backdrop_url?: string | null;
  description?: string | null;
  description_en?: string | null;
  genres: string[];
  providers_matched: string[];
  best_offer_id?: string | null;
  offers: StreamOffer[];
  seasons: SeasonInfo[];
}

export interface SearchResponse {
  query: string;
  genre?: string | null;
  genres: string[];
  genre_mode: "all" | "any";
  page: number;
  has_more: boolean;
  total: number;
  took_ms: number;
  results: AnimeSummary[];
  provider_diagnostics: Record<string, string>;
}

export interface GenreItem {
  id: string;
  title: string;
  slug: string;
  group_id: number;
  group_title: string;
  yani_id?: number | null;
}

export interface GenreGroup {
  id: number;
  title: string;
}

export interface GenresResponse {
  featured: GenreItem[];
  groups: GenreGroup[];
  genres: GenreItem[];
}

export interface ProviderPingInfo {
  provider_id: string;
  display_name: string;
  language: string;
  stream_type: string;
  enabled: boolean;
  configured: boolean;
  status: ServerStatus;
  server_ping_ms: number | null;
  probe_url: string;
  base_url: string;
  note?: string | null;
}

export interface PingResponse {
  checked_at: string;
  providers: ProviderPingInfo[];
}

export interface SelectBestResponse {
  anime_id: string;
  best_offer_id: string | null;
  reason: string;
  ranked_offers: StreamOffer[];
}

export interface ClientPingMeasurement {
  key: string;
  rttMs: number | null;
  source: "client" | "proxy" | "failed";
}
