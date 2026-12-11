import { useCallback, useEffect, useState } from "react";
import { api } from "./api/client";
import { AllGenresPanel } from "./components/AllGenresPanel";
import { AnimeGrid } from "./components/AnimeGrid";
import { AnimeWorkspace } from "./components/AnimeWorkspace";
import { Footer } from "./components/Footer";
import { Header } from "./components/Header";
import { SearchBar } from "./components/SearchBar";
import { TtySpinner } from "./components/TtySpinner";
import { useAnimeCatalog } from "./hooks/useAnimeCatalog";
import { useBranding } from "./hooks/useBranding";
import { useClientPing } from "./hooks/useClientPing";
import { TRANSLATIONS } from "./i18n/translations";
import type { ProviderPingInfo } from "./types/anime";

export function App() {
  const { lang, toggleLang, branding, activeSeason } = useBranding();
  const [providers, setProviders] = useState<ProviderPingInfo[]>([]);
  const [selectedAnimeId, setSelectedAnimeId] = useState<string | null>(null);

  const clearSelectedAnime = useCallback(() => {
    setSelectedAnimeId(null);
  }, []);

  const catalog = useAnimeCatalog(clearSelectedAnime);
  const { pings, isProbing, probeTargets } = useClientPing();
  const t = TRANSLATIONS[lang];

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

  useEffect(() => {
    refreshAllPings(false);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const headingLabel = (() => {
    const genreLabel =
      catalog.searchMeta?.activeGenres &&
      catalog.searchMeta.activeGenres.length > 0
        ? catalog.searchMeta.activeGenres.join(
            catalog.searchMeta.genreMode === "any" ? " / " : " + "
          )
        : null;
    if (catalog.searchMeta?.activeQuery && genreLabel) {
      return `${t.searchLabel} «${catalog.searchMeta.activeQuery}» · ${t.genresPrefix}: ${genreLabel}`;
    }
    if (genreLabel) {
      return `${t.genresPrefix}: ${genreLabel}`;
    }
    if (catalog.searchMeta?.activeQuery) {
      return `${t.searchResultsPrefix} «${catalog.searchMeta.activeQuery}»`;
    }
    return t.popularTitle;
  })();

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
        isDetailView={Boolean(selectedAnimeId)}
        onRefreshPing={() => refreshAllPings(true)}
        onGoHome={() => {
          setSelectedAnimeId(null);
          catalog.setShowAllGenres(false);
        }}
      />

      <main className="main-content">
        <div className="container">
          {selectedAnimeId ? (
            <AnimeWorkspace
              lang={lang}
              animeId={selectedAnimeId}
              preferredVoice={catalog.preferredVoice}
              minQuality={catalog.minQuality}
              pings={pings}
              isProbing={isProbing}
              probeTargets={probeTargets}
              onSelectSeason={(nextId) => setSelectedAnimeId(nextId)}
              onBack={() => setSelectedAnimeId(null)}
            />
          ) : catalog.showAllGenres ? (
            <AllGenresPanel
              lang={lang}
              groups={catalog.genreGroups}
              genres={catalog.allGenres}
              selectedGenres={catalog.selectedGenres}
              genreMode={catalog.genreMode}
              onGenreModeChange={(m) => catalog.handleGenreModeChange(m, true)}
              onToggleGenre={(g) => catalog.handleToggleGenre(g, true)}
              onClearGenres={() => catalog.handleClearGenresOnly(true)}
              onApplyAndBack={() => catalog.setShowAllGenres(false)}
            />
          ) : (
            <>
              <SearchBar
                lang={lang}
                season={activeSeason}
                query={catalog.query}
                onQueryChange={catalog.setQuery}
                onSubmit={(q) => catalog.runSearch(q)}
                loading={catalog.searchLoading}
                preferredVoice={catalog.preferredVoice}
                onPreferredVoiceChange={catalog.setPreferredVoice}
                minQuality={catalog.minQuality}
                onMinQualityChange={catalog.setMinQuality}
                featuredGenres={catalog.featuredGenres}
                totalGenresCount={catalog.allGenres.length}
                selectedGenres={catalog.selectedGenres}
                genreMode={catalog.genreMode}
                onGenreModeChange={(m) => catalog.handleGenreModeChange(m, false)}
                onToggleGenre={(g) => catalog.handleToggleGenre(g, false)}
                onClearAllFilters={catalog.handleClearAllFilters}
                onOpenAllGenres={() => catalog.setShowAllGenres(true)}
              />

              <div className="section-head">
                <h2 className="section-title">{headingLabel}</h2>
                {catalog.searchLoading ? (
                  <div className="search-timer-loader">
                    <TtySpinner size={14} color="var(--accent)" />
                    <span className="mono">{t.searchingTitles}</span>
                  </div>
                ) : catalog.searchMeta ? (
                  <span className="section-meta mono">
                    {catalog.results.length} {t.titlesUnit} ·{" "}
                    {catalog.searchMeta.tookMs} ms
                  </span>
                ) : null}
              </div>

              <AnimeGrid
                lang={lang}
                items={catalog.results}
                loading={catalog.searchLoading}
                loadingMore={catalog.loadingMore}
                hasMore={catalog.hasMore}
                onLoadMore={catalog.loadMore}
                onSelect={setSelectedAnimeId}
              />
            </>
          )}
        </div>
      </main>

      <Footer lang={lang} branding={branding} />
    </div>
  );
}

export default App;
