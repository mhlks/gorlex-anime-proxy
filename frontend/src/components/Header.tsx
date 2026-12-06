import { Activity, ShieldCheck } from "lucide-react";
import type { PingEntry } from "../hooks/useClientPing";
import { TRANSLATIONS, type UiLang } from "../i18n/translations";
import type {
  BrandingConfig,
  ProviderPingInfo,
  SeasonalTheme,
} from "../types/anime";
import { BrandLogo } from "./BrandLogo";
import { TtySpinner } from "./TtySpinner";

interface HeaderProps {
  branding: BrandingConfig;
  season: SeasonalTheme;
  lang: UiLang;
  onToggleLang: () => void;
  providers: ProviderPingInfo[];
  clientPings: Record<string, PingEntry>;
  isProbing: boolean;
  onRefreshPing: () => void;
  onGoHome: () => void;
}

const GITHUB_URL = "https://github.com/mhlks/gorlex-anime-proxy";
const GARLAND_BULB_COUNT = 22;

export function Header({
  branding,
  season,
  lang,
  onToggleLang,
  providers,
  clientPings,
  isProbing,
  onRefreshPing,
  onGoHome,
}: HeaderProps) {
  const t = TRANSLATIONS[lang];
  const visibleProviders = providers.filter((p) => p.status !== "requires_token");
  const tagline =
    lang === "en" ? branding.tagline_en || branding.tagline : branding.tagline;

  return (
    <header className="site-header">
      {season === "winter" && (
        <div className="winter-garland" aria-hidden="true">
          <svg
            viewBox="0 0 1200 22"
            preserveAspectRatio="none"
            className="garland-wire"
          >
            <path
              d="M0,2 Q60,18 120,2 T240,2 T360,2 T480,2 T600,2 T720,2 T840,2 T960,2 T1080,2 T1200,2"
              fill="none"
              stroke="rgba(242, 230, 234, 0.25)"
              strokeWidth="1.5"
            />
          </svg>
          <div className="garland-bulbs">
            {Array.from({ length: GARLAND_BULB_COUNT }).map((_, i) => (
              <span
                key={i}
                className={`garland-bulb bulb-${i % 4}`}
                style={{ animationDelay: `${(i % 5) * 0.42}s` }}
              />
            ))}
          </div>
        </div>
      )}

      <div className="container">
        <div className="header-inner">
          <button type="button" className="brand-btn" onClick={onGoHome}>
            <div className="brand-logo-wrap">
              <BrandLogo size={46} season={season} />
            </div>
            <div>
              <div className="brand-title">{branding.name}</div>
              <div className="brand-sub">{tagline}</div>
            </div>
          </button>

          <div className="header-pills">
            <button
              type="button"
              className="lang-toggle-btn mono"
              onClick={onToggleLang}
              title={lang === "ru" ? "Switch to English" : "Переключить на русский"}
            >
              {lang.toUpperCase()}
            </button>

            <a
              href={GITHUB_URL}
              target="_blank"
              rel="noreferrer"
              className="github-link-btn"
              title={t.githubRepo}
              aria-label={t.githubRepo}
            >
              <svg
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="currentColor"
                aria-hidden="true"
              >
                <path d="M12 0C5.37 0 0 5.37 0 12c0 5.3 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61-.546-1.387-1.333-1.757-1.333-1.757-1.09-.745.083-.73.083-.73 1.205.085 1.84 1.237 1.84 1.237 1.07 1.834 2.807 1.304 3.492.997.108-.775.418-1.305.762-1.605-2.665-.305-5.467-1.334-5.467-5.931 0-1.31.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23A11.51 11.51 0 0 1 12 5.803c1.02.005 2.047.138 3.006.404 2.29-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222 0 1.606-.014 2.898-.014 3.293 0 .322.216.694.825.576C20.565 21.796 24 17.298 24 12c0-6.63-5.37-12-12-12z" />
              </svg>
            </a>

            <div className="direct-badge" title={t.directRouteTitle}>
              <span className="status-dot online" />
              <ShieldCheck size={14} color="var(--accent)" />
              <span>{t.directRoutePill}</span>
            </div>
          </div>
        </div>

        <div className="provider-bar">
          <div className="provider-chips">
            {visibleProviders.map((p, idx) => {
              const cp = clientPings[p.provider_id];
              const isPending = isProbing || cp?.source === "pending";
              const pingVal = cp?.rttMs ?? p.server_ping_ms;
              const srcTag =
                cp?.source === "client"
                  ? t.clientTag
                  : cp?.source === "proxy"
                  ? t.proxyTag
                  : "";

              return (
                <div
                  key={p.provider_id}
                  className={`provider-chip ${isPending ? "probing" : ""}`}
                  style={{ animationDelay: `${idx * 70}ms` }}
                  title={p.note || p.base_url}
                >
                  {isPending && p.enabled && p.configured ? (
                    <TtySpinner size={12} color="var(--accent)" />
                  ) : (
                    <span className={`status-dot ${p.status}`} />
                  )}
                  <span>{p.display_name}</span>
                  {isPending && p.enabled && p.configured ? (
                    <span className="mono" style={{ color: "var(--accent)", fontSize: 11 }}>
                      ping...
                    </span>
                  ) : pingVal !== null ? (
                    <span
                      className="mono ping-num-fade"
                      style={{ color: "var(--muted)", fontSize: 11 }}
                    >
                      {Math.round(pingVal)}ms{srcTag ? ` · ${srcTag}` : ""}
                    </span>
                  ) : (
                    <span style={{ color: "var(--err)", fontSize: 11 }}>
                      offline
                    </span>
                  )}
                </div>
              );
            })}
          </div>

          <button
            type="button"
            className={`ping-btn ${isProbing ? "probing" : ""}`}
            onClick={onRefreshPing}
            disabled={isProbing}
          >
            {isProbing ? (
              <TtySpinner size={13} color="var(--accent)" />
            ) : (
              <Activity size={13} />
            )}
            <span>{isProbing ? t.probingPing : t.refreshPing}</span>
          </button>
        </div>
      </div>
    </header>
  );
}
