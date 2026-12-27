"""Shared rules for city registers read from published municipal tables."""
from __future__ import annotations

import gzip
import hashlib
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from build_registry_snapshot import MAX_LOCAL_BYTES, parse_json, source_info, validate_snapshot
from registry_sources import CORE_CODES

MAX_SAVED_BYTES = 8 * 1024 * 1024
# A full parcel ID may end a sentence or follow an abbreviation such as "ид.",
# but may not continue as a building ID or start inside a longer number.
PARCEL_ID = re.compile(r"(?<![0-9])(?<![0-9]\.)([0-9]{5}\.[0-9]{1,6}\.[0-9]{1,6})(?![0-9])(?!\.[0-9])")
ANY_ID = re.compile(r"(?<![0-9])[0-9]{5}\.[0-9]{1,6}\.[0-9]{1,6}")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clean(value) -> str:
    if value is None:
        return ""
    if not isinstance(value, (str, int, float)):
        raise ValueError("A register cell is not a scalar value")
    return re.sub(r"\s+", " ", str(value)).strip()


def key(value) -> str:
    return re.sub(r"\s*/\s*", "/", clean(value).casefold()).rstrip(" .:/")


def stated_date(text: str, latest: date) -> str | None:
    """Return one real calendar date; ambiguous or future values stay unknown."""
    found = set()
    for match in re.finditer(r"(?<![0-9])([0-9]{1,2})\.\s?([0-9]{1,2})\.\s?((?:20)?[0-9]{2})(?![0-9])", text):
        found.add((int(match[3]) + (2000 if len(match[3]) == 2 else 0), int(match[2]), int(match[1])))
    for match in re.finditer(r"(?<![0-9])(20[0-9]{2})[/-]([0-9]{1,2})[/-]([0-9]{1,2})(?![0-9])", text):
        found.add((int(match[1]), int(match[2]), int(match[3])))
    if len(found) != 1:
        return None
    try:
        value = date(*found.pop())
    except ValueError:
        return None
    return value.isoformat() if date(2000, 1, 1) <= value <= latest else None


def spreadsheet_date(text: str, year: int) -> str:
    """Undo a CSV export that wrote a date cell as its spreadsheet day number.

    Converted only when the day falls in the register's year or the next one.
    """
    if re.fullmatch(r"[34][0-9]{4}", text):
        value = date(1899, 12, 30) + timedelta(days=int(text))
        if value.year in (year, year + 1):
            return value.strftime("%d.%m.%Y")
    return text


def pack(captured: dict, output: Path) -> None:
    payload = json.dumps(captured, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    packed = gzip.compress(payload, 9, mtime=0)
    if len(packed) > MAX_SAVED_BYTES:
        raise ValueError("The saved register capture exceeds its size limit")
    output.parent.mkdir(parents=True, exist_ok=True)
    pending = output.with_name(output.name + ".pending")
    pending.write_bytes(packed)
    pending.replace(output)


def load(path: Path) -> dict:
    if path.stat().st_size > MAX_SAVED_BYTES:
        raise ValueError("The saved register capture exceeds its size limit")
    with gzip.open(path, "rb") as handle:
        payload = handle.read(MAX_LOCAL_BYTES + 1)
    if len(payload) > MAX_LOCAL_BYTES:
        raise ValueError("The saved register capture exceeds its processing limit")
    return parse_json(payload.decode("utf-8"))


def observation(code: str, values: dict, issued: str | None, record_key: str, captured_at: str, stats: Counter, pattern: re.Pattern = PARCEL_ID) -> dict:
    """One immutable register row with its exact parcel links."""
    serialized = json.dumps(values, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    searched = "\n".join(values.values())
    ids = sorted(set(pattern.findall(searched)))
    day = datetime.fromisoformat(captured_at).date().isoformat()
    stats["rows"] += 1
    stats["linked" if ids else "suffix_identifier_only" if ANY_ID.search(searched) else "no_identifier"] += 1
    stats["undated"] += issued is None
    document = {"source_code": code, "document_hash": hashlib.sha256((code + "\0" + serialized).encode("utf-8")).hexdigest(),
                "record_key": record_key[:190], "raw_fields": values, "snapshot_file": f"{code}-{day}.json", "snapshot_date": day,
                "cadastral_ids": ids, "imported_at": captured_at}
    if issued:
        document["issued_at"] = issued
    return document


def merge(observed: list[dict], captured_at: str, previous: dict | None, minimum: dict[str, int], kind: str) -> dict:
    """Combine one complete capture with every earlier observation."""
    day = datetime.fromisoformat(captured_at).date().isoformat()
    kept = {} if previous is None else {(row["source_code"], row["document_hash"]): row for row in previous["documents"]}
    earlier, loaded = set(kept), Counter(row["source_code"] for row in observed)
    kept.update({(row["source_code"], row["document_hash"]): row for row in observed})
    imports = [] if previous is None else list(previous.get("imports", []))
    for code in CORE_CODES:
        if loaded[code] < minimum[code]:
            raise ValueError("A city register capture is unexpectedly small")
        imports.append({"source_code": code, "source_file": f"{code}-{day}.json", "imported_at": captured_at,
                        "records_loaded": loaded[code], "rows_seen": loaded[code], "snapshot_date": day,
                        "notes": "Complete published yearly files. Earlier observations retained; exact parcel identifiers only."})
    snapshot = {"version": 1, "generated_at": now(), "sources": [source_info(code, f"{code}-{day}.json", day) for code in CORE_CODES],
                "documents": sorted(kept.values(), key=lambda row: (row["source_code"], row["document_hash"])), "imports": imports,
                "completion": {"status": "complete", "kind": kind, "sources": list(CORE_CODES), "finished_at": now()}}
    if not earlier.issubset(kept):
        raise ValueError("The merge would remove earlier evidence")
    validate_snapshot(snapshot)
    return snapshot


def earlier_snapshot(value: dict | None) -> dict | None:
    """The publisher marks a city without hosted registers by an empty list."""
    return None if value is not None and value.get("documents") == [] and "version" not in value else value
