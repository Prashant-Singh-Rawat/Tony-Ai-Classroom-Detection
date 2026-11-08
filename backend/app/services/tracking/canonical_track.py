"""
backend/app/services/tracking/canonical_track.py — Canonical Track ID Normalization
===================================================================================
Standardizes all track ID representations across models, tracker, database, and UI:
Examples:
  1, "1", "001", "track_1", "track_001", "anon_1", "anon_001", "ANON_001", "ANON_1"
all resolve to the canonical representation:
  "anon_001"
"""

from __future__ import annotations

import re
from typing import Optional


def canonicalize_track_id(raw_id: Optional[str | int]) -> Optional[str]:
    """
    Normalizes any variant of a track ID into canonical "anon_00X" format.
    Returns None if raw_id is None, empty, or contains no digits.
    """
    if raw_id is None:
        return None

    s = str(raw_id).strip()
    if not s:
        return None

    # Extract all digits
    digits = re.findall(r"\d+", s)
    if not digits:
        return s.lower()

    # Take the last contiguous integer sequence (e.g. "track_2" -> 2, "anon_002" -> 2)
    track_num = int(digits[-1])
    return f"anon_{track_num:03d}"


def get_track_aliases(track_id: Optional[str | int]) -> list[str]:
    """
    Returns all common string representations for a given track ID
    so lookups can match regardless of frontend or historical format.
    """
    canon = canonicalize_track_id(track_id)
    if not canon:
        return []

    digits = re.findall(r"\d+", canon)
    if not digits:
        return [canon]

    d_int = int(digits[-1])
    return [
        canon,                           # "anon_001"
        f"anon_{d_int}",                 # "anon_1"
        f"track_{d_int:03d}",            # "track_001"
        f"track_{d_int}",                # "track_1"
        str(d_int),                      # "1"
        f"{d_int:03d}",                  # "001"
        canon.upper(),                   # "ANON_001"
        f"ANON_{d_int}",                 # "ANON_1"
        f"TRACK_{d_int:03d}",            # "TRACK_001"
        f"TRACK_{d_int}",                # "TRACK_1"
    ]

