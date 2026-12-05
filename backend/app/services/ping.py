from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional

import httpx

from app.config import AppSettings, ProviderConfig
from app.schemas import PingResponse, ProviderPingInfo, ServerStatus

logger = logging.getLogger(__name__)


class PingService:
    """Measures FastAPI server-to-origin latency as fallback and exposes CDN probe URLs."""

    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        self._cache: Dict[str, ProviderPingInfo] = {}
        self._last_checked: float = 0.0

    async def probe_url(
        self, url: str, client: httpx.AsyncClient, timeout_ms: int
    ) -> tuple[ServerStatus, Optional[float], Optional[str]]:
        if not url or url.startswith("local://"):
            return "online", 1.0, "Локальный адаптер"

        timeout_sec = max(timeout_ms / 1000.0, 1.0)
        start = time.perf_counter()
        try:
            resp = await client.head(
                url,
                follow_redirects=True,
                timeout=timeout_sec,
                headers={"User-Agent": "Mozilla/5.0 GorlexPing/1.0"},
            )
            # Some origins reject HEAD with 405/403; retry lightweight GET range
            if resp.status_code in {403, 405}:
                start = time.perf_counter()
                resp = await client.get(
                    url,
                    follow_redirects=True,
                    timeout=timeout_sec,
                    headers={
                        "User-Agent": "Mozilla/5.0 GorlexPing/1.0",
                        "Range": "bytes=0-1023",
                    },
                )
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 1)
            if resp.status_code < 500:
                status: ServerStatus = "online" if elapsed_ms < 1500 else "degraded"
                return status, elapsed_ms, f"HTTP {resp.status_code}"
            return "degraded", elapsed_ms, f"HTTP {resp.status_code}"
        except httpx.TimeoutException:
            return "offline", None, "Таймаут соединения"
        except Exception as exc:
            logger.debug("Ping probe failed for %s: %s", url, exc)
            return "offline", None, type(exc).__name__

    async def _probe_provider(
        self, pid: str, cfg: ProviderConfig, client: httpx.AsyncClient
    ) -> ProviderPingInfo:
        configured = cfg.enabled
        note: Optional[str] = None
        if pid == "kodik" and not self.settings.kodik_api_token:
            configured = False
            return ProviderPingInfo(
                provider_id=pid,
                display_name=cfg.display_name,
                language=cfg.language,
                stream_type=cfg.stream_type,
                enabled=cfg.enabled,
                configured=False,
                status="requires_token",
                server_ping_ms=None,
                probe_url=cfg.cdn_probe_url,
                base_url=cfg.base_url,
                note="Укажите KODIK_API_TOKEN в .env",
            )

        if not cfg.enabled:
            return ProviderPingInfo(
                provider_id=pid,
                display_name=cfg.display_name,
                language=cfg.language,
                stream_type=cfg.stream_type,
                enabled=False,
                configured=False,
                status="offline",
                server_ping_ms=None,
                probe_url=cfg.cdn_probe_url,
                base_url=cfg.base_url,
                note="Отключен в конфиге",
            )

        status, latency_ms, note = await self.probe_url(
            cfg.cdn_probe_url, client, self.settings.ranking.ping_timeout_ms
        )
        return ProviderPingInfo(
            provider_id=pid,
            display_name=cfg.display_name,
            language=cfg.language,
            stream_type=cfg.stream_type,
            enabled=cfg.enabled,
            configured=configured,
            status=status,
            server_ping_ms=latency_ms,
            probe_url=cfg.cdn_probe_url,
            base_url=cfg.base_url,
            note=note,
        )

    async def check_all(
        self, client: httpx.AsyncClient, force: bool = False
    ) -> PingResponse:
        now = time.monotonic()
        if not force and self._cache and (now - self._last_checked) < 30.0:
            return PingResponse(
                checked_at=datetime.now(timezone.utc).isoformat(),
                providers=list(self._cache.values()),
            )

        tasks = [
            self._probe_provider(pid, cfg, client)
            for pid, cfg in self.settings.providers.items()
            if cfg.enabled
        ]
        results = await asyncio.gather(*tasks)
        self._cache = {info.provider_id: info for info in results}
        self._last_checked = now

        return PingResponse(
            checked_at=datetime.now(timezone.utc).isoformat(),
            providers=results,
        )

    def get_cached_ping(self, provider_id: str) -> Optional[ProviderPingInfo]:
        return self._cache.get(provider_id)
