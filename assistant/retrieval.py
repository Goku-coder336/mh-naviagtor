"""Find matching rows in the fixed, human-checked list of public pages (sources/sources.csv).

No general knowledge and no internet: if no row matches, the result says so.
Rows that are placeholders, or not yet checked (no url, no last_checked date or no reviewer),
are never returned.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

SOURCES = Path(__file__).resolve().parent.parent / "sources" / "sources.csv"
COLUMNS = ["id", "publisher", "title", "url", "scope_area", "service_type", "age_group",
           "language", "last_checked", "reviewed_by"]
PLACEHOLDER = "PLACEHOLDER"
ANY = {"", "all", "any", "england", "national"}  # a row with one of these applies everywhere / to everyone
STOPWORDS = {"a", "an", "the", "i", "me", "my", "to", "of", "for", "in", "on", "and", "or", "is", "are",
             "can", "do", "how", "what", "where", "who", "get", "find", "about", "with", "near", "there",
             "it", "be", "you", "we", "your", "our", "please", "need", "want", "help", "service", "services"}


@dataclass
class Result:
    rows: list[dict] = field(default_factory=list)

    @property
    def found(self) -> bool:
        return bool(self.rows)


def load_sources(path: str | Path = SOURCES) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"sources.csv must have exactly these columns: {COLUMNS}")
        return [{k: (v or "").strip() for k, v in row.items()} for row in reader]


def is_usable(row: dict) -> bool:
    """A row can be shown only once a person has checked it."""
    if any(PLACEHOLDER in row.get(k, "").upper() for k in COLUMNS):
        return False
    return all(row.get(k) for k in ("publisher", "title", "url", "last_checked", "reviewed_by"))


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS and len(w) > 1}


def _fits(row_value: str, wanted: str | None) -> bool:
    if not wanted:
        return True
    have = row_value.lower()
    return have in ANY or wanted.lower() in {v.strip() for v in have.split(";")}


def search(question: str, area: str | None = None, service_type: str | None = None,
           age_group: str | None = None, rows: list[dict] | None = None, limit: int = 3) -> Result:
    rows = load_sources() if rows is None else rows
    q = words(question)
    scored = []
    for row in rows:
        if not is_usable(row):
            continue
        if not (_fits(row["scope_area"], area) and _fits(row["service_type"], service_type)
                and _fits(row["age_group"], age_group)):
            continue
        text = " ".join(row[k] for k in ("title", "publisher", "service_type", "scope_area"))
        score = len(q & words(text))
        if score > 0:
            scored.append((score, row["id"], row))
    scored.sort(key=lambda t: (-t[0], t[1]))
    return Result([r for _, _, r in scored[:limit]])
