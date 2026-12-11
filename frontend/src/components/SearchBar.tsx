import { Grid, Search, X } from "lucide-react";
import type { FormEvent } from "react";
import { POPULAR_VOICES } from "../constants/defaults";
import { TRANSLATIONS, type UiLang } from "../i18n/translations";
import type { GenreItem, SeasonalTheme } from "../types/anime";
import { WinterHeroEffects } from "./WinterHeroEffects";

interface SearchBarProps {
  lang: UiLang;
  season: SeasonalTheme;
  query: string;
  onQueryChange: (val: string) => void;
  onSubmit: (q?: string) => void;
  loading: boolean;
  preferredVoice: string;
  onPreferredVoiceChange: (v: string) => void;
  minQuality: number | null;
  onMinQualityChange: (q: number | null) => void;
  featuredGenres: GenreItem[];
  totalGenresCount: number;
  selectedGenres: GenreItem[];
  genreMode: "all" | "any";
  onGenreModeChange: (mode: "all" | "any") => void;
  onToggleGenre: (genre: GenreItem) => void;
  onClearAllFilters: () => void;
  onOpenAllGenres: () => void;
}

export function SearchBar({
  lang,
  season,
  query,
  onQueryChange,
  onSubmit,
  loading,
  preferredVoice,
  onPreferredVoiceChange,
  minQuality,
  onMinQualityChange,
  featuredGenres,
  totalGenresCount,
  selectedGenres,
  genreMode,
  onGenreModeChange,
  onToggleGenre,
  onClearAllFilters,
  onOpenAllGenres,
}: SearchBarProps) {
  const t = TRANSLATIONS[lang];
  const isWinter = season === "winter";

  const handleForm = (e: FormEvent) => {
    e.preventDefault();
    onSubmit();
  };

  const activeFiltersCount =
    selectedGenres.length +
    (preferredVoice ? 1 : 0) +
    (minQuality !== null ? 1 : 0);

  return (
    <section className={`search-hero ${isWinter ? "winter-snow-hero" : ""}`}>
      {isWinter && <WinterHeroEffects />}

      <div className="hero-top hero-content-layer">
        <div>
          <h1 className="hero-title">{t.heroTitle}</h1>
          <p className="hero-subtitle">{t.heroSubtitle}</p>
        </div>
      </div>

      <form className="search-form hero-content-layer" onSubmit={handleForm}>
        <div className={`search-input-wrap ${isWinter ? "winter-snow-input" : ""}`}>
          {isWinter && <span className="input-snow-ledge" aria-hidden="true" />}
          <Search size={18} className="search-icon" />
          <input
            type="text"
            className="search-input"
            value={query}
            onChange={(e) => onQueryChange(e.target.value)}
            placeholder={t.searchPlaceholder}
          />
          {query && (
            <button
              type="button"
              className="clear-input-btn"
              onClick={() => {
                onQueryChange("");
                onSubmit("");
              }}
              aria-label={t.clearSearch}
            >
              <X size={15} />
            </button>
          )}
        </div>
        <button type="submit" className="primary-btn" disabled={loading}>
          {loading ? (
            <span className="btn-loader-dots" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
          ) : (
            <Search size={16} />
          )}
          <span>{loading ? t.searchingBtn : t.searchBtn}</span>
        </button>
      </form>

      <div className="quick-row hero-content-layer">
        <div className="quick-chips">
          <span className="quick-label">{t.genresLabel}</span>
          {featuredGenres.map((g) => {
            const isSelected = selectedGenres.some(
              (sg) => sg.slug.toLowerCase() === g.slug.toLowerCase()
            );
            return (
              <button
                key={g.id}
                type="button"
                className={`quick-chip ${isSelected ? "active" : ""}`}
                onClick={() => onToggleGenre(g)}
              >
                <span>{g.title}</span>
                {isSelected && (
                  <span className="chip-hover-x" aria-hidden="true">
                    ×
                  </span>
                )}
              </button>
            );
          })}

          <button
            type="button"
            className={`quick-chip all-genres-chip ${
              activeFiltersCount > 0 ? "active" : ""
            }`}
            onClick={onOpenAllGenres}
            title={activeFiltersCount > 0 ? t.clearAllFilters : t.allGenres}
          >
            <Grid size={12} />
            <span>
              {activeFiltersCount > 0
                ? `${t.filtersCount}: ${activeFiltersCount}`
                : `${t.allGenres}${totalGenresCount > 0 ? ` (${totalGenresCount})` : ""}`}
            </span>
            {activeFiltersCount > 0 && (
              <span
                role="button"
                tabIndex={0}
                className="filters-clear-x"
                title={t.clearAllFilters}
                aria-label={t.clearAllFilters}
                onClick={(e) => {
                  e.stopPropagation();
                  onClearAllFilters();
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    e.stopPropagation();
                    onClearAllFilters();
                  }
                }}
              >
                <X size={12} />
              </span>
            )}
          </button>
        </div>

        <div className="filter-group">
          {selectedGenres.length > 1 && (
            <select
              className="select-pill"
              value={genreMode}
              onChange={(e) =>
                onGenreModeChange(e.target.value === "any" ? "any" : "all")
              }
              aria-label="Genre match mode"
            >
              <option value="all">{t.genreModeAll}</option>
              <option value="any">{t.genreModeAny}</option>
            </select>
          )}

          <select
            className="select-pill"
            value={preferredVoice}
            onChange={(e) => onPreferredVoiceChange(e.target.value)}
            aria-label={t.anyVoice}
          >
            {POPULAR_VOICES.map((v) => (
              <option key={v || "any"} value={v}>
                {v ? `${t.voicePrefix}: ${v}` : t.anyVoice}
              </option>
            ))}
          </select>

          <select
            className="select-pill"
            value={minQuality ?? ""}
            onChange={(e) =>
              onMinQualityChange(e.target.value ? Number(e.target.value) : null)
            }
            aria-label={t.anyQuality}
          >
            <option value="">{t.anyQuality}</option>
            <option value="1080">{t.fromQuality} 1080p (Full HD)</option>
            <option value="720">{t.fromQuality} 720p (HD)</option>
            <option value="480">{t.fromQuality} 480p (SD)</option>
          </select>
        </div>
      </div>
    </section>
  );
}
