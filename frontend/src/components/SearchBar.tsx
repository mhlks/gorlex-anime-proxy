import { Grid, Search, X } from "lucide-react";
import type { CSSProperties, FormEvent } from "react";
import { TRANSLATIONS, type UiLang } from "../i18n/translations";
import type { GenreItem, SeasonalTheme } from "../types/anime";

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

const POPULAR_VOICES = [
  "",
  "AniLiberty",
  "SHIZA Project",
  "AniDUB",
  "Dream Cast",
  "Студийная Банда",
  "Subtitles (EN)",
];

// Deterministic snowflake particles so renders are stable and silky smooth
const SNOWFLAKES = Array.from({ length: 28 }, (_, idx) => {
  const left = ((idx * 37 + 11) % 96) + 2;
  const size = 2.5 + ((idx * 17) % 4);
  const duration = 5.5 + ((idx * 13) % 6);
  const delay = -((idx * 1.35) % 10);
  const drift = ((idx % 2 === 0 ? 1 : -1) * (8 + ((idx * 7) % 14)));
  const opacity = 0.28 + ((idx * 19) % 45) / 100;
  const isCrystal = idx % 5 === 0;
  return { id: idx, left, size, duration, delay, drift, opacity, isCrystal };
});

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
      {isWinter && (
        <>
          <div className="hero-snowfall" aria-hidden="true">
            {SNOWFLAKES.map((flake) => (
              <span
                key={flake.id}
                className={`snow-particle ${flake.isCrystal ? "crystal" : ""}`}
                style={
                  {
                    left: `${flake.left}%`,
                    width: flake.isCrystal ? "auto" : `${flake.size}px`,
                    height: flake.isCrystal ? "auto" : `${flake.size}px`,
                    fontSize: flake.isCrystal ? `${flake.size + 5}px` : undefined,
                    animationDuration: `${flake.duration}s`,
                    animationDelay: `${flake.delay}s`,
                    opacity: flake.opacity,
                    "--drift": `${flake.drift}px`,
                  } as CSSProperties
                }
              >
                {flake.isCrystal ? "❄" : ""}
              </span>
            ))}
          </div>

          <div className="winter-frost-corners" aria-hidden="true" />

          <div className="winter-snow-cap" aria-hidden="true">
            <svg viewBox="0 0 1000 18" preserveAspectRatio="none" className="snow-cap-svg">
              <path
                d="M0,0 L1000,0 L1000,7 C950,14 910,4 855,9 C800,15 745,5 690,10 C635,16 580,4 520,9 C460,14 405,4 345,10 C285,15 225,5 170,9 C110,14 55,5 0,8 Z"
                fill="rgba(242, 230, 234, 0.86)"
              />
            </svg>
          </div>
        </>
      )}

      <div className="hero-top hero-content-layer">
        <div>
          <h1 className="hero-title">{t.heroTitle}</h1>
          <p className="hero-subtitle">{t.heroSubtitle}</p>
        </div>
      </div>

      <form className="search-form hero-content-layer" onSubmit={handleForm}>
        <div className={`search-input-wrap ${isWinter ? "winter-snow-input" : ""}`}>
          {isWinter && (
            <span className="input-snow-ledge" aria-hidden="true" />
          )}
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
          <span style={{ fontSize: 12, color: "var(--muted)" }}>
            {t.genresLabel}
          </span>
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
