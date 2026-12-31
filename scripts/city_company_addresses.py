#!/usr/bin/env python3
"""Link companies registered in Burgas or Pleven to the plot at their address.

A company is linked only when its street and number, or its housing estate and
block, belong to exactly one plot of the official cadastral export. Everything
else is counted and left out. Only company facts are kept: no persons, contacts,
entrances, floors or apartments. Sole traders are left out.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import re
import struct
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

from city_profiles import CITY
from company_register import FORMS
from refresh_business_addresses import CSV_NAME, address_kind_index, address_key, address_matches, as_of_date, clean, number_key, safe_text, street_key, valid_uic
from refresh_cadastre import archive_records

SHARDS = 64
TOWNS = {"burgas": "бургас", "pleven": "плевен"}
KINDS = {"street": "ул.", "boulevard": "бул.", "square": "пл."}
ESTATE = re.compile(r"(?<![а-я])(?:ж\.?\s*к\.?|комплекс|к-с)\s*[\"„“”«]?\s*([а-я][а-я .\-]{2,40}?)[\"“”»]?\s*,?\s*(?:бл\.?|блок)\s*(?:№\s*)?([0-9]{1,4})\s*[-\"„]?\s*([а-я](?![а-я.]))?", re.I)
QUARTER = re.compile(r"(?<![а-я])кв\.\s*[\"„“”«]?\s*([а-я][а-я \-]{2,40}?)[\"“”»]?\s*(?:,|$|ул|бул|№)", re.I)


def words(value: str) -> str:
    return " ".join(re.sub(r"[^а-я0-9]+", " ", value.lower()).split())


def block_key(address: str) -> tuple | None:
    """("меден рудник", "408б") for an address with exactly one estate and block."""
    found = list(ESTATE.finditer(clean(address)))
    return (words(found[0][1]), found[0][2].lstrip("0") + (found[0][3] or "").lower()) if len(found) == 1 else None


def quarters(address: str) -> set[str]:
    return {words(match[1]) for match in QUARTER.finditer(clean(address))}


def parcels(path: Path):
    """The official rows; archive_records verifies the structure of the export."""
    for _ in archive_records(path, CITY.district_label(CITY.label_bg + f" ({CITY.ekatte})")):
        pass
    with ZipFile(path) as archive:
        name = next(item for item in archive.namelist() if item.lower().endswith(".dbf"))
        with archive.open(name) as handle:
            header = handle.read(32)
            count, header_length, record_length = struct.unpack("<IHH", header[4:12])
            fields = [(field[:11].split(b"\0")[0].decode("ascii"), field[16]) for field in (handle.read(32) for _ in range((header_length - 33) // 32))]
            handle.read(1)
            for _ in range(count):
                raw, position, values = handle.read(record_length), 1, {}
                for name, length in fields:
                    if name in ("cadnum", "strename", "strnum", "immaddr"):
                        values[name] = raw[position:position + length].decode("utf-8").strip(" \x00")
                    position += length
                yield values


def reference(rows, stats: Counter) -> tuple[dict, dict, dict]:
    """Street and block addresses of every plot, and the quarters it states."""
    streets, blocks, stated = defaultdict(set), defaultdict(set), {}
    for row in rows:
        stats["plots"] += 1
        identifier, address = row["cadnum"], row["immaddr"]
        if not CITY.cadastral_id.fullmatch(identifier):
            continue
        stated[identifier] = quarters(address)
        street, number = street_key(row["strename"]), number_key(row["strnum"])
        if street and number:
            streets[("68134", *street, number)].add(identifier)  # The shared key format names one town only.
            stats["plots with a street number"] += 1
        block = block_key(address)
        if block:
            blocks[block].add(identifier)
            stats["plots with a block"] += 1
    return streets, blocks, stated


def companies(folder: Path, stats: Counter, archive=()) -> dict[str, dict]:
    csv.field_size_limit(16 * 1024 * 1024)
    town = re.compile(rf"(?:гр\.?\s*)?{TOWNS[CITY.key]}(?:\s*,\s*п\.?\s*к\.?\s*[^,]{{1,12}})?")
    result, seen, newest = {}, set(), {}
    for path in sorted(path for path in folder.iterdir() if CSV_NAME.fullmatch(path.name)):
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                form = " ".join((row.get("Правна форма") or "").split())
                uic, name = (row.get("ЕИК/ПИК") or "").strip(), safe_text(row.get("Фирма/Наименование"), 200)
                seen.add(uic)  # Also when it has since moved to another town.
                newest[uic] = max(newest.get(uic, ""), as_of_date(row.get("Състояние към дата")) or "")
                if form.lower() not in FORMS or not valid_uic(uic) or not name or not town.fullmatch(clean(row.get("Населено място")).lower()):
                    continue
                item = {"uic": uic, "name": name, "legal_form": form, "activity": safe_text(row.get("Предмет на дейност"), 400, True), "as_of": as_of_date(row.get("Състояние към дата")), "raw": clean(row.get("Адрес"))}
                if uic not in result or item["as_of"] > result[uic]["as_of"]:
                    result[uic] = item
    # A later row can say that the company moved away or was struck off.
    result = {uic: item for uic, item in result.items() if (item["as_of"] or "") >= newest[uic]}
    for row in archive:  # Older official entries, only for companies the extract does not have.
        uic = row["ЕИК/ПИК"]
        if uic not in seen and town.fullmatch(clean(row["Населено място"]).lower()):
            result[uic] = {"uic": uic, "name": row["Фирма/Наименование"], "legal_form": row["Правна форма"], "activity": "", "as_of": as_of_date(row["Състояние към дата"]), "raw": row["Адрес"]}
            stats["companies from the archive"] += 1
    stats["companies in the city"] = len(result)
    return result


def link(items: dict[str, dict], streets: dict, blocks: dict, stated: dict, stats: Counter) -> dict[str, list[dict]]:
    across, linked = address_kind_index(streets), defaultdict(list)
    for uic, item in sorted(items.items()):
        raw = item.pop("raw")
        key, block = address_key(raw), block_key(raw)
        label = None
        if key:
            found = address_matches(key, streets, across)
            kind = next(iter(next(iter(found.values())))) if len(found) == 1 else None
            label = f"{CITY.label_bg}, {KINDS[kind[1]]} {kind[2].title()} № {kind[3]}" if kind else None
        elif block:
            found = {identifier: None for identifier in blocks.get(block, ())}
            label = f"{CITY.label_bg}, ж.к. {block[0].title()}, бл. {block[1].upper()}"
        else:
            stats["address without a street number or block"] += 1
            continue
        way = "street" if key else "block"
        if len(found) != 1:
            stats[f"{way}: " + ("several plots" if found else "not in the cadastre")] += 1
            continue
        identifier = next(iter(found))
        # Villages joined to the city repeat street names, so the quarters must agree.
        ours, theirs = quarters(raw), stated.get(identifier, set())
        if (ours or theirs) and not ours & theirs:
            stats[f"{way}: another quarter"] += 1
            continue
        stats[f"{way}: linked"] += 1
        linked[identifier].append(item | {"registered_address": label})
    stats["linked companies"], stats["linked plots"] = sum(map(len, linked.values())), len(linked)
    return linked


def positions(path: Path, wanted: set[str], stats: Counter) -> dict[str, tuple[float, float]]:
    """A checked point inside the official outline of every linked plot."""
    import shapefile
    from build_boundary_snapshot import projection, transform_geometry, verified_interior_point
    from shapely.geometry import shape
    points = {}
    with ZipFile(path) as archive:
        stem = next(name for name in archive.namelist() if name.lower().endswith(".shp"))[:-4]
        transformer = projection(archive.read(stem + ".prj").decode("utf-8"))
        with archive.open(stem + ".shp") as shp, archive.open(stem + ".shx") as shx, shapefile.Reader(shp=shp, shx=shx) as reader:
            for row, geometry in zip(parcels(path), reader.iterShapes(), strict=True):
                if row["cadnum"] in wanted and geometry.shapeType == shapefile.POLYGON:
                    original = geometry.__geo_interface__
                    point = verified_interior_point(shape(original), shape(transform_geometry(original, transformer)), transformer)
                    if point:
                        points[row["cadnum"]] = point
    stats["plots on the map"] = len(points)
    return points


def build(linked: dict[str, list[dict]], stats: Counter, generated_at: str, commit: str, points: dict[str, tuple[float, float]]) -> dict[str, bytes]:
    shards = defaultdict(dict)
    for identifier, rows in linked.items():
        shards[hashlib.sha256(identifier.encode()).digest()[0] % SHARDS][identifier] = rows
    files = {f"plots-{number:03d}.json.gz": gzip.compress(json.dumps(shards[number], ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode(), 9, mtime=0) for number in range(SHARDS)}
    # One small list for the map and for the search by company.
    places = {identifier: {"lat": points[identifier][0], "lng": points[identifier][1], "address": rows[0]["registered_address"], "companies": [[row["uic"], row["name"]] for row in rows]} for identifier, rows in linked.items() if identifier in points}
    files["map.json.gz"] = gzip.compress(json.dumps(places, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode(), 9, mtime=0)
    evidence = {name: {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()} for name, payload in sorted(files.items())}
    identity = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()[:32]
    manifest = json.dumps({"version": 1, "snapshot_id": identity, "city": CITY.key, "generated_at": generated_at, "commit": commit, "counts": dict(sorted(stats.items())),
                           "registers": [{"code": "companies", "records": stats["linked companies"]}], "files": evidence}, ensure_ascii=False, sort_keys=True).encode()
    pointer = json.dumps({"version": 1, "snapshot_id": identity, "manifest_sha256": hashlib.sha256(manifest).hexdigest()}, sort_keys=True).encode()
    return files | {"manifest.json": manifest, "addresses-active.json": pointer}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if CITY.key not in TOWNS or not re.fullmatch(r"[a-f0-9]{40}", args.commit):
        raise SystemExit("PERMITS_CITY must be burgas or pleven, with a full source commit")
    stats = Counter()
    archive = args.archives / f"{CITY.source_key(0)}.zip"
    streets, blocks, stated = reference(parcels(archive), stats)
    from register_archive import rows as archive_rows
    linked = link(companies(args.source, stats, archive_rows()), streets, blocks, stated, stats)
    points = positions(archive, set(linked), stats)
    for name, count in stats.items():
        print(f"{name}: {count}", flush=True)
    if stats["linked companies"] < 500:
        raise ValueError("Too few companies were linked")
    if len(points) < len(linked) * 0.9:
        raise ValueError("Too few linked plots have a position")
    files = build(linked, stats, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), args.commit, points)
    args.output.mkdir(parents=True)
    for name, payload in files.items():
        (args.output / name).write_bytes(payload)


if __name__ == "__main__":
    main()
