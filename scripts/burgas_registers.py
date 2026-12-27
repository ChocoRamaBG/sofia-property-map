#!/usr/bin/env python3
"""Capture and merge Burgas Municipality construction registers.

The municipality publishes yearly CSV files on data.egov.bg. ``capture`` uses the
portal's documented read-only JSON API with one paced request at a time. The
portal refuses GitHub's servers, so run it on an ordinary computer and commit the
saved file; the workflow builds from that dated file. A refusal is reported and
never worked around. Incomplete or unrecognized listings, files and column
layouts stop the import.

Links use only a complete land-parcel identifier stated in the row. Building or
apartment identifiers are not shortened to a parcel, and nothing is matched by
address. Names of natural persons in the older applicant columns are omitted.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import ssl
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import UUID

if os.environ.setdefault("PERMITS_CITY", "burgas") != "burgas":
    raise SystemExit("This importer only supports PERMITS_CITY=burgas")

from build_registry_snapshot import (  # noqa: E402
    MAX_LOCAL_BYTES, parse_json, read_json, source_info, validate_snapshot, write_sharded_snapshot,
)
from registry_sources import BURGAS_ORGANISATION, CORE_CODES  # noqa: E402

API = "https://data.egov.bg/api/"
ORGANISATION_NAME = "Община Бургас"
CERTIFICATE_DATASET = "7af811a7-3810-4e7c-aa83-d434237ac679"
PERMIT_DATASET = re.compile(r"Регистър на издадените разрешителни за строеж (?:за )?(20[0-9]{2})\s*г\.?")
CERTIFICATE_RESOURCE = re.compile(r"Регистър на обектите, въведени в експлоатация (20[0-9]{2})\s*г\.?")
FIRST_PERMIT_YEAR, FIRST_CERTIFICATE_YEAR = 2016, 2003
MAX_RESPONSE_BYTES = 16 * 1024 * 1024
MAX_ROWS = 5000
# A full parcel ID may end a sentence, but may not continue as a building ID.
PARCEL_ID = re.compile(r"(?<![0-9.])([0-9]{5}\.[0-9]{1,6}\.[0-9]{1,6})(?![0-9])(?!\.[0-9])")
ANY_ID = re.compile(r"(?<![0-9.])[0-9]{5}\.[0-9]{1,6}\.[0-9]{1,6}")
OFFICES = ("Възраждане", "Долно Езерово", "Зора", "Изгрев", "Освобождение", "Приморие")
MUNICIPALITY = "Община Бургас"
LEGAL_FORM = re.compile(r"(?<![\w])(?:ЕООД|ООД|ЕАД|АД|КД|СД|КДА|АДСИЦ|ДЗЗД|ЕТ|ДП|ЕООДД)(?![\w])", re.IGNORECASE)
PUBLIC_BODY = re.compile(r"(?:общин|министерств|агенци|държава|дирекци|областн|университет|училищ|гимнази|болниц|фондаци|сдружени|читалищ|църк|църкв|митрополи|епархи|централн|център|институт|етажна собственост|кооперац|предприяти|съюз|клуб|пристанищ|дружеств|фонд|банка|съвет|архив|театър|музе|посолств|консулств)", re.IGNORECASE)
PERSON_INITIAL = re.compile(r"(?<!\w)[А-ЯA-Z][а-яa-z]?\s?\.\s?[А-ЯA-Z][\w-]{2,}")
SAVED = Path(__file__).resolve().parent / "data" / "burgas-registers.json.gz"
MAX_SAVED_BYTES = 8 * 1024 * 1024
# This file titles only its first columns. Its cells follow the exact order of
# the same office's 2023 and 2025 files, checked when it was first imported.
UNTITLED_LAYOUTS = {"b4f0e1fc-327b-4fb0-bf97-117d5f37d3fa": {4: "Издател", 5: "Обект", 6: "Местоположение", 7: "Категория на строежа"}}
WITHHELD = "Физическо лице — името не се показва"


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


class Portal:
    def __init__(self, delay: float):
        self.delay, self.last = max(1.1, delay), 0.0
        self.context = ssl.create_default_context()
        self.context.minimum_version = ssl.TLSVersion.TLSv1_2

    def post(self, method: str, body: dict) -> dict:
        for attempt in range(4):
            time.sleep(max(0, self.delay - (time.monotonic() - self.last)))
            self.last = time.monotonic()
            request = Request(API + method, data=json.dumps(body).encode("utf-8"), headers={
                "Content-Type": "application/json", "Accept": "application/json",
                "User-Agent": "SofiaPermits-open-data-refresh/1.0 (+https://sofiapermits.site.je/about.html)"})
            try:
                with urlopen(request, timeout=60, context=self.context) as response:
                    if response.url != API + method:
                        raise ValueError("The open-data portal redirected an API request")
                    payload = response.read(MAX_RESPONSE_BYTES + 1)
            except HTTPError as error:
                if error.code not in (429, 502, 503, 504) or attempt == 3:
                    # State the portal's own explanation; a refusal is never worked around.
                    reason = re.sub(r"<[^>]+>|\s+", " ", error.read(4096).decode("utf-8", "replace"))
                    raise ValueError(f"The open-data portal answered HTTP {error.code} to {method} (server: {error.headers.get('Server')}): {clean(reason)[:600]}") from error
                stated = error.headers.get("Retry-After", "")
                time.sleep(min(120, int(stated)) if stated.isdigit() else 65)
                continue
            except (TimeoutError, OSError):
                if attempt == 3:
                    raise
                time.sleep(15)
                continue
            if len(payload) > MAX_RESPONSE_BYTES:
                raise ValueError("An open-data response exceeds its byte limit")
            value = json.loads(payload)
            if not isinstance(value, dict) or value.get("success") is not True:
                raise ValueError(f"The open-data portal refused {method}")
            return value
        raise ValueError("The open-data portal did not answer")

    def listing(self, method: str, criteria: dict, name: str) -> list[dict]:
        value = self.post(method, {"criteria": criteria, "records_per_page": 100, "page_number": 1})
        rows = value.get(name)
        if not isinstance(rows, list) or value.get("total_records") != len(rows) or not 1 <= len(rows) <= 100:
            raise ValueError(f"{method} did not return its complete stated listing")
        for row in rows:
            UUID(row["uri"])
        if len({row["uri"] for row in rows}) != len(rows):
            raise ValueError("An open-data listing repeats an item")
        return rows


def yearly(rows, pattern, first_year: int, exact: bool) -> dict[int, dict]:
    result = {}
    for row in rows:
        match = pattern.fullmatch(clean(row.get("name")))
        if match is None:
            if exact:
                raise ValueError(f"Unrecognized yearly register: {clean(row.get('name'))}")
            continue
        if int(match[1]) in result:
            raise ValueError("Two registers state the same year")
        result[int(match[1])] = row
    if not result or sorted(result) != list(range(first_year, max(result) + 1)) or max(result) < date.today().year - 1:
        raise ValueError("The published yearly registers have a gap or no recent year")
    return result


def office(name: str) -> str | None:
    """The issuing administrative centre is stated in the published file name."""
    folded = clean(name).casefold().replace("o", "о")  # One title uses a Latin o.
    found = [item for item in OFFICES if item.casefold() in folded]
    if not found and "община бургас" in folded:
        return None
    if len(found) != 1:
        raise ValueError(f"The issuing centre of a permit register is unrecognized: {name}")
    return found[0]


def capture(output: Path, delay: float) -> dict:
    portal = Portal(delay)
    organisation = portal.post("getOrganisationDetails", {"org_uri": BURGAS_ORGANISATION})["data"]
    if clean(organisation.get("name")) != ORGANISATION_NAME or type(organisation.get("id")) is not int:
        raise ValueError("The publishing organisation is not Burgas Municipality")
    datasets = portal.listing("listDatasets", {"org_ids": [organisation["id"]], "keywords": "строеж"}, "datasets")
    if any(row.get("org_id") != organisation["id"] for row in datasets):
        raise ValueError("The permit listing contains another publisher")
    plan = []
    for year, dataset in sorted(yearly(datasets, PERMIT_DATASET, FIRST_PERMIT_YEAR, False).items()):
        for row in portal.listing("listResources", {"dataset_uri": dataset["uri"]}, "resources"):
            office(row["name"])
            plan.append(("building_permits", year, row))
    certificates = portal.listing("listResources", {"dataset_uri": CERTIFICATE_DATASET}, "resources")
    for year, row in sorted(yearly(certificates, CERTIFICATE_RESOURCE, FIRST_CERTIFICATE_YEAR, True).items()):
        plan.append(("exploitation_certificates", year, row))
    files = []
    for position, (code, year, row) in enumerate(plan, 1):
        value = portal.post("getResourceData", {"resource_uri": row["uri"]})
        rows = value.get("data")
        if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS or any(not isinstance(item, list) or len(item) > 40 for item in rows):
            raise ValueError(f"A register file is empty or not tabular: {row['name']} {year}")
        files.append({"source_code": code, "year": year, "resource": row["uri"], "name": clean(row["name"]),
                      "version": clean(row.get("version")), "updated_at": clean(row.get("updated_at")), "rows": rows})
        if position % 20 == 0 or position == len(plan):
            print(f"Captured {position}/{len(plan)} register files", flush=True)
    result = {"version": 1, "status": "complete", "captured_at": now(), "organisation": BURGAS_ORGANISATION,
              "expected_files": len(plan), "files": files}
    save(result, output)
    return result


def without_names(captured: dict) -> dict:
    """Remove natural persons' names before anything is stored or committed."""
    for file in captured["files"]:
        fields, start = layout(file["rows"], file["source_code"], file.get("resource", ""))
        for position in [index for index, name in fields.items() if name in ("Възложител", "Забележка")]:
            for row in file["rows"][start:]:
                if position < len(row) and clean(row[position]):
                    row[position] = public_applicant(clean(row[position])) if fields[position] == "Възложител" else public_note(clean(row[position]))
    return captured


def public_note(text: str) -> str:
    return "Има забележка в регистъра" if PERSON_INITIAL.search(text) else text


def save(captured: dict, output: Path) -> None:
    payload = json.dumps(without_names(captured), ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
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


def check_complete(captured: dict) -> None:
    """The saved years must be gapless, wherever the capture was made."""
    if captured.get("version") != 1 or captured.get("status") != "complete" or captured.get("organisation") != BURGAS_ORGANISATION or not isinstance(captured.get("files"), list) or len(captured["files"]) != captured.get("expected_files") or not captured["files"]:
        raise ValueError("The Burgas register capture is incomplete")
    if len({file["resource"] for file in captured["files"]}) != len(captured["files"]):
        raise ValueError("The Burgas register capture repeats a file")
    for code, first in (("building_permits", FIRST_PERMIT_YEAR), ("exploitation_certificates", FIRST_CERTIFICATE_YEAR)):
        years = {file["year"] for file in captured["files"] if file["source_code"] == code}
        if years != set(range(first, max(years, default=0) + 1)) or max(years) < datetime.fromisoformat(captured["captured_at"]).year - 1:
            raise ValueError("The saved yearly registers have a gap or no recent year")


def column(label: str, code: str) -> str | None:
    """Give one published heading a stable field name; None ignores it."""
    text = key(label)
    if not text or text.startswith("регистър на "):
        return None
    if text in ("№ по ред", "разрешение за строеж"):
        return None
    if text == "№":
        return None if code == "exploitation_certificates" else "№"
    if text in ("№/дата на издаване", "дата и година на издаване"):
        return "Удостоверение"
    if text in ("наименование на строежа", "строеж"):
        return "Обект"
    if text.startswith("местонахождение"):
        return "Местоположение"
    if text == "дата":
        return "Дата"
    if text.startswith("влязло в сила"):
        return "Влязло в сила на"
    if text.startswith("издадено от"):
        return "Издател"
    if text.startswith("категория на строежа"):
        return "Категория на строежа"
    if text == "възложител":
        return "Възложител"
    if text in ("зп, рзп", "зп/кв.м", "рзп/кв.м"):
        return {"зп, рзп": "ЗП, РЗП", "зп/кв.м": "ЗП, кв.м", "рзп/кв.м": "РЗП, кв.м"}[text]
    if text == "забележка":
        return "Забележка"
    if text == "платени такси":
        return None  # An administrative fee is not evidence about the plot.
    if "жилища" in text:
        return "Жилища и паркоместа"
    raise ValueError(f"Unrecognized register heading: {clean(label)}")


HEADING_MARKERS = ("наименование на строежа", "строеж", "№", "№ по ред", "разрешение за строеж", "дата", "влязло в сила на", "забележка")


def is_heading(row: list) -> bool:
    cells = [key(value) for value in row if clean(value)]
    return bool(cells) and (all(cell in HEADING_MARKERS or cell.startswith("регистър на ") for cell in cells) or "местонахождение" in " ".join(cells) and any(cell in ("наименование на строежа", "строеж") for cell in cells))


def layout(rows: list[list], code: str, resource: str = "") -> tuple[dict[int, str], int]:
    fields, start = {}, 0
    for row in rows[:8]:
        if any(clean(value) for value in row) and not is_heading(row):
            break
        for position, label in enumerate(row):
            name = column(label, code)
            if name is None:
                continue
            if name in fields.values() and fields.get(position) != name:
                raise ValueError(f"A register repeats the column {name}")
            if position in fields and fields[position] != name:
                raise ValueError("Two headings claim one register column")
            fields[position] = name
        start += 1
    for position, name in UNTITLED_LAYOUTS.get(resource, {}).items():
        if position in fields or name in fields.values():
            raise ValueError("A register with a known untitled layout has changed")
        fields[position] = name
    required = {"Обект", "Местоположение"} | ({"№", "Дата"} if code == "building_permits" else {"Удостоверение"})
    if not required.issubset(fields.values()):
        raise ValueError(f"A register lacks required columns: {sorted(required - set(fields.values()))}")
    return fields, start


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


def public_applicant(text: str) -> str:
    """Keep organisations; never publish the name of a natural person."""
    kept, withheld = [], False
    for part in re.split(r"[;\n]|\s(?=[0-9]\s?\.\s?[^0-9\s])|,(?![^„“\"]*[“\"])", text):
        part = re.sub(r"^\s*[0-9]\s?\.\s*", "", part).strip(" -–,")
        if not part:
            continue
        if (LEGAL_FORM.search(part) or PUBLIC_BODY.search(part)) and not PERSON_INITIAL.search(part) and not re.search(r"(?<!\w)ЕТ(?!\w)", part) and not re.search(r"\sи\s[А-Я]\.", part):
            kept.append(part)
        else:
            withheld = True
    return "; ".join(dict.fromkeys(kept + ([WITHHELD] if withheld else [])))


def documents(file: dict, captured_at: str, stats: Counter) -> list[dict]:
    code, year = file["source_code"], file["year"]
    captured = datetime.fromisoformat(captured_at).date()
    try:
        fields, start = layout(file["rows"], code, file.get("resource", ""))
    except ValueError as error:
        raise ValueError(f"{file['name']} {year}: {error}") from error
    centre = office(file["name"]) if code == "building_permits" else None
    result = []
    for row in file["rows"][start:]:
        values = {name: clean(row[position]) for position, name in fields.items() if position < len(row)}
        values = {name: value for name, value in values.items() if value not in ("", "-", "–", ".")}
        if not values.get("Обект") and not values.get("Местоположение"):
            stats["blank_rows"] += bool(any(clean(value) for value in row))
            continue
        if is_heading(row):
            stats["repeated_headings"] += 1
            continue
        for name in ("Дата", "Влязло в сила на"):
            if name in values:
                values[name] = spreadsheet_date(values[name], year)
        if "Възложител" in values:
            values["Възложител"] = public_applicant(values["Възложител"])
        if "Забележка" in values:
            values["Забележка"] = public_note(values["Забележка"])
        identity = values.get("Удостоверение" if code == "exploitation_certificates" else "№")
        if code == "exploitation_certificates":
            values["Издател"] = MUNICIPALITY
            issued = stated_date(values.get("Удостоверение", ""), captured)
        else:
            values.setdefault("Издател", f"ЦАУ {centre}" if centre else MUNICIPALITY)
            if centre:
                values["Район"] = f"ЦАУ „{centre}“"
            issued = stated_date(values.get("Дата", ""), captured)
        values["Регистър за година"] = str(year)
        serialized = json.dumps(values, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        searched = "\n".join(value for value in values.values())
        ids = sorted(set(PARCEL_ID.findall(searched)))
        stats["rows"] += 1
        stats["linked" if ids else "suffix_identifier_only" if ANY_ID.search(searched) else "no_identifier"] += 1
        stats["undated"] += issued is None
        document = {"source_code": code, "document_hash": hashlib.sha256((code + "\0" + serialized).encode("utf-8")).hexdigest(),
                    "record_key": (identity or f"{year}, без посочен номер")[:190], "raw_fields": values,
                    "snapshot_file": f"{code}-{captured.isoformat()}.json", "snapshot_date": captured.isoformat(),
                    "cadastral_ids": ids, "imported_at": captured_at}
        if issued:
            document["issued_at"] = issued
        result.append(document)
    if not result:
        raise ValueError(f"No records were read from {file['name']} {year}")
    return result


def build(captured: dict, previous: dict | None) -> tuple[dict, dict]:
    captured_at = captured["captured_at"]
    day = datetime.fromisoformat(captured_at).date().isoformat()
    kept = {} if previous is None else {(row["source_code"], row["document_hash"]): row for row in previous["documents"]}
    earlier, stats, loaded = set(kept), {code: Counter() for code in CORE_CODES}, Counter()
    imports = [] if previous is None else list(previous.get("imports", []))
    for file in captured["files"]:
        for document in documents(file, captured_at, stats[file["source_code"]]):
            kept[(document["source_code"], document["document_hash"])] = document
            loaded[document["source_code"]] += 1
    for code in CORE_CODES:
        if loaded[code] < 1000:
            raise ValueError("A Burgas register capture is unexpectedly small")
        imports.append({"source_code": code, "source_file": f"{code}-{day}.json", "imported_at": captured_at,
                        "records_loaded": loaded[code], "rows_seen": loaded[code], "snapshot_date": day,
                        "notes": "Complete published yearly files. Earlier observations retained; exact parcel identifiers only."})
    snapshot = {"version": 1, "generated_at": now(), "sources": [source_info(code, f"{code}-{day}.json", day) for code in CORE_CODES],
                "documents": sorted(kept.values(), key=lambda row: (row["source_code"], row["document_hash"])), "imports": imports,
                "completion": {"status": "complete", "kind": "burgas-open-data", "sources": list(CORE_CODES), "finished_at": now()}}
    if not earlier.issubset(kept):
        raise ValueError("The merge would remove earlier evidence")
    validate_snapshot(snapshot)
    return snapshot, {code: dict(counter) for code, counter in stats.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    first = commands.add_parser("capture")
    first.add_argument("--output", type=Path, default=SAVED)
    first.add_argument("--delay", type=float, default=1.3)
    third = commands.add_parser("import", help="Store a JSON capture downloaded from the portal's API in a browser")
    third.add_argument("--input", type=Path, required=True)
    third.add_argument("--output", type=Path, default=SAVED)
    second = commands.add_parser("build")
    second.add_argument("--capture", type=Path, default=SAVED)
    second.add_argument("--previous", type=Path)
    second.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "capture":
        result = capture(args.output, args.delay)
        print(f"Complete capture: {len(result['files'])} files")
        return
    if args.command == "import":
        captured = read_json(args.input, MAX_LOCAL_BYTES)
        check_complete(captured)
        save(captured, args.output)
        print(f"Stored {len(captured['files'])} files without personal names: {args.output}")
        return
    previous = read_json(args.previous, MAX_LOCAL_BYTES) if args.previous else None
    if previous is not None and previous.get("documents") == [] and "version" not in previous:
        previous = None  # The publisher confirmed that this city has no earlier data.
    captured = load(args.capture)
    check_complete(captured)
    print(f"Registers as captured on {captured['captured_at']}")
    snapshot, stats = build(captured, previous)
    manifest, size = write_sharded_snapshot(snapshot, args.output)
    parcels = {plot for row in snapshot["documents"] for plot in row["cadastral_ids"]}
    print(json.dumps({"documents": len(snapshot["documents"]), "parcels": len(parcels), "shards": len(manifest["documents"]), "bytes": size, "rows": stats}, ensure_ascii=False))


if __name__ == "__main__":
    main()
