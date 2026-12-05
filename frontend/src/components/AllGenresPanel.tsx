import { ArrowLeft, Check, Search, Tag, X } from "lucide-react";
import { useMemo, useState } from "react";
import { TRANSLATIONS, type UiLang } from "../i18n/translations";
import type { GenreGroup, GenreItem } from "../types/anime";

interface AllGenresPanelProps {
  lang: UiLang;
  groups: GenreGroup[];
  genres: GenreItem[];
  selectedGenres: GenreItem[];
  genreMode: "all" | "any";
  onGenreModeChange: (mode: "all" | "any") => void;
  onToggleGenre: (genre: GenreItem) => void;
  onClearGenres: () => void;
  onApplyAndBack: () => void;
}

export function AllGenresPanel({
  lang,
  groups,
  genres,
  selectedGenres,
  genreMode,
  onGenreModeChange,
  onToggleGenre,
  onClearGenres,
  onApplyAndBack,
}: AllGenresPanelProps) {
  const t = TRANSLATIONS[lang];
  const [filter, setFilter] = useState("");

  const filteredByGroup = useMemo(() => {
    const q = filter.trim().toLowerCase();
    const list = q
      ? genres.filter((g) => g.title.toLowerCase().includes(q))
      : genres;

    const map = new Map<number, { title: string; items: GenreItem[] }>();
    for (const grp of groups) {
      map.set(grp.id, { title: grp.title, items: [] });
    }
    for (const item of list) {
      if (!map.has(item.group_id)) {
        map.set(item.group_id, { title: item.group_title, items: [] });
      }
      map.get(item.group_id)!.items.push(item);
    }
    return Array.from(map.entries())
      .map(([id, data]) => ({ id, ...data }))
      .filter((g) => g.items.length > 0);
  }, [groups, genres, filter]);

  return (
    <section className="glass-panel">
      <div className="genres-header-bar">
        <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
          <button
            type="button"
            className="back-btn"
            style={{ marginBottom: 0 }}
            onClick={onApplyAndBack}
          >
            <ArrowLeft size={15} />
            <span>
              {selectedGenres.length > 0
                ? `${t.showSelected} (${selectedGenres.length})`
                : t.backToCatalog}
            </span>
          </button>
          <div>
            <h2 style={{ margin: 0, fontSize: 20, fontWeight: 800 }}>
              {t.allGenresTitle} ({genres.length})
            </h2>
            <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 2 }}>
              {t.allGenresSubtitle}
            </div>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
          <select
            className="select-pill"
            value={genreMode}
            onChange={(e) =>
              onGenreModeChange(e.target.value === "any" ? "any" : "all")
            }
            aria-label={t.matchAll}
          >
            <option value="all">{t.matchAll}</option>
            <option value="any">{t.matchAny}</option>
          </select>

          {selectedGenres.length > 0 && (
            <button
              type="button"
              className="quick-chip active"
              onClick={onClearGenres}
            >
              <X size={13} />
              <span>
                {t.resetBtn} ({selectedGenres.length})
              </span>
            </button>
          )}

          <div className="search-input-wrap" style={{ maxWidth: 260, minWidth: 190 }}>
            <Search size={15} className="search-icon" />
            <input
              type="text"
              className="search-input"
              style={{ height: 40, fontSize: 13 }}
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              placeholder={t.filterGenresPlaceholder}
            />
          </div>
        </div>
      </div>

      <div className="genres-groups-stack">
        {filteredByGroup.map((grp) => (
          <div key={grp.id} className="genre-category-block">
            <h3 className="genre-category-title">
              <Tag size={14} color="var(--accent)" />
              <span>{grp.title}</span>
              <span className="mono" style={{ fontSize: 11, color: "var(--muted)" }}>
                ({grp.items.length})
              </span>
            </h3>
            <div className="genre-grid">
              {grp.items.map((g) => {
                const isActive = selectedGenres.some(
                  (sg) => sg.slug.toLowerCase() === g.slug.toLowerCase()
                );
                return (
                  <button
                    key={g.id + g.title}
                    type="button"
                    className={`genre-card-btn ${isActive ? "active" : ""}`}
                    onClick={() => onToggleGenre(g)}
                  >
                    <span
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: 6,
                      }}
                    >
                      <span>{g.title}</span>
                      {isActive && <Check size={14} />}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        ))}

        {!filteredByGroup.length && (
          <div className="empty-state">{t.noGenresFound}</div>
        )}
      </div>
    </section>
  );
}
