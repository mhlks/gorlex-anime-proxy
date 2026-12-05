import type {
  AnimeDetail,
  BrandingResponse,
  GenresResponse,
  PingResponse,
  SearchResponse,
  SelectBestResponse,
} from "../types/anime";

const API_BASE = import.meta.env.VITE_API_BASE || "";

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${API_BASE}${url}`, init);
  if (!resp.ok) {
    const text = await resp.text().catch(() => "");
    throw new Error(text || `HTTP ${resp.status}`);
  }
  return (await resp.json()) as T;
}

export const api = {
  getBranding: () => requestJson<BrandingResponse>("/api/branding"),

  getPing: (force = false) =>
    requestJson<PingResponse>(`/api/ping?force=${force ? "true" : "false"}`),

  getGenres: () => requestJson<GenresResponse>("/api/genres"),

  searchAnime: (
    q: string,
    options?: {
      limit?: number;
      page?: number;
      genres?: string[];
      genreMode?: "all" | "any";
    }
  ) => {
    const params = new URLSearchParams();
    params.set("q", q);
    params.set("limit", String(options?.limit ?? 12));
    params.set("page", String(options?.page ?? 1));
    if (options?.genres && options.genres.length > 0) {
      params.set("genre", options.genres.join(","));
      params.set("genre_mode", options.genreMode ?? "all");
    }
    return requestJson<SearchResponse>(`/api/search?${params.toString()}`);
  },

  getAnimeDetail: (animeId: string) =>
    requestJson<AnimeDetail>(`/api/anime/${encodeURIComponent(animeId)}`),

  selectBest: (payload: {
    anime_id: string;
    client_pings: Record<string, number | null>;
    preferred_voice?: string | null;
    min_quality?: number | null;
    target_episode?: number | null;
  }) =>
    requestJson<SelectBestResponse>("/api/select-best", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
};

/**
 * Measures real Client Browser -> Origin CDN round-trip time (RTT) directly,
 * without passing traffic through our FastAPI proxy.
 * Uses mode: 'no-cors' so opaque responses from third-party CDNs still yield
 * accurate TCP/TLS/HTTP connection + response timing.
 */
export async function measureBrowserRtt(
  probeUrl: string,
  timeoutMs = 3200
): Promise<number | null> {
  if (!probeUrl || probeUrl.startsWith("local://")) {
    return null;
  }

  const sep = probeUrl.includes("?") ? "&" : "?";
  const target = `${probeUrl}${sep}_gp=${Date.now()}`;
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);

  const started = performance.now();
  try {
    await fetch(target, {
      method: "GET",
      mode: "no-cors",
      cache: "no-store",
      signal: controller.signal,
    });
    const elapsed = Math.round(performance.now() - started);
    return Math.max(1, elapsed);
  } catch {
    return null;
  } finally {
    window.clearTimeout(timer);
  }
}
