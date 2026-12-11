import { TRANSLATIONS, type UiLang } from "../i18n/translations";
import type { SeasonInfo } from "../types/anime";

interface SeasonsBarProps {
  lang: UiLang;
  seasons: SeasonInfo[];
  onSelectSeason: (animeId: string) => void;
}

export function SeasonsBar({ lang, seasons, onSelectSeason }: SeasonsBarProps) {
  const t = TRANSLATIONS[lang];

  if (seasons.length <= 1) {
    return null;
  }

  return (
    <div className="glass-panel seasons-bar">
      <div className="seasons-bar-title">
        {t.seasonsTitle} ({seasons.length})
      </div>
      <div className="seasons-chips">
        {seasons.map((s) => {
          const sTitle = lang === "en" ? s.title_en || s.title : s.title;
          return (
            <button
              key={s.anime_id + s.season_number}
              type="button"
              className={`season-btn ${s.is_current ? "active" : ""}`}
              title={sTitle}
              onClick={() => {
                if (!s.is_current) {
                  onSelectSeason(s.anime_id);
                }
              }}
            >
              <span className="season-num">
                {t.seasonWord} {s.season_number}
              </span>
              <span className="season-sub">
                {sTitle}
                {s.year ? ` (${s.year})` : ""}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
