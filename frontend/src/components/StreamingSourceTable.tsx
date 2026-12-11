import { Activity, Award, Check, ChevronDown, ChevronUp, Play } from "lucide-react";
import { useState } from "react";
import type { PingEntry } from "../hooks/useClientPing";
import { TRANSLATIONS, type UiLang } from "../i18n/translations";
import type { StreamOffer } from "../types/anime";
import { getPingClass } from "../utils/text";
import { TtySpinner } from "./TtySpinner";

interface StreamingSourceTableProps {
  lang: UiLang;
  offers: StreamOffer[];
  activeOfferId: string | null;
  voiceByOffer: Record<string, string>;
  pings: Record<string, PingEntry>;
  isProbing: boolean;
  onSelectOffer: (offerId: string) => void;
  onVoiceChange: (offerId: string, voiceName: string) => void;
  onAutoSelectBest: () => void;
}

export function StreamingSourceTable({
  lang,
  offers,
  activeOfferId,
  voiceByOffer,
  pings,
  isProbing,
  onSelectOffer,
  onVoiceChange,
  onAutoSelectBest,
}: StreamingSourceTableProps) {
  const t = TRANSLATIONS[lang];
  const [mobileExpanded, setMobileExpanded] = useState(false);

  const activeOffer = offers.find((o) => o.offer_id === activeOfferId) || offers[0];
  const activeEntry = activeOffer
    ? pings[activeOffer.offer_id] || pings[activeOffer.provider_id]
    : undefined;
  const activePing = activeEntry?.rttMs ?? activeOffer?.server_ping_ms ?? null;

  return (
    <div className={`glass-panel ${!mobileExpanded ? "table-mobile-collapsed" : ""}`}>
      <div className="table-head-bar">
        <div>
          <h3 className="table-title">
            {t.allStreamingsTitle} ({offers.length})
          </h3>
          <div className="table-subtitle">
            {activeOffer ? (
              <span className="table-mobile-active-summary">
                {activeOffer.provider_name}
                {activePing !== null ? ` · ${Math.round(activePing)} ms` : ""}
              </span>
            ) : null}
            <span className="table-desktop-subtitle">{t.allStreamingsSubtitle}</span>
          </div>
        </div>

        <div className="table-head-actions">
          <button
            type="button"
            className="table-mobile-toggle"
            onClick={() => setMobileExpanded((v) => !v)}
            aria-expanded={mobileExpanded}
          >
            <span>{mobileExpanded ? t.hideList : t.showList}</span>
            {mobileExpanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          </button>

          <button
            type="button"
            className={`ping-btn ${isProbing ? "probing" : ""}`}
            onClick={onAutoSelectBest}
            disabled={isProbing}
          >
            {isProbing ? (
              <TtySpinner size={13} color="var(--accent)" />
            ) : (
              <Activity size={13} />
            )}
            <span>{isProbing ? t.probingPing : t.recalcPing}</span>
          </button>
        </div>
      </div>

      <div className="table-scroll">
        <table className="stream-table">
          <thead>
            <tr>
              <th>{t.colProvider}</th>
              <th>{t.colPing}</th>
              <th>{t.colEpisodes}</th>
              <th>{t.colVoice}</th>
              <th>{t.colQuality}</th>
              <th>{t.colPlayer}</th>
            </tr>
          </thead>
          <tbody>
            {offers.map((offer) => {
              const isActive = offer.offer_id === activeOfferId;
              const pEntry = pings[offer.offer_id] || pings[offer.provider_id];
              const pingMs = pEntry?.rttMs ?? offer.server_ping_ms;
              const pingSource =
                pEntry?.source === "client"
                  ? t.clientTag
                  : pEntry?.source === "proxy" || offer.server_ping_ms !== null
                  ? t.proxyTag
                  : "";
              const currentVoice =
                voiceByOffer[offer.offer_id] || offer.selected_voice;

              return (
                <tr
                  key={offer.offer_id}
                  className={`stream-row ${isActive ? "active-row" : ""}`}
                >
                  <td data-col="provider">
                    <div className="provider-name">{offer.provider_name}</div>
                    <div className="provider-tags">
                      <span className="q-pill">{offer.stream_type.toUpperCase()}</span>
                      {offer.is_recommended && (
                        <span
                          className="rec-tag"
                          title={offer.selection_reason || t.bestChoice}
                        >
                          <Award size={11} />
                          {t.bestChoice}
                        </span>
                      )}
                    </div>
                  </td>

                  <td data-col="ping">
                    {pingMs !== null ? (
                      <div>
                        <span className={`ping-value ${getPingClass(pingMs)}`}>
                          {Math.round(pingMs)} ms
                        </span>
                        {pingSource && (
                          <div className="ping-source">{pingSource}</div>
                        )}
                      </div>
                    ) : (
                      <span className="ping-value ping-bad">—</span>
                    )}
                  </td>

                  <td data-col="episodes">
                    <span className="mono episodes-count">
                      {offer.episodes_count}
                    </span>{" "}
                    <span className="episodes-unit">{t.epShort}</span>
                  </td>

                  <td data-col="voice">
                    <select
                      className="select-pill"
                      value={currentVoice}
                      onChange={(e) =>
                        onVoiceChange(offer.offer_id, e.target.value)
                      }
                      aria-label={`${t.colVoice}: ${offer.provider_name}`}
                    >
                      {offer.voices.map((v) => (
                        <option key={v.id + v.name} value={v.name}>
                          {v.name}{" "}
                          {v.type === "subtitles" ? t.subtitlesSuffix : ""}
                        </option>
                      ))}
                    </select>
                  </td>

                  <td data-col="quality">
                    <div className="quality-badges">
                      {offer.qualities.map((q) => {
                        const displayQ =
                          lang === "en"
                            ? q
                                .replace("до ", "up to ")
                                .replace("(в плеере)", "(in-player)")
                                .replace("в плеере", "in-player")
                            : q;
                        return (
                          <span key={q} className="q-pill">
                            {displayQ}
                          </span>
                        );
                      })}
                    </div>
                  </td>

                  <td data-col="action">
                    <button
                      type="button"
                      className={`select-offer-btn ${isActive ? "active" : ""}`}
                      onClick={() => onSelectOffer(offer.offer_id)}
                    >
                      {isActive ? (
                        <span className="offer-btn-content">
                          <Check size={13} />
                          {t.activeBtn}
                        </span>
                      ) : (
                        <span className="offer-btn-content">
                          <Play size={12} fill="currentColor" />
                          {t.watch}
                        </span>
                      )}
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
