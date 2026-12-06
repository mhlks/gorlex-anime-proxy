import { Activity, Award, Check, Play } from "lucide-react";
import type { PingEntry } from "../hooks/useClientPing";
import { TRANSLATIONS, type UiLang } from "../i18n/translations";
import type { StreamOffer } from "../types/anime";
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

function getPingClass(ms: number | null): string {
  if (ms === null) return "ping-bad";
  if (ms < 120) return "ping-good";
  if (ms < 300) return "ping-mid";
  return "ping-bad";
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

  return (
    <div className="glass-panel">
      <div className="table-head-bar">
        <div>
          <h3 style={{ margin: 0, fontSize: 17, fontWeight: 800 }}>
            {t.allStreamingsTitle} ({offers.length})
          </h3>
          <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 3 }}>
            {t.allStreamingsSubtitle}
          </div>
        </div>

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
                  <td>
                    <div style={{ fontWeight: 700 }}>{offer.provider_name}</div>
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 6,
                        marginTop: 4,
                        flexWrap: "wrap",
                      }}
                    >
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

                  <td>
                    {pingMs !== null ? (
                      <div>
                        <span className={`ping-value ${getPingClass(pingMs)}`}>
                          {Math.round(pingMs)} ms
                        </span>
                        {pingSource && (
                          <div style={{ fontSize: 11, color: "var(--muted)" }}>
                            {pingSource}
                          </div>
                        )}
                      </div>
                    ) : (
                      <span className="ping-value ping-bad">—</span>
                    )}
                  </td>

                  <td>
                    <span className="mono" style={{ fontWeight: 600 }}>
                      {offer.episodes_count}
                    </span>{" "}
                    <span style={{ color: "var(--muted)", fontSize: 12 }}>
                      {t.epShort}
                    </span>
                  </td>

                  <td>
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

                  <td>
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

                  <td>
                    <button
                      type="button"
                      className={`select-offer-btn ${isActive ? "active" : ""}`}
                      onClick={() => onSelectOffer(offer.offer_id)}
                    >
                      {isActive ? (
                        <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                          <Check size={13} />
                          {t.activeBtn}
                        </span>
                      ) : (
                        <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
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
