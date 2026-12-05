import { Layers, Play, Star } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { pickTitle, TRANSLATIONS, type UiLang } from "../i18n/translations";
import type { AnimeSummary } from "../types/anime";
import { TtySpinner } from "./TtySpinner";

interface AnimeGridProps {
  lang: UiLang;
  items: AnimeSummary[];
  loading: boolean;
  loadingMore: boolean;
  hasMore: boolean;
  onLoadMore: () => void;
  onSelect: (animeId: string) => void;
}

function Poster({ url, title }: { url?: string | null; title: string }) {
  const [failed, setFailed] = useState(false);

  if (!url || failed) {
    return <div className="poster-fallback">{title}</div>;
  }

  return (
    <img
      src={url}
      alt={title}
      className="poster-img"
      loading="lazy"
      onError={() => setFailed(true)}
    />
  );
}

export function AnimeGrid({
  lang,
  items,
  loading,
  loadingMore,
  hasMore,
  onLoadMore,
  onSelect,
}: AnimeGridProps) {
  const t = TRANSLATIONS[lang];
  const sentinelRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = sentinelRef.current;
    if (!el || !hasMore || loading || loadingMore) return;

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting) {
          onLoadMore();
        }
      },
      { rootMargin: "320px" }
    );

    observer.observe(el);
    return () => observer.disconnect();
  }, [hasMore, loading, loadingMore, onLoadMore]);

  if (loading) {
    return (
      <div className="skeleton-grid">
        {Array.from({ length: 8 }).map((_, i) => (
          <div key={i} className="skeleton-card" />
        ))}
      </div>
    );
  }

  if (!items.length) {
    return <div className="empty-state">{t.emptyResults}</div>;
  }

  return (
    <>
      <div className="anime-grid">
        {items.map((item) => {
          const { primary, secondary } = pickTitle(item, lang);
          return (
            <button
              key={item.id}
              type="button"
              className="anime-card"
              onClick={() => onSelect(item.id)}
            >
              <div className="poster-box">
                <Poster url={item.poster_url} title={primary} />
                <div className="poster-overlay">
                  <div className="card-badges-top">
                    {item.rating ? (
                      <span className="badge badge-rating">
                        <Star size={11} fill="#ffd584" />
                        {item.rating.toFixed(1)}
                      </span>
                    ) : (
                      <span />
                    )}

                    {item.best_quality && (
                      <span className="badge badge-quality">
                        {item.best_quality}
                      </span>
                    )}
                  </div>

                  <div className="card-badges-top">
                    <span className="badge badge-muted">
                      <Layers size={11} />
                      {item.offers_count}{" "}
                      {item.offers_count === 1 ? t.serverSingular : t.serverPlural}
                    </span>
                    <span className="badge badge-muted">
                      <Play size={11} fill="currentColor" />
                      {item.total_episodes
                        ? `${item.total_episodes} ${t.epShort}`
                        : t.watch}
                    </span>
                  </div>
                </div>
              </div>

              <div className="card-body">
                <h3 className="card-title">{primary}</h3>
                {secondary && <div className="card-orig">{secondary}</div>}

                <div className="card-meta-row">
                  <span>
                    {[item.kind, item.year].filter(Boolean).join(" · ") || "Anime"}
                  </span>
                  <span style={{ color: "var(--accent)", fontWeight: 700 }}>
                    {item.voices_preview.length
                      ? `${item.voices_preview.length} ${t.voicesShort}`
                      : t.openLabel}
                  </span>
                </div>
              </div>
            </button>
          );
        })}
      </div>

      {hasMore && (
        <div ref={sentinelRef} className="infinite-sentinel">
          {loadingMore ? (
            <div className="search-timer-loader">
              <TtySpinner size={14} color="var(--accent)" />
              <span>{t.loadingMore}</span>
            </div>
          ) : (
            <span style={{ fontSize: 12, color: "var(--muted)" }}>
              {t.scrollHint}
            </span>
          )}
        </div>
      )}
    </>
  );
}
