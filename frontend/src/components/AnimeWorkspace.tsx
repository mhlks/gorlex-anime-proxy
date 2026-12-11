import { ArrowLeft } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../api/client";
import type { PingEntry } from "../hooks/useClientPing";
import { TRANSLATIONS, type UiLang } from "../i18n/translations";
import type { AnimeDetail, StreamOffer } from "../types/anime";
import { AnimeDetailSidebar } from "./AnimeDetailSidebar";
import { SeasonsBar } from "./SeasonsBar";
import { StreamingSourceTable } from "./StreamingSourceTable";
import { UniversalPlayer } from "./UniversalPlayer";

interface AnimeWorkspaceProps {
  lang: UiLang;
  animeId: string;
  preferredVoice: string;
  minQuality: number | null;
  pings: Record<string, PingEntry>;
  isProbing: boolean;
  probeTargets: (
    targets: Array<{
      key: string;
      probeUrl: string;
      fallbackMs?: number | null;
      skipProbe?: boolean;
    }>
  ) => Promise<Record<string, number | null>>;
  onSelectSeason: (animeId: string) => void;
  onBack: () => void;
}

export function AnimeWorkspace({
  lang,
  animeId,
  preferredVoice,
  minQuality,
  pings,
  isProbing,
  probeTargets,
  onSelectSeason,
  onBack,
}: AnimeWorkspaceProps) {
  const t = TRANSLATIONS[lang];
  const [detail, setDetail] = useState<AnimeDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [offers, setOffers] = useState<StreamOffer[]>([]);
  const [activeOfferId, setActiveOfferId] = useState<string | null>(null);
  const [voiceByOffer, setVoiceByOffer] = useState<Record<string, string>>({});
  const [selectedEpisode, setSelectedEpisode] = useState(1);
  const [selectionBanner, setSelectionBanner] = useState<string | null>(null);

  const runHybridSelection = useCallback(
    async (loadedDetail: AnimeDetail) => {
      if (!loadedDetail.offers.length) return;

      const measured = await probeTargets(
        loadedDetail.offers.map((o) => ({
          key: o.offer_id,
          probeUrl: o.ping_probe_url,
          fallbackMs: o.server_ping_ms,
        }))
      );

      try {
        const best = await api.selectBest({
          anime_id: loadedDetail.id,
          client_pings: measured,
          preferred_voice: preferredVoice || null,
          min_quality: minQuality,
          target_episode: selectedEpisode,
        });
        setOffers(best.ranked_offers);
        setActiveOfferId(best.best_offer_id);
        setSelectionBanner(best.reason);

        const initialVoices: Record<string, string> = {};
        for (const o of best.ranked_offers) {
          initialVoices[o.offer_id] = o.selected_voice;
        }
        setVoiceByOffer((prev) => ({ ...initialVoices, ...prev }));
      } catch {
        // Keep existing order if selectBest fails
      }
    },
    [minQuality, preferredVoice, probeTargets, selectedEpisode]
  );

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    setSelectedEpisode(1);

    api
      .getAnimeDetail(animeId)
      .then(async (data) => {
        if (!active) return;
        setDetail(data);
        setOffers(data.offers);
        setActiveOfferId(data.best_offer_id || data.offers[0]?.offer_id || null);

        const voiceMap: Record<string, string> = {};
        for (const off of data.offers) {
          voiceMap[off.offer_id] = off.selected_voice;
        }
        setVoiceByOffer(voiceMap);
        setLoading(false);

        await runHybridSelection(data);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : t.notFound);
        setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [animeId]); // eslint-disable-line react-hooks/exhaustive-deps

  const activeOffer = useMemo(
    () => offers.find((o) => o.offer_id === activeOfferId) || offers[0] || null,
    [offers, activeOfferId]
  );

  const activeVoice = activeOffer
    ? voiceByOffer[activeOffer.offer_id] || activeOffer.selected_voice
    : "";

  const handleVoiceChange = (offerId: string, voiceName: string) => {
    setVoiceByOffer((prev) => ({ ...prev, [offerId]: voiceName }));
    setActiveOfferId(offerId);
  };

  if (loading) {
    return <div className="empty-state">{t.loadingDetails}</div>;
  }

  if (error || !detail) {
    return (
      <div>
        <button type="button" className="back-btn" onClick={onBack}>
          <ArrowLeft size={15} />
          <span>{t.backToSearch}</span>
        </button>
        <div className="empty-state">{error || t.notFound}</div>
      </div>
    );
  }

  return (
    <div>
      <button type="button" className="back-btn" onClick={onBack}>
        <ArrowLeft size={15} />
        <span>{t.backToResults}</span>
      </button>

      <div className="workspace-grid">
        <AnimeDetailSidebar lang={lang} detail={detail} />

        <div className="player-stack">
          <SeasonsBar
            lang={lang}
            seasons={detail.seasons || []}
            onSelectSeason={onSelectSeason}
          />

          {selectionBanner && (
            <div className="auto-pick-banner">
              ✦ {t.autoPickPrefix}: {selectionBanner}
            </div>
          )}

          <UniversalPlayer
            lang={lang}
            offer={activeOffer}
            activeVoice={activeVoice}
            selectedEpisode={selectedEpisode}
            onSelectEpisode={setSelectedEpisode}
            onVoiceChange={handleVoiceChange}
            pingEntry={
              activeOffer
                ? pings[activeOffer.offer_id] || pings[activeOffer.provider_id]
                : undefined
            }
          />

          <StreamingSourceTable
            lang={lang}
            offers={offers}
            activeOfferId={activeOfferId}
            voiceByOffer={voiceByOffer}
            pings={pings}
            isProbing={isProbing}
            onSelectOffer={setActiveOfferId}
            onVoiceChange={handleVoiceChange}
            onAutoSelectBest={() => runHybridSelection(detail)}
          />
        </div>
      </div>
    </div>
  );
}
