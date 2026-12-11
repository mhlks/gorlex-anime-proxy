from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple

from app.providers.base import extract_season_marker, normalize_title
from app.schemas import SeasonInfo

_KIND_ALIASES = {
    "tv": "tv",
    "тв": "tv",
    "сериал": "tv",
    "ona": "ona",
    "movie": "movie",
    "п/ф": "movie",
    "фильм": "movie",
    "ova": "ova",
    "special": "special",
    "спешл": "special",
    "tv_special": "special",
    "спэшл": "special",
    "cm": "promo",
    "pv": "promo",
    "music": "promo",
}

_KIND_SORT_PRIORITY = {
    "tv": 1,
    "ona": 2,
    "movie": 3,
    "special": 4,
    "ova": 5,
    "promo": 6,
}

_EXCLUDE_RELATIONS = (
    "компиляция",
    "обобщение",
    "summary",
    "recap",
    "общий персонаж",
    "альтернативная история",
    "ответвление",
    "другая история",
    "alternative",
    "spin-off",
    "side story",
    "прочее",
    "other",
)

_EXCLUDE_TITLE_MARKERS = (
    "рекап",
    "recap",
    "пилот",
    "pilot",
    "модуль pv",
)


@dataclass
class _MergedSeason:
    anime_id: str
    title: str
    title_en: Optional[str] = None
    year: Optional[int] = None
    kind: Optional[str] = None
    relation: Optional[str] = None
    status_alias: Optional[str] = None
    al_id: Optional[str] = None
    ya_id: Optional[str] = None
    shiki_id: Optional[str] = None
    vo_index: Optional[int] = None
    season_order: int = 5
    al_sort_order: int = 9999
    marker: Optional[str] = None
    is_current: bool = False


def _norm_kind(kind: Optional[str]) -> str:
    if not kind:
        return "tv"
    k = kind.strip().lower()
    return _KIND_ALIASES.get(k, k)


def _kinds_compatible(kind_a: Optional[str], kind_b: Optional[str]) -> bool:
    na = _norm_kind(kind_a)
    nb = _norm_kind(kind_b)
    if na == nb:
        return True
    if {na, nb} <= {"tv", "ona"}:
        return True
    if {na, nb} <= {"ova", "special"}:
        return True
    return False


def _extract_subtitle(title: str) -> str:
    for sep in (":", "—", "|"):
        if sep in title:
            return normalize_title(title.split(sep, 1)[1])
    return ""


def _stem_tokens(norm: str) -> set[str]:
    return {t[:5] if len(t) > 5 else t for t in norm.split() if len(t) > 1 or t.isdigit()}


def _title_similarity(title_a: str, title_b: str, title_en_a: Optional[str] = None) -> float:
    na = normalize_title(title_a)
    nb = normalize_title(title_b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0

    best = SequenceMatcher(None, na, nb).ratio()

    sa = _extract_subtitle(title_a)
    sb = _extract_subtitle(title_b)
    if sa and sb:
        sub_sim = SequenceMatcher(None, sa, sb).ratio()
        best = max(best, sub_sim)

    ta = _stem_tokens(na)
    tb = _stem_tokens(nb)
    if ta and tb:
        jaccard = len(ta & tb) / len(ta | tb)
        best = max(best, jaccard)

    if title_en_a:
        nea = normalize_title(title_en_a)
        if nea:
            best = max(best, SequenceMatcher(None, nea, nb).ratio())

    return best


def _part_num(marker: Optional[str]) -> int:
    if marker and marker.isdigit():
        return int(marker)
    return 0


def _match_score(
    al: Dict[str, Any], ya: Dict[str, Any], allow_subtitle_alias: bool = False
) -> float:
    al_shiki = al.get("shiki_id")
    ya_shiki = ya.get("shiki_id")
    if al_shiki and ya_shiki:
        return 1000.0 if str(al_shiki) == str(ya_shiki) else -1.0

    if not _kinds_compatible(al.get("kind"), ya.get("kind")):
        return -1.0

    al_year = al.get("year") or 0
    ya_year = ya.get("year") or 0
    if al_year > 0 and ya_year > 0 and abs(int(al_year) - int(ya_year)) > 1:
        return -1.0

    al_title = str(al.get("title") or "")
    ya_title = str(ya.get("title") or "")
    al_marker = extract_season_marker(al_title)
    ya_marker = extract_season_marker(ya_title)
    if al_marker != ya_marker:
        # In pass 2, allow matching a numbered season (e.g. "Магическая битва 3")
        # with a subtitled entry ("Магическая битва: Смертельная миграция") of the exact same year & kind
        subtitle_alias_ok = (
            allow_subtitle_alias
            and al_year > 0
            and ya_year > 0
            and int(al_year) == int(ya_year)
            and ((al_marker and not ya_marker and bool(_extract_subtitle(ya_title)))
                 or (ya_marker and not al_marker and bool(_extract_subtitle(al_title))))
        )
        if not subtitle_alias_ok:
            return -1.0

    sim = _title_similarity(
        al_title,
        ya_title,
        al.get("title_en"),
    )
    if sim < 0.45:
        return -1.0

    score = sim * 100.0
    if al_year > 0 and ya_year > 0:
        if int(al_year) == int(ya_year):
            score += 25.0
        elif abs(int(al_year) - int(ya_year)) == 1:
            score += 8.0
    return score


def _should_exclude(entry: _MergedSeason, main_start_year: Optional[int]) -> bool:
    if entry.is_current:
        return False

    if entry.status_alias in {"anons", "anonsed"} or not entry.year or entry.year <= 0:
        return True

    rel = (entry.relation or "").lower()
    ttl = entry.title.lower()
    nk = _norm_kind(entry.kind)

    if nk == "promo":
        return True
    if any(k in rel for k in _EXCLUDE_RELATIONS):
        return True
    if any(k in ttl for k in _EXCLUDE_TITLE_MARKERS):
        return True

    # Exclude minor supplement OVAs/specials/spin-off shorts (e.g. Kishibe Rohan, Ilse's Notebook)
    if "дополнение" in rel and nk in {"ova", "special", "tv", "ona"}:
        return True

    # Exclude pre-reboot OVAs (e.g. JoJo 1993 / 2000 OVAs when main TV started in 2012)
    if nk == "ova" and main_start_year is not None and entry.year < main_start_year:
        return True

    return False


def build_franchise_seasons(
    detail_id: str,
    detail_title: str,
    al_release_ids: List[str],
    ya_anime_ids: List[str],
    detail_shiki_id: Optional[str],
    al_seasons_raw: List[List[Dict[str, Any]]],
    ya_seasons_raw: List[List[Dict[str, Any]]],
    shiki_related_raw: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[List[SeasonInfo], Dict[str, Dict[str, Optional[str]]]]:
    """
    Merge, deduplicate, filter non-canon noise, and chronologically order franchise seasons
    across AniLiberty, YummyAnime, and Shikimori.
    """
    al_items = [dict(x) for sub in al_seasons_raw for x in sub]
    ya_items = [dict(x) for sub in ya_seasons_raw for x in sub]
    shiki_items = [dict(x) for x in (shiki_related_raw or [])]

    merged: List[_MergedSeason] = []
    used_al: set[int] = set()
    ya_to_al: Dict[int, int] = {}

    # Pass 1: strict marker & title matching across YummyAnime and AniLiberty
    for y_idx, ya in enumerate(ya_items):
        best_idx: Optional[int] = None
        best_score = -1.0
        for idx, al in enumerate(al_items):
            if idx in used_al:
                continue
            sc = _match_score(al, ya, allow_subtitle_alias=False)
            if sc > best_score:
                best_score = sc
                best_idx = idx
        if best_idx is not None and best_score >= 60.0:
            used_al.add(best_idx)
            ya_to_al[y_idx] = best_idx

    # Pass 2: match remaining numbered-vs-subtitled seasons of the exact same year & kind (e.g. JJK 3 vs Смертельная миграция)
    for y_idx, ya in enumerate(ya_items):
        if y_idx in ya_to_al:
            continue
        best_idx = None
        best_score = -1.0
        for idx, al in enumerate(al_items):
            if idx in used_al:
                continue
            sc = _match_score(al, ya, allow_subtitle_alias=True)
            if sc > best_score:
                best_score = sc
                best_idx = idx
        if best_idx is not None and best_score >= 65.0:
            used_al.add(best_idx)
            ya_to_al[y_idx] = best_idx

    # 1. Build merged entries from YummyAnime viewing_order + matched AniLiberty items
    for y_idx, ya in enumerate(ya_items):
        al_idx = ya_to_al.get(y_idx)
        al_match = al_items[al_idx] if al_idx is not None else None

        shiki_id = str(al_match["shiki_id"]) if al_match and al_match.get("shiki_id") else None
        ya_id = str(ya["ya_id"]) if ya.get("ya_id") else None
        al_id = str(al_match["al_id"]) if al_match and al_match.get("al_id") else None
        canonical_id = (
            f"shiki:{shiki_id}"
            if shiki_id
            else (f"yummyanime:{ya_id}" if ya_id else str(ya["anime_id"]))
        )
        year = ya.get("year") or (al_match.get("year") if al_match else None)
        title = str(ya.get("title") or (al_match.get("title") if al_match else ""))
        marker = extract_season_marker(title) or (
            extract_season_marker(al_match.get("title")) if al_match else None
        )

        merged.append(
            _MergedSeason(
                anime_id=canonical_id,
                title=title,
                title_en=al_match.get("title_en") if al_match else None,
                year=int(year) if year else None,
                kind=str(ya.get("kind") or (al_match.get("kind") if al_match else "") or "") or None,
                relation=ya.get("relation"),
                status_alias=ya.get("status_alias"),
                al_id=al_id,
                ya_id=ya_id,
                shiki_id=shiki_id,
                vo_index=ya.get("vo_index"),
                season_order=int(al_match.get("season_order", 5)) if al_match else 5,
                al_sort_order=int(al_match.get("sort_order", 9999)) if al_match else 9999,
                marker=marker,
            )
        )

    # 2. Add any AniLiberty franchise items not covered by YummyAnime
    for idx, al in enumerate(al_items):
        if idx in used_al:
            continue
        shiki_id = str(al["shiki_id"]) if al.get("shiki_id") else None
        al_id = str(al["al_id"]) if al.get("al_id") else None
        canonical_id = f"shiki:{shiki_id}" if shiki_id else f"aniliberty:{al_id}"
        title = str(al.get("title") or f"Season {idx + 1}")
        year = al.get("year")
        merged.append(
            _MergedSeason(
                anime_id=canonical_id,
                title=title,
                title_en=al.get("title_en"),
                year=int(year) if year else None,
                kind=al.get("kind"),
                al_id=al_id,
                shiki_id=shiki_id,
                season_order=int(al.get("season_order", 5)),
                al_sort_order=int(al.get("sort_order", idx + 1)),
                marker=extract_season_marker(title),
            )
        )

    # 3. Enrich with Shikimori related (or use as fallback when AL and YA returned nothing)
    if shiki_items:
        if not merged and detail_shiki_id:
            # Include current detail + related items when neither AL nor YA returned a franchise
            shiki_items.append(
                {
                    "anime_id": detail_id,
                    "shiki_id": detail_shiki_id,
                    "title": detail_title,
                    "relation": "адаптация манги",
                    "kind": "tv",
                    "year": None,
                }
            )
        for sh in shiki_items:
            sid = str(sh.get("shiki_id") or "")
            existing = next(
                (
                    m
                    for m in merged
                    if (sid and m.shiki_id == sid)
                    or (
                        _kinds_compatible(m.kind, sh.get("kind"))
                        and (not m.year or not sh.get("year") or abs(m.year - int(sh["year"])) <= 1)
                        and extract_season_marker(m.title) == extract_season_marker(sh.get("title"))
                        and _title_similarity(m.title, str(sh.get("title") or ""), m.title_en) >= 0.65
                    )
                ),
                None,
            )
            if existing:
                if sid and not existing.shiki_id:
                    existing.shiki_id = sid
                    if not existing.anime_id.startswith("shiki:"):
                        existing.anime_id = f"shiki:{sid}"
                if not existing.title_en and sh.get("title_en"):
                    existing.title_en = sh["title_en"]
                if not existing.year and sh.get("year"):
                    existing.year = int(sh["year"])
            elif not ya_items and not al_items:
                title = str(sh.get("title") or "")
                merged.append(
                    _MergedSeason(
                        anime_id=str(sh.get("anime_id") or f"shiki:{sid}"),
                        title=title,
                        title_en=sh.get("title_en"),
                        year=int(sh["year"]) if sh.get("year") else None,
                        kind=sh.get("kind"),
                        relation=sh.get("relation"),
                        status_alias=sh.get("status_alias"),
                        shiki_id=sid or None,
                        marker=extract_season_marker(title),
                    )
                )

    if not merged:
        return [], {}

    # 4. Identify which entry corresponds to the currently opened anime (ID match takes strict precedence)
    cur_norm = normalize_title(detail_title)
    cur_marker = extract_season_marker(detail_title)
    al_set = set(al_release_ids)
    ya_set = set(ya_anime_ids)

    id_matched = False
    for m in merged:
        if (
            m.anime_id == detail_id
            or (m.al_id and m.al_id in al_set)
            or (m.ya_id and m.ya_id in ya_set)
            or (detail_shiki_id and m.shiki_id == detail_shiki_id)
        ):
            m.is_current = True
            id_matched = True

    if not id_matched and cur_norm:
        for m in merged:
            if (
                normalize_title(m.title) == cur_norm
                and m.marker == cur_marker
                and _norm_kind(m.kind) != "ova"
            ):
                m.is_current = True
                break

    # 5. Filter out non-canon noise, recaps, spin-offs, and unreleased announcements
    main_tv_years = [
        m.year
        for m in merged
        if m.year
        and m.year > 0
        and _norm_kind(m.kind) in {"tv", "ona"}
        and not any(k in (m.relation or "").lower() for k in _EXCLUDE_RELATIONS + ("дополнение",))
    ]
    main_start_year = min(main_tv_years) if main_tv_years else None

    kept = [m for m in merged if not _should_exclude(m, main_start_year)]
    if len(kept) < 2:
        # Fallback for OVA-only / movie-only franchises: keep everything except announcements & recaps
        kept = [
            m
            for m in merged
            if m.is_current
            or (
                m.year
                and m.year > 0
                and m.status_alias not in {"anons", "anonsed"}
                and not any(k in (m.relation or "").lower() for k in ("компиляция", "обобщение", "recap", "summary"))
                and not any(k in m.title.lower() for k in _EXCLUDE_TITLE_MARKERS)
            )
        ]

    # 6. Sort strictly chronologically with structural tie-breakers
    kept.sort(
        key=lambda m: (
            m.year if m.year and m.year > 0 else 9999,
            _part_num(m.marker),
            m.vo_index if m.vo_index is not None else 9999,
            m.season_order,
            _KIND_SORT_PRIORITY.get(_norm_kind(m.kind), 5),
            m.al_sort_order,
        )
    )

    seasons: List[SeasonInfo] = []
    hints: Dict[str, Dict[str, Optional[str]]] = {}

    for idx, m in enumerate(kept, start=1):
        resolved_id = detail_id if m.is_current else m.anime_id
        hint_payload = {
            "title": m.title,
            "al_id": m.al_id,
            "ya_id": m.ya_id,
            "shiki_id": m.shiki_id,
        }
        for key in filter(
            None,
            {
                resolved_id,
                m.anime_id,
                f"shiki:{m.shiki_id}" if m.shiki_id else None,
                f"aniliberty:{m.al_id}" if m.al_id else None,
                f"yummyanime:{m.ya_id}" if m.ya_id else None,
            },
        ):
            hints[key] = hint_payload

        seasons.append(
            SeasonInfo(
                anime_id=resolved_id,
                season_number=idx,
                title=m.title,
                title_en=m.title_en,
                year=m.year,
                kind=m.kind,
                relation=m.relation,
                is_current=m.is_current,
            )
        )

    return seasons, hints
