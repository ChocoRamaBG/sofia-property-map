#!/usr/bin/env python3
"""Index companies of the Commercial Register by name.

The source is the owner's own extract of portal.registryagency.bg. Only
incorporated companies are kept, and only name, UIC, legal form, seat town and
date: no persons, addresses, contacts or activities. Sole traders are left out,
because their name is a person's name.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from refresh_business_addresses import CSV_NAME, as_of_date, safe_text, valid_uic

FORMS = {"еднолично дружество с ограничена отговорност": "ЕООД", "дружество с ограничена отговорност": "ООД", "акционерно дружество": "АД", "еднолично акционерно дружество": "ЕАД",
         "събирателно дружество": "СД", "командитно дружество": "КД", "командитно дружество с акции": "КДА", "еднолично дружество с променлив капитал": "ЕДПК", "дружество с променлив капитал": "ДПК"}
SHARDS = 256
MINIMUM = 200_000


def name_key(name: str) -> str:
    """The same as company_key() in public/company-register.php."""
    return re.sub(r"[^0-9a-zа-я]", "", name.lower())


def shard(key: str) -> int:
    return hashlib.sha256(key.encode()).digest()[0]


def town(value: str) -> str:
    found = re.match(r"((?:гр|с|к\.\s?к)\.?\s*[А-Яа-я][А-Яа-я .-]{1,40}?)\s*(?:,|$)", " ".join((value or "").split()))
    return found[1] if found else ""


def companies(folder: Path, stats: Counter, archive=()) -> dict[str, tuple]:
    csv.field_size_limit(16 * 1024 * 1024)
    result, seen, newest = {}, set(), {}
    files = sorted(path for path in folder.iterdir() if CSV_NAME.fullmatch(path.name))
    if not files:
        raise ValueError("The extract has no files")
    for path in files:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                stats["rows"] += 1
                form = FORMS.get(" ".join((row.get("Правна форма") or "").split()).lower())
                uic, name = (row.get("ЕИК/ПИК") or "").strip(), safe_text(row.get("Фирма/Наименование"), 200)
                seen.add(uic)
                newest[uic] = max(newest.get(uic, ""), as_of_date(row.get("Състояние към дата")) or "")
                if not form or not valid_uic(uic) or not name or not name_key(name):
                    stats["left out"] += 1
                    continue
                item = (as_of_date(row.get("Състояние към дата")), name, form, town(row.get("Населено място")))
                if uic not in result or item[0] > result[uic][0]:
                    result[uic] = item
    # A later row can say that the company was struck off.
    result = {uic: item for uic, item in result.items() if (item[0] or "") >= newest[uic]}
    for row in archive:  # Older official entries, only for companies the extract does not have.
        uic, name = row["ЕИК/ПИК"], row["Фирма/Наименование"]
        if uic not in seen and name_key(name):
            result[uic] = (as_of_date(row["Състояние към дата"]), name, FORMS[row["Правна форма"].lower()], town(row["Населено място"]))
            stats["from the archive"] += 1
    stats["companies"] = len(result)
    return result


def build(items: dict[str, tuple], generated_at: str) -> dict[str, bytes]:
    shards = defaultdict(lambda: defaultdict(list))
    for uic, (day, name, form, seat) in sorted(items.items()):
        key = name_key(name)
        shards[shard(key)][key].append([uic, form, seat, day])
    files = {f"names-{number:03d}.json.gz": gzip.compress(json.dumps(shards[number], ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode(), 9, mtime=0) for number in range(SHARDS)}
    evidence = {name: {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()} for name, payload in sorted(files.items())}
    identity = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()[:32]
    manifest = json.dumps({"version": 1, "snapshot_id": identity, "generated_at": generated_at, "registers": [{"code": "companies", "records": len(items)}], "files": evidence}, sort_keys=True).encode()
    pointer = json.dumps({"version": 1, "snapshot_id": identity, "manifest_sha256": hashlib.sha256(manifest).hexdigest()}, sort_keys=True).encode()
    return files | {"manifest.json": manifest, "company-active.json": pointer}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    stats = Counter()
    from register_archive import rows as archive_rows
    items = companies(args.source, stats, archive_rows())
    if len(items) < MINIMUM:
        raise ValueError("The extract is incomplete")
    files = build(items, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    args.output.mkdir(parents=True)
    for name, payload in files.items():
        (args.output / name).write_bytes(payload)
    print(dict(stats), f"{len(files)} files, {sum(map(len, files.values())) // 1024} KB")


if __name__ == "__main__":
    main()
