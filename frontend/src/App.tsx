import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api/client";
import { AllGenresPanel } from "./components/AllGenresPanel";
import { AnimeGrid } from "./components/AnimeGrid";
import { AnimeWorkspace } from "./components/AnimeWorkspace";
import { Header } from "./components/Header";
import { SearchBar } from "./components/SearchBar";
import { TtySpinner } from "./components/TtySpinner";
import { useClientPing } from "./hooks/useClientPing";
import { TRANSLATIONS, type UiLang } from "./i18n/translations";
import type {
  AnimeSummary,
  BrandingConfig,
  GenreGroup,
  GenreItem,
  ProviderPingInfo,
  SeasonalConfig,
  SeasonalTheme,
  ThemeConfig,
} from "./types/anime";

const DEFAULT_BRANDING: BrandingConfig = {
  name: "gorlex-anime-proxy",
  short_name: "GORLEX",
  tagline: "Умный прокси-навигатор с прямым стримингом от первоисточника",
  tagline_en: "Smart anime proxy with direct-to-origin streaming",
  logo_text: "✦",
  footer_note: "Видеопоток идет напрямую: Клиент → Сервер первоисточника",
  footer_note_en: "Direct video stream: Client → Origin Server",
  default_language: "ru",
};

const DEFAULT_THEME: ThemeConfig = {
  background: "#4D3443",
  foreground: "#F2E6EA",
  accent: "#C98A9A",
  surface: "#3F2936",
  surface_elevated: "#5A3D4F",
  border: "#704E63",
};

const DEFAULT_SEASONAL: SeasonalConfig = {
  enabled: true,
  theme: "winter",
};

function applyThemeCss(theme: ThemeConfig) {
  const root = document.documentElement;
  root.style.setProperty("--bg", theme.background);
  root.style.setProperty("--fg", theme.foreground);
  root.style.setProperty("--accent", theme.accent);
  root.style.setProperty("--surface", theme.surface);
  root.style.setProperty("--surface-elevated", theme.surface_elevated);
  root.style.setProperty("--border", theme.border);
}

function updateThemedFavicon(theme: ThemeConfig, season: SeasonalTheme = "none") {
  const isWinter = season === "winter";
  const viewBox = isWinter ? "0 -18 120 138" : "0 0 120 120";
  const winterHat = isWinter
    ? `<g transform="translate(0, -1)"><path d="M30 14 C36 -10, 66 -18, 88 -4 C96 2, 99 10, 96 14 L84 15 C74 8, 44 8, 30 14 Z" fill="${theme.accent}" stroke="#22121C" stroke-width="2.4" stroke-linejoin="round"/><rect x="25" y="8" width="64" height="13" rx="6.5" transform="rotate(-4 57 14)" fill="${theme.foreground}" stroke="#22121C" stroke-width="2.3"/><circle cx="97" cy="11" r="8.5" fill="${theme.foreground}" stroke="#22121C" stroke-width="2.3"/></g>`
    : "";
  const svg = `<svg width="120" height="120" viewBox="${viewBox}" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="60" cy="60" r="56" fill="${theme.accent}"/><circle cx="60" cy="60" r="53" stroke="#22121C" stroke-width="2.5"/><circle cx="60" cy="60" r="49" stroke="#22121C" stroke-width="1.2" opacity="0.7"/><path d="M35 28 C46 23, 74 23, 85 28 L89 44 L83 62 L71 78 L60 82 L49 78 L37 62 L31 44 Z" fill="#22121C" stroke="${theme.foreground}" stroke-width="1.2" stroke-opacity="0.22"/><path d="M60 25 L60 58" stroke="${theme.accent}" stroke-width="1.6" stroke-linecap="round"/><path d="M40 42 L51 44 L48 52 L39 50 Z" fill="${theme.accent}"/><path d="M80 42 L69 44 L72 52 L81 50 Z" fill="${theme.accent}"/><path d="M55 61 L59 57 L60 63 Z" fill="${theme.accent}"/><path d="M65 61 L61 57 L60 63 Z" fill="${theme.accent}"/><path d="M36 62 L44 77 L60 83 L76 77 L84 62 L79 70 L74 64 L70 72 L65 65 L60 73 L55 65 L50 72 L46 64 L41 70 Z" fill="#22121C"/><path d="M41 64 L44 71 L47 64 L50 72 L53 65 L57 73 L60 66 L63 73 L67 65 L70 72 L73 64 L76 71 L79 64" stroke="${theme.accent}" stroke-width="1.8" stroke-linejoin="round"/><g stroke="#22121C" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M18 52 L24 48 L27 56 L21 59 L23 54"/><rect x="20" y="65" width="7" height="7" transform="rotate(-20 23.5 68.5)"/><path d="M29 81 L35 77 L38 83 L32 87 Z"/><path d="M96 49 L102 52 L99 59 L93 56 Z"/><rect x="92" y="65" width="7" height="7" transform="rotate(20 95.5 68.5)"/><path d="M82 82 L88 78 L91 84 L85 88 Z"/></g>${winterHat}</svg>`;
  const encoded = `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
  let link = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
  if (!link) {
    link = document.createElement("link");
    link.rel = "icon";
    document.head.appendChild(link);
  }
  link.type = "image/svg+xml";
  link.href = encoded;
}

function normKey(title: string): string {
  return title
    .toLowerCase()
    .replace(/ё/g, "е")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
}

function isPopularQuery(q: string): boolean {
  const n = q.trim().toLowerCase();
  return !n || n === "popular" || n === "популярное";
}

export function App() {
  const [lang, setLang] = useState<UiLang>(() => {
    const saved = window.localStorage.getItem("gorlex_lang");
    return saved === "en" ? "en" : "ru";
  });
  const [branding, setBranding] = useState<BrandingConfig>(DEFAULT_BRANDING);
  const [seasonal, setSeasonal] = useState<SeasonalConfig>(DEFAULT_SEASONAL);
  const [providers, setProviders] = useState<ProviderPingInfo[]>([]);
  const [query, setQuery] = useState("");
  const [preferredVoice, setPreferredVoice] = useState("");
  const [minQuality, setMinQuality] = useState<number | null>(null);

  const [featuredGenres, setFeaturedGenres] = useState<GenreItem[]>([]);
  const [genreGroups, setGenreGroups] = useState<GenreGroup[]>([]);
  const [allGenres, setAllGenres] = useState<GenreItem[]>([]);
  const [selectedGenres, setSelectedGenres] = useState<GenreItem[]>([]);
  const [genreMode, setGenreMode] = useState<"all" | "any">("all");
  const [showAllGenres, setShowAllGenres] = useState(false);

  const [results, setResults] = useState<AnimeSummary[]>([]);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);

  const [searchMeta, setSearchMeta] = useState<{
    total: number;
    tookMs: number;
    activeQuery: string;
    activeGenres: string[];
    genreMode: "all" | "any";
  } | null>(null);
  const [searchLoading, setSearchLoading] = useState(true);
  const [selectedAnimeId, setSelectedAnimeId] = useState<string | null>(null);

  const activeSearchToken = useRef(0);
  const { pings, isProbing, probeTargets } = useClientPing();
  const t = TRANSLATIONS[lang];

  const toggleLang = useCallback(() => {
    setLang((prev) => {
      const next: UiLang = prev === "ru" ? "en" : "ru";
      window.localStorage.setItem("gorlex_lang", next);
      document.documentElement.lang = next;
      return next;
    });
  }, []);

  const refreshAllPings = useCallback(
    async (force = false) => {
      try {
        const pingData = await api.getPing(force);
        setProviders(pingData.providers);
        await probeTargets(
          pingData.providers.map((p) => ({
            key: p.provider_id,
            probeUrl: p.probe_url,
            fallbackMs: p.server_ping_ms,
            skipProbe: !p.enabled || !p.configured,
          }))
        );
      } catch {
        // Ignore transient startup error
      }
    },
    [probeTargets]
  );

  const runSearch = useCallback(
    async (
      overrideQuery?: string,
      overrideGenres?: GenreItem[],
      overrideMode?: "all" | "any",
      keepPanelOpen = false
    ) => {
      const rawQ = (overrideQuery !== undefined ? overrideQuery : query).trim();
      const effectiveQ = isPopularQuery(rawQ) ? "" : rawQ;
      const gList = overrideGenres !== undefined ? overrideGenres : selectedGenres;
      const gMode = overrideMode !== undefined ? overrideMode : genreMode;

      const token = ++activeSearchToken.current;
      setSelectedAnimeId(null);
      if (!keepPanelOpen) {
        setShowAllGenres(false);
      }
      setSearchLoading(true);
      setPage(1);
      setHasMore(false);

      try {
        const resp = await api.searchAnime(effectiveQ || "popular", {
          limit: 12,
          page: 1,
          genres: gList.map((g) => g.slug),
          genreMode: gMode,
        });
        if (token !== activeSearchToken.current) return;
        setResults(resp.results);
        setHasMore(resp.has_more);
        setSearchMeta({
          total: resp.results.length,
          tookMs: resp.took_ms,
          activeQuery: effectiveQ,
          activeGenres: resp.genres.length ? resp.genres : gList.map((g) => g.title),
          genreMode: resp.genre_mode || gMode,
        });
      } catch {
        if (token !== activeSearchToken.current) return;
        setResults([]);
        setHasMore(false);
      } finally {
        if (token === activeSearchToken.current) {
          setSearchLoading(false);
        }
      }
    },
    [query, selectedGenres, genreMode]
  );

  const loadMore = useCallback(async () => {
    if (searchLoading || loadingMore || !hasMore) return;
    const nextPage = page + 1;
    const rawQ = query.trim();
    const effectiveQ = isPopularQuery(rawQ) ? "" : rawQ;
    const token = activeSearchToken.current;
    setLoadingMore(true);

    try {
      const resp = await api.searchAnime(effectiveQ || "popular", {
        limit: 12,
        page: nextPage,
        genres: selectedGenres.map((g) => g.slug),
        genreMode,
      });
      if (token !== activeSearchToken.current) return;

      setResults((prev) => {
        const seenIds = new Set(prev.map((x) => x.id));
        const seenTitles = new Set(prev.map((x) => normKey(x.title)));
        const fresh = resp.results.filter((item) => {
          const nk = normKey(item.title);
          if (seenIds.has(item.id) || (nk && seenTitles.has(nk))) {
            return false;
          }
          seenIds.add(item.id);
          if (nk) seenTitles.add(nk);
          return true;
        });
        const merged = [...prev, ...fresh];
        setSearchMeta((m) =>
          m
            ? {
                ...m,
                total: merged.length,
                tookMs: resp.took_ms,
              }
            : m
        );
        return merged;
      });
      setPage(nextPage);
      setHasMore(resp.has_more && resp.results.length > 0);
    } catch {
      setHasMore(false);
    } finally {
      setLoadingMore(false);
    }
  }, [searchLoading, loadingMore, hasMore, page, query, selectedGenres, genreMode]);

  const handleToggleGenre = useCallback(
    (genreItem: GenreItem, keepPanelOpen = false) => {
      setSelectedGenres((prev) => {
        const exists = prev.some(
          (g) => g.slug.toLowerCase() === genreItem.slug.toLowerCase()
        );
        const next = exists
          ? prev.filter((g) => g.slug.toLowerCase() !== genreItem.slug.toLowerCase())
          : [...prev, genreItem];
        runSearch(query, next, genreMode, keepPanelOpen);
        return next;
      });
    },
    [query, genreMode, runSearch]
  );

  const handleGenreModeChange = useCallback(
    (nextMode: "all" | "any", keepPanelOpen = false) => {
      setGenreMode(nextMode);
      if (selectedGenres.length > 0) {
        runSearch(query, selectedGenres, nextMode, keepPanelOpen);
      }
    },
    [query, selectedGenres, runSearch]
  );

  const handleClearAllFilters = useCallback(() => {
    setSelectedGenres([]);
    setPreferredVoice("");
    setMinQuality(null);
    runSearch(query, [], genreMode, false);
  }, [query, genreMode, runSearch]);

  useEffect(() => {
    api
      .getBranding()
      .then((res) => {
        const nextSeasonal = res.seasonal || DEFAULT_SEASONAL;
        const resolvedSeason: SeasonalTheme = nextSeasonal.enabled
          ? nextSeasonal.theme
          : "none";
        setBranding(res.branding);
        setSeasonal(nextSeasonal);
        applyThemeCss(res.theme);
        updateThemedFavicon(res.theme, resolvedSeason);
        document.title = `${res.branding.name} — Direct Anime Proxy`;
        if (!window.localStorage.getItem("gorlex_lang") && res.branding.default_language === "en") {
          setLang("en");
          document.documentElement.lang = "en";
        }
      })
      .catch(() => {
        applyThemeCss(DEFAULT_THEME);
        updateThemedFavicon(DEFAULT_THEME, DEFAULT_SEASONAL.theme);
      });

    api
      .getGenres()
      .then((res) => {
        setFeaturedGenres(res.featured);
        setGenreGroups(res.groups);
        setAllGenres(res.genres);
      })
      .catch(() => {});

    refreshAllPings(false);
    runSearch("", [], "all", false);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const headingLabel = (() => {
    const genreLabel =
      searchMeta?.activeGenres && searchMeta.activeGenres.length > 0
        ? `${searchMeta.activeGenres.join(searchMeta.genreMode === "any" ? " / " : " + ")}`
        : null;
    if (searchMeta?.activeQuery && genreLabel) {
      return `${t.searchLabel} «${searchMeta.activeQuery}» · ${t.genresPrefix}: ${genreLabel}`;
    }
    if (genreLabel) {
      return `${t.genresPrefix}: ${genreLabel}`;
    }
    if (searchMeta?.activeQuery) {
      return `${t.searchResultsPrefix} «${searchMeta.activeQuery}»`;
    }
    return t.popularTitle;
  })();

  const footerNote =
    lang === "en"
      ? branding.footer_note_en || branding.footer_note
      : branding.footer_note;

  const activeSeason: SeasonalTheme = seasonal.enabled ? seasonal.theme : "none";

  return (
    <div className="app-shell" data-season={activeSeason}>
      <Header
        branding={branding}
        season={activeSeason}
        lang={lang}
        onToggleLang={toggleLang}
        providers={providers}
        clientPings={pings}
        isProbing={isProbing}
        onRefreshPing={() => refreshAllPings(true)}
        onGoHome={() => {
          setSelectedAnimeId(null);
          setShowAllGenres(false);
        }}
      />

      <main className="main-content">
        <div className="container">
          {selectedAnimeId ? (
            <AnimeWorkspace
              lang={lang}
              animeId={selectedAnimeId}
              preferredVoice={preferredVoice}
              minQuality={minQuality}
              pings={pings}
              isProbing={isProbing}
              probeTargets={probeTargets}
              onSelectSeason={(nextId) => setSelectedAnimeId(nextId)}
              onBack={() => setSelectedAnimeId(null)}
            />
          ) : showAllGenres ? (
            <AllGenresPanel
              lang={lang}
              groups={genreGroups}
              genres={allGenres}
              selectedGenres={selectedGenres}
              genreMode={genreMode}
              onGenreModeChange={(m) => handleGenreModeChange(m, true)}
              onToggleGenre={(g) => handleToggleGenre(g, true)}
              onClearGenres={() => {
                setSelectedGenres([]);
                runSearch(query, [], genreMode, true);
              }}
              onApplyAndBack={() => setShowAllGenres(false)}
            />
          ) : (
            <>
              <SearchBar
                lang={lang}
                season={activeSeason}
                query={query}
                onQueryChange={setQuery}
                onSubmit={(q) => runSearch(q)}
                loading={searchLoading}
                preferredVoice={preferredVoice}
                onPreferredVoiceChange={setPreferredVoice}
                minQuality={minQuality}
                onMinQualityChange={setMinQuality}
                featuredGenres={featuredGenres}
                totalGenresCount={allGenres.length}
                selectedGenres={selectedGenres}
                genreMode={genreMode}
                onGenreModeChange={(m) => handleGenreModeChange(m, false)}
                onToggleGenre={(g) => handleToggleGenre(g, false)}
                onClearAllFilters={handleClearAllFilters}
                onOpenAllGenres={() => setShowAllGenres(true)}
              />

              <div className="section-head">
                <h2 className="section-title">{headingLabel}</h2>
                {searchLoading ? (
                  <div className="search-timer-loader">
                    <TtySpinner size={14} color="var(--accent)" />
                    <span className="mono">{t.searchingTitles}</span>
                  </div>
                ) : searchMeta ? (
                  <span className="section-meta mono">
                    {results.length} {t.titlesUnit} · {searchMeta.tookMs} ms
                  </span>
                ) : null}
              </div>

              <AnimeGrid
                lang={lang}
                items={results}
                loading={searchLoading}
                loadingMore={loadingMore}
                hasMore={hasMore}
                onLoadMore={loadMore}
                onSelect={setSelectedAnimeId}
              />
            </>
          )}
        </div>
      </main>

      <footer className="site-footer">
        <div className="container footer-inner">
          <span>
            <strong>{branding.name}</strong> — {footerNote}
          </span>
          <span className="mono">Made with &lt;3</span>
        </div>
      </footer>
    </div>
  );
}

export default App;
