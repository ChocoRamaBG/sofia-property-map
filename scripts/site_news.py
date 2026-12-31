"""What each published update added, for the "What's new" list of one city.

Every kind of data has its own small file, because the updates run side by side.
It holds counts, plot identifiers, document types and dates: never a name.
"""
from __future__ import annotations

import io
import json
import posixpath
from collections import Counter
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from city_profiles import CITY
from deploy_site_ftps import read_remote

KINDS = ("registry", "planning", "companies")
MAX_BYTES = 512 * 1024
MAX_UPDATES = 26  # Half a year of weekly updates.
MAX_ITEMS = 60
GATHER = timedelta(days=7)


def registry_update(previous: list[dict], current: list[dict]) -> dict | None:
    """New documents, and earlier ones whose official row now reads differently."""
    from registry_facets import LARGE, build_filter_facets
    facets, positions = build_filter_facets(current)
    known = {(row["source_code"], row["document_hash"]) for row in previous}
    numbers = {(row["source_code"], row.get("record_key")) for row in previous}
    counts, items, seen, changed = Counter(), [], set(), 0
    for row in current:
        number = (row["source_code"], row.get("record_key"))
        if (row["source_code"], row["document_hash"]) in known or row["source_code"].endswith("_legacy"):
            continue
        if number in numbers:
            changed += 1
            continue
        if number in seen:
            continue
        seen.add(number)
        counts[row["source_code"]] += 1
        if row["cadastral_ids"]:
            items.append({"code": row["source_code"], "plot": row["cadastral_ids"][0], "plots": len(row["cadastral_ids"]), "issued_at": row.get("issued_at"), "large": bool(facets["values"][positions[(row["source_code"], row["document_hash"])]][3] & LARGE)})
    if not counts and not changed:
        return None
    items.sort(key=lambda item: (item["large"], item["issued_at"] or "", item["plot"]), reverse=True)
    return {"counts": dict(counts), "changed": changed, "items": items[:MAX_ITEMS]}


def growth_update(previous: dict | None, manifest: dict) -> dict | None:
    """Registers that grew, from the totals of two manifests."""
    if previous is None:
        return None
    before = {row["code"]: row["records"] for row in previous["registers"]}
    grown = {row["code"]: row["records"] - before[row["code"]] for row in manifest["registers"] if row["records"] > before.get(row["code"], row["records"])}
    if not grown:
        return None
    labels = {row["code"]: [row["label_bg"], row["label_en"]] for row in manifest["registers"] if row["code"] in grown and "label_bg" in row}
    return {"counts": grown, "changed": 0, "items": []} | ({"labels": labels} if labels else {})


def add(history: dict | None, update: dict | None, now: str, gather: bool = False) -> dict:
    history = history or {"version": 1, "updates": []}
    earlier = history["updates"]
    # Companies are checked every day; one entry then covers a week.
    if update and gather and earlier and datetime.fromisoformat(now) - datetime.fromisoformat(earlier[0]["at"]) < GATHER:
        since = earlier[0].get("since", earlier[0]["at"])
        if datetime.fromisoformat(now) - datetime.fromisoformat(since) < GATHER:
            update = update | {"since": since, "counts": dict(Counter(earlier[0]["counts"]) + Counter(update["counts"]))}
            earlier = earlier[1:]
    updates = ([{"at": now, **update}] if update else []) + earlier
    return {"version": 1, "checked_at": now, "updates": updates[:MAX_UPDATES]}


def record(ftp, kind: str, update: dict | None) -> None:
    """Note the check, also when nothing changed. Called after publication."""
    if kind not in KINDS:
        raise ValueError("Unknown kind of news")
    path = f"{CITY.private}/news-{kind}.json"
    names = {posixpath.basename(name.rstrip("/")) for name in ftp.nlst(CITY.private)}
    history = json.loads(read_remote(ftp, path, MAX_BYTES)) if posixpath.basename(path) in names else None
    payload = json.dumps(add(history, update, datetime.now(timezone.utc).isoformat(timespec="seconds"), kind == "companies"), ensure_ascii=False, separators=(",", ":")).encode()
    if len(payload) > MAX_BYTES:
        raise ValueError("The news file exceeds its limit")
    temporary = f"{path}.{uuid4().hex}.pending"
    ftp.storbinary(f"STOR {temporary}", io.BytesIO(payload))
    if read_remote(ftp, temporary, MAX_BYTES) != payload:
        raise ValueError("The news file was not stored correctly")
    ftp.rename(temporary, path)
    print(f"Recorded {kind} news: {sum(update['counts'].values()) if update else 0} new, {update['changed'] if update else 0} changed")
