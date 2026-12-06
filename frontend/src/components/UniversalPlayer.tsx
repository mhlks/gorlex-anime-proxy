import Hls from "hls.js";
import { ExternalLink, FastForward, Radio, Tv } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import type { PingEntry } from "../hooks/useClientPing";
import { TRANSLATIONS, type UiLang } from "../i18n/translations";
import type { EpisodeStream, StreamOffer } from "../types/anime";

interface UniversalPlayerProps {
  lang: UiLang;
  offer: StreamOffer | null;
  activeVoice: string;
  selectedEpisode: number;
  onSelectEpisode: (ep: number) => void;
  onVoiceChange: (offerId: string, voiceName: string) => void;
  pingEntry?: PingEntry;
}

function getHostname(url: string): string {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}

export function UniversalPlayer({
  lang,
  offer,
  activeVoice,
  selectedEpisode,
  onSelectEpisode,
  onVoiceChange,
  pingEntry,
}: UniversalPlayerProps) {
  const t = TRANSLATIONS[lang];
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const hlsRef = useRef<Hls | null>(null);

  const episodes: EpisodeStream[] = useMemo(() => {
    if (!offer) return [];
    return (
      offer.episodes_by_voice[activeVoice] ||
      Object.values(offer.episodes_by_voice)[0] ||
      []
    );
  }, [offer, activeVoice]);

  const currentEp = useMemo(() => {
    if (!episodes.length) return null;
    return (
      episodes.find((e) => e.episode_number === selectedEpisode) || episodes[0]
    );
  }, [episodes, selectedEpisode]);

  const [selectedQuality, setSelectedQuality] = useState<string>("");
  const [currentTime, setCurrentTime] = useState(0);
  const [playerError, setPlayerError] = useState<string | null>(null);

  useEffect(() => {
    if (currentEp?.qualities?.length) {
      setSelectedQuality((prev) =>
        currentEp.qualities.some((q) => q.label === prev)
          ? prev
          : currentEp.qualities[0].label
      );
    }
  }, [currentEp]);

  const activeQualityObj = useMemo(() => {
    if (!currentEp) return null;
    return (
      currentEp.qualities.find((q) => q.label === selectedQuality) ||
      currentEp.qualities[0] ||
      null
    );
  }, [currentEp, selectedQuality]);

  const activeUrl = activeQualityObj?.url || currentEp?.default_url || "";
  const isIframe =
    currentEp?.stream_type === "iframe" || offer?.stream_type === "iframe";
  const isHls =
    !isIframe &&
    (activeUrl.includes(".m3u8") || currentEp?.stream_type === "hls");

  useEffect(() => {
    setPlayerError(null);
    const video = videoRef.current;
    if (!video || !activeUrl || isIframe) {
      if (hlsRef.current) {
        hlsRef.current.destroy();
        hlsRef.current = null;
      }
      return;
    }

    const resumeAt = video.currentTime > 2 ? video.currentTime : 0;

    if (hlsRef.current) {
      hlsRef.current.destroy();
      hlsRef.current = null;
    }

    if (isHls && Hls.isSupported()) {
      const hls = new Hls({
        enableWorker: true,
        lowLatencyMode: false,
      });
      hlsRef.current = hls;
      hls.loadSource(activeUrl);
      hls.attachMedia(video);
      hls.on(Hls.Events.MANIFEST_PARSED, () => {
        if (resumeAt > 0 && Number.isFinite(resumeAt)) {
          video.currentTime = resumeAt;
        }
      });
      hls.on(Hls.Events.ERROR, (_evt, data) => {
        if (data.fatal) {
          setPlayerError(
            lang === "en"
              ? `Direct HLS error (${data.type}). Try another server or quality.`
              : `Ошибка прямого HLS-потока (${data.type}). Попробуйте другой сервер или качество.`
          );
        }
      });
    } else {
      video.src = activeUrl;
      if (resumeAt > 0) {
        video.currentTime = resumeAt;
      }
    }

    return () => {
      if (hlsRef.current) {
        hlsRef.current.destroy();
        hlsRef.current = null;
      }
    };
  }, [activeUrl, isHls, isIframe, lang]);

  if (!offer || !currentEp) {
    return (
      <div className="glass-panel">
        <div className="empty-state">{t.selectServerHint}</div>
      </div>
    );
  }

  const originHost = getHostname(activeUrl || offer.provider_url);
  const pingMs = pingEntry?.rttMs ?? offer.server_ping_ms;
  const skipOp = currentEp.skip_opening;
  const skipEd = currentEp.skip_ending;
  const showSkipOp =
    !isIframe && skipOp && currentTime >= skipOp[0] && currentTime < skipOp[1];
  const showSkipEd =
    !isIframe && skipEd && currentTime >= skipEd[0] && currentTime < skipEd[1];

  return (
    <div className="glass-panel">
      <div className="player-route-bar">
        <div className="route-pill">
          <Radio size={14} color="var(--ok)" />
          <span>
            {t.directPath}{" "}
            <strong style={{ color: "var(--fg)" }}>{t.clientWord}</strong>
            {" ──"}
            <span className="mono" style={{ color: "var(--ok)" }}>
              {pingMs !== null ? `${Math.round(pingMs)}ms` : "direct"}
            </span>
            {"──▶ "}
            <strong style={{ color: "var(--accent)" }}>{originHost}</strong>
          </span>
        </div>

        <a
          href={offer.provider_url}
          target="_blank"
          rel="noreferrer"
          className="quick-chip"
          style={{ display: "inline-flex", alignItems: "center", gap: 6 }}
        >
          <ExternalLink size={12} />
          <span>{t.originLink}</span>
        </a>
      </div>

      <div className="video-frame">
        {isIframe ? (
          <iframe
            key={currentEp.iframe_url || activeUrl}
            src={currentEp.iframe_url || activeUrl}
            className="iframe-el"
            allowFullScreen
            allow="autoplay; fullscreen; encrypted-media; picture-in-picture"
            title={`${offer.provider_name} — ${t.episodeWord} ${currentEp.episode_number}`}
          />
        ) : (
          <>
            <video
              ref={videoRef}
              className="video-el"
              controls
              playsInline
              onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
              onError={() =>
                setPlayerError(
                  lang === "en"
                    ? "Failed to load direct stream. Try switching the server below."
                    : "Не удалось загрузить прямой поток. Попробуйте переключить сервер в таблице ниже."
                )
              }
            />
            {showSkipOp && skipOp && (
              <button
                type="button"
                className="skip-btn"
                onClick={() => {
                  if (videoRef.current) videoRef.current.currentTime = skipOp[1];
                }}
              >
                <FastForward size={13} style={{ marginRight: 5 }} />
                {t.skipOpening}
              </button>
            )}
            {showSkipEd && skipEd && (
              <button
                type="button"
                className="skip-btn"
                onClick={() => {
                  if (videoRef.current) videoRef.current.currentTime = skipEd[1];
                }}
              >
                <FastForward size={13} style={{ marginRight: 5 }} />
                {t.skipEnding}
              </button>
            )}
          </>
        )}
      </div>

      {playerError && (
        <div
          style={{
            marginTop: 10,
            padding: "10px 14px",
            borderRadius: 12,
            background: "rgba(240, 138, 155, 0.14)",
            border: "1px solid rgba(240, 138, 155, 0.4)",
            fontSize: 13,
          }}
        >
          {playerError}
        </div>
      )}

      <div className="player-controls-bar">
        <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
          <Tv size={16} color="var(--accent)" />
          <strong>
            {offer.provider_name} · {t.episodeWord} {currentEp.episode_number}
          </strong>
          <select
            className="select-pill"
            value={activeVoice}
            onChange={(e) => onVoiceChange(offer.offer_id, e.target.value)}
            aria-label={t.voiceInPlayer}
          >
            {offer.voices.map((v) => (
              <option key={v.id + v.name} value={v.name}>
                {t.voiceInPlayer}: {v.name}
                {v.type === "subtitles" ? ` ${t.subtitlesSuffix}` : ""}
              </option>
            ))}
          </select>
        </div>

        <div className="quality-badges">
          {!isIframe && currentEp.qualities.length > 0 ? (
            currentEp.qualities.map((q) => (
              <button
                key={q.label}
                type="button"
                className={`q-pill ${selectedQuality === q.label ? "active" : ""}`}
                style={{ cursor: "pointer" }}
                onClick={() => setSelectedQuality(q.label)}
              >
                {q.label}
              </button>
            ))
          ) : (
            <span className="q-pill quality-info-pill">{t.qualityInPlayer}</span>
          )}
        </div>
      </div>

      {episodes.length > 0 && (
        <div className="episodes-strip" aria-label="Episodes">
          {episodes.map((ep) => (
            <button
              key={ep.episode_number}
              type="button"
              className={`ep-btn ${
                ep.episode_number === currentEp.episode_number ? "active" : ""
              }`}
              onClick={() => onSelectEpisode(ep.episode_number)}
            >
              {ep.episode_number}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
