"""Reciter-aware Quran delivery history helpers for isolated replay workflows.

The aggregate ayah_references list remains an audit union. Eligibility is
computed from per-delivery reciter attribution, with unknown legacy references
blocked conservatively.
"""
from __future__ import annotations

from typing import Iterable

RECITER_ALIASES = {
    "yasser": "yasser",
    "yasser al-dosari": "yasser",
    "yasir al-dosari": "yasser",
    "yaser al-dosari": "yasser",
    "maher": "maher",
    "maher al-muaiqly": "maher",
    "maher al muaiqly": "maher",
}


def canonical_reciter(value: str | None) -> str:
    normalized = " ".join(str(value or "Maher Al-Muaiqly").strip().lower().split())
    if normalized in RECITER_ALIASES:
        return RECITER_ALIASES[normalized]
    if "yasser" in normalized or "yasir" in normalized or "yaser" in normalized:
        return "yasser"
    if "maher" in normalized:
        return "maher"
    raise ValueError(f"Unsupported Quran reciter attribution: {value!r}")


def reciter_delivery_references(history: dict, reciter: str) -> set[str]:
    """Return confirmed references attributed to one reciter.

    Old records without selected_reciter are treated as Maher, matching the
    historical default. References in the aggregate union that cannot be
    explained by a delivery record are treated as unknown and blocked for
    every reciter.
    """
    if not isinstance(history, dict):
        raise ValueError("Quran delivery history must be an object.")
    aggregate = history.get("ayah_references", [])
    deliveries = history.get("deliveries", [])
    if not isinstance(aggregate, list) or not isinstance(deliveries, list):
        raise ValueError("Quran delivery history references and deliveries must be lists.")
    target = canonical_reciter(reciter)
    known: set[str] = set()
    attributed: set[str] = set()
    for item in deliveries:
        if not isinstance(item, dict):
            raise ValueError("Every Quran delivery history entry must be an object.")
        refs = item.get("ayah_references", [])
        if not isinstance(refs, list):
            raise ValueError("Delivery ayah_references must be a list.")
        normalized_refs = {str(ref) for ref in refs}
        known.update(normalized_refs)
        # Historical records without reciter are Maher, never Yasser.
        owner = canonical_reciter(item.get("selected_reciter", "Maher Al-Muaiqly"))
        if owner == target:
            attributed.update(normalized_refs)
    aggregate_refs = {str(ref) for ref in aggregate}
    # Fail closed if any aggregate entry has no attributable delivery record.
    unknown = aggregate_refs - known
    return attributed | unknown


def may_replay_for_reciter(
    history: dict,
    references: Iterable[str],
    reciter: str,
    *,
    allow_other_reciter_replay: bool = False,
) -> bool:
    """Check same-reciter duplicates; cross-reciter reuse needs explicit opt-in."""
    target = canonical_reciter(reciter)
    requested = {str(ref) for ref in references}
    if not requested:
        return False
    if not allow_other_reciter_replay:
        # All ordinary delivery paths retain the legacy global duplicate guard,
        # including Maher. Only the explicit Yasser replay exception is reciter-aware.
        aggregate = history.get("ayah_references", [])
        if not isinstance(aggregate, list):
            raise ValueError("Quran delivery history ayah_references must be a list.")
        return requested.isdisjoint({str(ref) for ref in aggregate})
    if target != "yasser":
        raise ValueError("Cross-reciter replay exception is restricted to Yasser.")
    return requested.isdisjoint(reciter_delivery_references(history, target))
