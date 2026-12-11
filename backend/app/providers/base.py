from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Set

import httpx

from app.schemas import StreamOffer

_BRACKET_RE = re.compile(r"\[[^\]]*\]|\([^)]*\)")
_QUALIFIER_WORDS = {"tv", "ova", "ona", "special", "movie", "тв", "фильм", "сезон", "season"}


@dataclass
class RawAnimeHit:
    provider_id: str
    external_id: str
    title: str
    title_orig: Optional[str] = None
    title_en: Optional[str] = None
    aliases: List[str] = field(default_factory=list)
    year: Optional[int] = None
    kind: Optional[str] = None
    status: Optional[str] = None
    rating: Optional[float] = None
    total_episodes: Optional[int] = None
    poster_url: Optional[str] = None
    backdrop_url: Optional[str] = None
    description: Optional[str] = None
    description_en: Optional[str] = None
    genres: List[str] = field(default_factory=list)
    shikimori_id: Optional[str] = None
    mal_id: Optional[str] = None
    offers: List[StreamOffer] = field(default_factory=list)


class BaseProvider(ABC):
    provider_id: str
    display_name: str
    is_metadata_only: bool = False

    def is_configured(self) -> bool:
        return True

    def get_probe_url(self) -> str:
        return ""

    @abstractmethod
    async def search(
        self,
        query: str,
        client: httpx.AsyncClient,
        limit: int = 12,
        page: int = 1,
        genre_ids: Optional[List[int]] = None,
        genre_names: Optional[List[str]] = None,
        genre_mode: str = "all",
    ) -> List[RawAnimeHit]:
        """Search or browse anime titles on this provider."""

    async def get_by_id(
        self, external_id: str, client: httpx.AsyncClient
    ) -> Optional[RawAnimeHit]:
        """Fetch full details and stream offers by provider-specific ID."""
        return None


def normalize_title(value: Optional[str]) -> str:
    if not value:
        return ""
    text = value.lower().replace("ё", "е")
    text = _BRACKET_RE.sub(" ", text)
    cleaned = "".join(ch if ch.isalnum() else " " for ch in text)
    tokens = [t for t in cleaned.split() if t not in _QUALIFIER_WORDS]
    return " ".join(tokens)


@lru_cache(maxsize=1)
def load_title_alias_data() -> Dict:
    data_path = Path(__file__).resolve().parent.parent / "data" / "title_aliases.json"
    if not data_path.exists():
        return {"title_groups": [], "fallback_genres": []}
    with data_path.open("r", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def _alias_lookup() -> Dict[str, str]:
    raw = load_title_alias_data()
    mapping: Dict[str, str] = {}
    for idx, group in enumerate(raw.get("title_groups") or []):
        canon = f"alias_group:{idx}"
        for title in group:
            norm = normalize_title(title)
            if norm:
                mapping[norm] = canon
    return mapping


def canonical_alias_key(title: Optional[str]) -> Optional[str]:
    norm = normalize_title(title)
    if not norm:
        return None
    return _alias_lookup().get(norm)


_BRACKET_SEASON_PATTERNS = [
    re.compile(r"[\[\(]\s*(?:тв|tv)\s*[-–—]?\s*(\d+)\s*[\]\)]", re.IGNORECASE),
    re.compile(r"[\[\(]\s*(\d+)\s*(?:сезон|season|часть|part)\s*[\]\)]", re.IGNORECASE),
    re.compile(r"[\[\(]\s*(?:сезон|season|часть|part)\s*[-–—]?\s*(\d+)\s*[\]\)]", re.IGNORECASE),
]
_SEASON_PATTERNS = [
    re.compile(r"(?:сезон|season|part|часть|cour)\s*[-–—]?\s*(\d+)", re.IGNORECASE),
    re.compile(r"(\d+)(?:st|nd|rd|th)?\s*(?:сезон|season)", re.IGNORECASE),
    re.compile(r"\s(\d{1,2})\s*$"),
    re.compile(r"\s(ii|iii|iv|v)\s*$", re.IGNORECASE),
]
_ROMAN_MAP = {"ii": "2", "iii": "3", "iv": "4", "v": "5"}


def extract_season_marker(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    normalized = value.lower().replace("ё", "е").strip()
    for pat in _BRACKET_SEASON_PATTERNS:
        m = pat.search(normalized)
        if m:
            num = m.group(1)
            return None if num == "1" else num
    text = _BRACKET_RE.sub(" ", normalized).strip()
    # Strip trailing qualifier words (e.g. "Магическая битва 0 Фильм" -> "Магическая битва 0")
    tokens = text.split()
    while tokens and tokens[-1] in _QUALIFIER_WORDS:
        tokens.pop()
    text = " ".join(tokens)
    for pat in _SEASON_PATTERNS:
        m = pat.search(text)
        if m:
            raw = m.group(1).lower()
            resolved = _ROMAN_MAP.get(raw, raw)
            if pat is _SEASON_PATTERNS[2] and len(resolved) == 4:
                continue
            return resolved
    return None


def token_set(value: Optional[str]) -> Set[str]:
    norm = normalize_title(value)
    return {t for t in norm.split() if len(t) > 1 or t.isdigit()}


def titles_fuzzy_match(keys_a: Set[str], keys_b: Set[str]) -> bool:
    if keys_a & keys_b:
        return True
    for ka in keys_a:
        ta = {t for t in ka.split() if len(t) > 1 or t.isdigit()}
        if len(ta) < 2:
            continue
        nums_a = {t for t in ta if t.isdigit()}
        for kb in keys_b:
            tb = {t for t in kb.split() if len(t) > 1 or t.isdigit()}
            if len(tb) < 2:
                continue
            nums_b = {t for t in tb if t.isdigit()}
            # Never merge titles with different explicit numbers (e.g. Season 1 vs Season 2)
            if nums_a != nums_b:
                continue
            union = ta | tb
            if not union:
                continue
            jaccard = len(ta & tb) / len(union)
            if jaccard >= 0.78:
                return True
    return False
