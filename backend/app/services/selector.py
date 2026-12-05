from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from app.config import RankingConfig
from app.schemas import SelectBestResponse, StreamOffer


def _lookup_ping(
    offer: StreamOffer, client_pings: Dict[str, Optional[float]]
) -> Tuple[Optional[float], str]:
    """Return (ping_ms, source_label) preferring client RTT over server RTT."""
    for key in (offer.offer_id, offer.provider_id, offer.ping_probe_url):
        val = client_pings.get(key)
        if val is not None and val >= 0:
            return float(val), "client"
    if offer.server_ping_ms is not None and offer.server_ping_ms >= 0:
        return float(offer.server_ping_ms), "proxy"
    return None, "unknown"


def _match_voice(offer: StreamOffer, preferred_voice: Optional[str]) -> Optional[str]:
    if not preferred_voice:
        return None
    target = preferred_voice.strip().lower()
    if not target:
        return None
    for v in offer.voices:
        if v.name.lower() == target:
            return v.name
    for v in offer.voices:
        if target in v.name.lower():
            return v.name
    return None


def rank_offers(
    anime_id: str,
    offers: List[StreamOffer],
    ranking: RankingConfig,
    client_pings: Optional[Dict[str, Optional[float]]] = None,
    preferred_voice: Optional[str] = None,
    min_quality: Optional[int] = None,
    target_episode: Optional[int] = None,
) -> SelectBestResponse:
    if not offers:
        return SelectBestResponse(
            anime_id=anime_id,
            best_offer_id=None,
            reason="Нет доступных источников стриминга",
            ranked_offers=[],
        )

    client_pings = client_pings or {}
    max_eps_available = max((o.episodes_count for o in offers), default=1) or 1
    max_res_available = max((o.max_quality for o in offers), default=1080) or 1080

    ranked: List[StreamOffer] = []
    for raw_offer in offers:
        offer = raw_offer.model_copy(deep=True)
        ping_ms, ping_source = _lookup_ping(offer, client_pings)

        # Normalize ping score: 20ms -> ~0.98, 100ms -> 0.80, 500ms -> 0.33, offline -> 0.05
        if offer.server_status == "offline" or offer.server_status == "requires_token":
            ping_score = 0.0
        elif ping_ms is not None:
            ping_score = 1.0 / (1.0 + (ping_ms / 180.0))
        else:
            ping_score = 0.35

        quality_score = min(offer.max_quality / max_res_available, 1.0)
        if min_quality and offer.max_quality < min_quality:
            quality_score *= 0.45

        episodes_score = min(offer.episodes_count / max_eps_available, 1.0)
        if target_episode and offer.available_episodes and target_episode not in offer.available_episodes:
            episodes_score *= 0.25

        matched_voice = _match_voice(offer, preferred_voice)
        if preferred_voice:
            dub_score = 1.0 if matched_voice else 0.1
            if matched_voice:
                offer.selected_voice = matched_voice
        else:
            dub_score = 0.7 if any(v.language == "ru" for v in offer.voices) else 0.5

        total_score = (
            ranking.weight_ping * ping_score
            + ranking.weight_quality * quality_score
            + ranking.weight_episodes * episodes_score
            + ranking.weight_dub_match * dub_score
        )

        # Direct HLS/MP4 gets slight tie-breaker edge over iframe
        if offer.stream_type in {"hls", "mp4"}:
            total_score += 0.03

        if offer.server_status in {"offline", "requires_token"}:
            total_score *= 0.1

        offer.score = round(total_score * 100.0, 2)
        offer.is_recommended = False

        parts: List[str] = []
        if ping_ms is not None:
            label = "клиент" if ping_source == "client" else "прокси"
            parts.append(f"пинг {int(round(ping_ms))} мс ({label})")
        parts.append(f"{offer.max_quality}p")
        parts.append(f"{offer.episodes_count} сер.")
        if matched_voice:
            parts.append(f"озвучка {matched_voice}")
        offer.selection_reason = " • ".join(parts)
        ranked.append(offer)

    ranked.sort(key=lambda o: o.score, reverse=True)
    best = ranked[0]
    best.is_recommended = True

    reason = f"Выбран {best.provider_name}: {best.selection_reason}"
    return SelectBestResponse(
        anime_id=anime_id,
        best_offer_id=best.offer_id,
        reason=reason,
        ranked_offers=ranked,
    )
