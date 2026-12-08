"""Reviewed semantic passage boundaries for the Yasser-only Quran workflow.

This module is deliberately not wired into production selection yet. It validates
human-reviewed boundary data and resolves an exact next-ayah match. Missing or
unreviewed boundaries fail closed; duration is never used to invent a cut.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


MANIFEST_SCHEMA_VERSION = 1
APPROVED_STATUS = "approved"


class PassageBoundaryError(ValueError):
    """Boundary manifest is malformed or unsafe to use."""


class PassageBoundaryPending(PassageBoundaryError):
    """No approved passage starts at the requested untouched ayah."""


@dataclass(frozen=True)
class PassageBoundary:
    boundary_id: str
    surah_number: int
    start_ayah: int
    end_ayah: int
    status: str
    rationale: str
    sources: tuple[str, ...]
    reviewer: str
    review_date: str

    @property
    def ayahs(self) -> tuple[int, ...]:
        return tuple(range(self.start_ayah, self.end_ayah + 1))


def _positive_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise PassageBoundaryError(f"{field} must be a positive integer.")
    return value


def validate_manifest(manifest: Any) -> tuple[PassageBoundary, ...]:
    """Validate manifest metadata, review provenance, and non-overlapping ranges."""
    if not isinstance(manifest, dict):
        raise PassageBoundaryError("Manifest must be a JSON object.")
    if manifest.get("schema_version") != MANIFEST_SCHEMA_VERSION:
        raise PassageBoundaryError("Unsupported passage-boundary schema_version.")
    entries = manifest.get("passages")
    if not isinstance(entries, list):
        raise PassageBoundaryError("Manifest passages must be a list.")

    validated: list[PassageBoundary] = []
    seen_ids: set[str] = set()
    occupied: set[tuple[int, int]] = set()

    for index, item in enumerate(entries):
        prefix = f"passages[{index}]"
        if not isinstance(item, dict):
            raise PassageBoundaryError(f"{prefix} must be an object.")
        boundary_id = item.get("boundary_id")
        if not isinstance(boundary_id, str) or not boundary_id.strip():
            raise PassageBoundaryError(f"{prefix}.boundary_id is required.")
        if boundary_id in seen_ids:
            raise PassageBoundaryError(f"Duplicate boundary_id: {boundary_id}.")
        seen_ids.add(boundary_id)

        surah = _positive_int(item.get("surah_number"), f"{prefix}.surah_number")
        start = _positive_int(item.get("start_ayah"), f"{prefix}.start_ayah")
        end = _positive_int(item.get("end_ayah"), f"{prefix}.end_ayah")
        if surah > 114 or end < start:
            raise PassageBoundaryError(f"{prefix} has an invalid surah or ayah range.")

        status = item.get("status")
        if status not in {"draft", "pending_review", APPROVED_STATUS}:
            raise PassageBoundaryError(f"{prefix}.status is invalid.")
        rationale = item.get("rationale")
        reviewer = item.get("reviewer")
        review_date = item.get("review_date")
        sources = item.get("sources")
        if not isinstance(rationale, str) or not rationale.strip():
            raise PassageBoundaryError(f"{prefix}.rationale is required.")
        if not isinstance(sources, list) or not sources or not all(
            isinstance(source, str) and source.strip() for source in sources
        ):
            raise PassageBoundaryError(f"{prefix}.sources must contain source references.")
        if status == APPROVED_STATUS:
            if not isinstance(reviewer, str) or not reviewer.strip():
                raise PassageBoundaryError(f"{prefix}.reviewer is required for approval.")
            if not isinstance(review_date, str) or not review_date.strip():
                raise PassageBoundaryError(f"{prefix}.review_date is required for approval.")

        for ayah in range(start, end + 1):
            key = (surah, ayah)
            if key in occupied:
                raise PassageBoundaryError(
                    f"Overlapping passage boundary at {surah}:{ayah}."
                )
            occupied.add(key)

        validated.append(PassageBoundary(
            boundary_id=boundary_id,
            surah_number=surah,
            start_ayah=start,
            end_ayah=end,
            status=status,
            rationale=rationale.strip(),
            sources=tuple(sources),
            reviewer=reviewer.strip() if isinstance(reviewer, str) else "",
            review_date=review_date.strip() if isinstance(review_date, str) else "",
        ))

    return tuple(sorted(validated, key=lambda p: (p.surah_number, p.start_ayah, p.end_ayah)))


def select_reviewed_passage(
    manifest: Any,
    *,
    surah_number: int,
    next_untouched_ayah: int,
    delivered_ayah_references: set[str] | frozenset[str],
    deferred_ayah_references: set[str] | frozenset[str],
) -> PassageBoundary:
    """Return only an approved complete passage starting exactly at next untouched ayah."""
    surah = _positive_int(surah_number, "surah_number")
    next_ayah = _positive_int(next_untouched_ayah, "next_untouched_ayah")
    if surah > 114:
        raise PassageBoundaryError("surah_number must be between 1 and 114.")
    passages = validate_manifest(manifest)
    matches = [
        passage for passage in passages
        if passage.surah_number == surah
        and passage.start_ayah == next_ayah
        and passage.status == APPROVED_STATUS
    ]
    if len(matches) != 1:
        raise PassageBoundaryPending(
            f"No uniquely approved passage begins at {surah}:{next_ayah}; review required."
        )

    selected = matches[0]
    used = set(delivered_ayah_references) | set(deferred_ayah_references)
    conflicts = [
        f"{surah}:{ayah}" for ayah in selected.ayahs
        if f"{surah}:{ayah}" in used
    ]
    if conflicts:
        raise PassageBoundaryError(
            "Passage intersects delivered/deferred ayahs: " + ", ".join(conflicts)
        )
    return selected
