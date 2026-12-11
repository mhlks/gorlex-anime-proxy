import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import type { AnimeSummary, GenreGroup, GenreItem } from "../types/anime";
import { isPopularQuery, normKey } from "../utils/text";

export interface SearchMeta {
  total: number;
  tookMs: number;
  activeQuery: string;
  activeGenres: string[];
  genreMode: "all" | "any";
}

export function useAnimeCatalog(onNavigateToList: () => void) {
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
  const [searchMeta, setSearchMeta] = useState<SearchMeta | null>(null);
  const [searchLoading, setSearchLoading] = useState(true);

  const activeSearchToken = useRef(0);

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
      onNavigateToList();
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
    [query, selectedGenres, genreMode, onNavigateToList]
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
          m ? { ...m, total: merged.length, tookMs: resp.took_ms } : m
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

  const handleClearGenresOnly = useCallback(
    (keepPanelOpen = true) => {
      setSelectedGenres([]);
      runSearch(query, [], genreMode, keepPanelOpen);
    },
    [query, genreMode, runSearch]
  );

  useEffect(() => {
    api
      .getGenres()
      .then((res) => {
        setFeaturedGenres(res.featured);
        setGenreGroups(res.groups);
        setAllGenres(res.genres);
      })
      .catch(() => {});

    runSearch("", [], "all", false);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  return {
    query,
    setQuery,
    preferredVoice,
    setPreferredVoice,
    minQuality,
    setMinQuality,
    featuredGenres,
    genreGroups,
    allGenres,
    selectedGenres,
    genreMode,
    showAllGenres,
    setShowAllGenres,
    results,
    hasMore,
    loadingMore,
    searchMeta,
    searchLoading,
    runSearch,
    loadMore,
    handleToggleGenre,
    handleGenreModeChange,
    handleClearAllFilters,
    handleClearGenresOnly,
  };
}
