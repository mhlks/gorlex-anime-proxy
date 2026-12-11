import { Calendar, Film, Star } from "lucide-react";
import {
  pickDescription,
  pickTitle,
  TRANSLATIONS,
  type UiLang,
} from "../i18n/translations";
import type { AnimeDetail } from "../types/anime";
import { AnimePoster } from "./AnimePoster";

interface AnimeDetailSidebarProps {
  lang: UiLang;
  detail: AnimeDetail;
}

export function AnimeDetailSidebar({ lang, detail }: AnimeDetailSidebarProps) {
  const t = TRANSLATIONS[lang];
  const { primary, secondary } = pickTitle(detail, lang);
  const desc = pickDescription(detail, lang);

  return (
    <aside className="glass-panel detail-sidebar">
      <div className="detail-hero-row">
        <div className="detail-poster-wrap">
          <AnimePoster url={detail.poster_url} title={primary} />
        </div>

        <div className="detail-head-meta">
          <h2 className="detail-title">{primary}</h2>
          {secondary && <div className="detail-orig">{secondary}</div>}

          <div className="detail-stats-row">
            {detail.rating && (
              <span className="detail-stat detail-stat-rating">
                <Star size={13} fill="#ffd584" />
                {detail.rating.toFixed(1)}
              </span>
            )}
            {detail.year && (
              <span className="detail-stat">
                <Calendar size={13} />
                {detail.year}
              </span>
            )}
            {detail.total_episodes && (
              <span className="detail-stat">
                <Film size={13} />
                {detail.total_episodes} {t.epShort}
              </span>
            )}
          </div>
        </div>
      </div>

      {detail.genres.length > 0 && (
        <div className="genre-list">
          {detail.genres.map((g) => (
            <span key={g} className="genre-tag">
              {g}
            </span>
          ))}
        </div>
      )}

      {desc && <p className="detail-desc">{desc}</p>}
    </aside>
  );
}
