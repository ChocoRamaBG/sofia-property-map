#!/usr/bin/env python3
"""Capture and merge Pleven Municipality construction registers.

The municipality publishes one Excel file a year for permits and one for
put-into-use certificates, with a sheet for each quarter. The importer reads the
links on the two official register pages, downloads the files one at a time and
stops on a missing year, an unknown sheet layout or a refusal by the site.

Only complete parcel identifiers create links. Many rows name just the planning
plot ("кв. 537, УПИ VII-656.60"); they are kept as documents without a plot.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import ssl
import time
from collections import Counter
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

if os.environ.setdefault("PERMITS_CITY", "pleven") != "pleven":
    raise SystemExit("This importer only supports PERMITS_CITY=pleven")

from build_registry_snapshot import MAX_LOCAL_BYTES, read_json, write_sharded_snapshot  # noqa: E402
from city_registers import clean, earlier_snapshot, key, load, merge, now, observation, pack, stated_date  # noqa: E402
from registry_sources import CORE_CODES, PLEVEN_PAGES  # noqa: E402

SITE = "https://pleven.bg/"
FIRST_YEAR = 2020
MAX_FILE_BYTES = 4 * 1024 * 1024
MAX_ROWS = 3000
TITLES = {"building_permits": re.compile(r"Разрешения за строеж (20[0-9]{2})\s*г.*"),
          # The 2026 link misspells the word; both published spellings are accepted.
          "exploitation_certificates": re.compile(r"Удостоверения за въвеждане в екс?плоатация (20[0-9]{2})\s*г.*")}
QUARTERS = ("Първо тримесечие", "Второ тримесечие", "Трето тримесечие", "Четвърто тримесечие")
MUNICIPALITY = "Община Плевен"


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found, self.href, self.text = [], None, ""

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href, self.text = dict(attrs).get("href"), ""

    def handle_data(self, data):
        self.text += data

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            self.found.append((clean(self.text), self.href))
            self.href = None


def fetch(url: str, limit: int) -> tuple[bytes, str | None]:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc != "pleven.bg":
        raise ValueError("A register link leaves the official municipal site")
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    request = Request(url, headers={"User-Agent": "SofiaPermits-open-data-refresh/1.0 (+https://sofiapermits.site.je/about.html)"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=60, context=context) as response:
                if urlsplit(response.url).netloc != "pleven.bg":
                    raise ValueError("The municipal site redirected a register file elsewhere")
                payload = response.read(limit + 1)
                modified = response.headers.get("Last-Modified")
        except HTTPError as error:
            raise ValueError(f"The municipal site answered HTTP {error.code} for {url}") from error
        except (TimeoutError, OSError):
            if attempt == 2:
                raise
            time.sleep(10)
            continue
        if not payload or len(payload) > limit:
            raise ValueError("A municipal register file is empty or exceeds its size limit")
        return payload, modified
    raise ValueError("The municipal site did not answer")


def yearly_links(page: str, code: str) -> dict[int, str]:
    parser = Links()
    parser.feed(page)
    result = {}
    for text, href in parser.found:
        if not href.lower().endswith(".xlsx"):
            continue
        match = TITLES[code].fullmatch(text)
        if match is None:
            raise ValueError(f"Unrecognized register file: {text}")
        year, url = int(match[1]), urljoin(SITE, href)
        if result.setdefault(year, url) != url:
            raise ValueError("Two files state the same register year")
    if not result or sorted(result) != list(range(FIRST_YEAR, max(result) + 1)) or max(result) < date.today().year - 1:
        raise ValueError("The published yearly registers have a gap or no recent year")
    return result


def cell(value) -> str:
    if isinstance(value, (datetime, date)):
        return value.strftime("%d.%m.%Y")
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return clean(value)


def read_workbook(payload: bytes) -> list[dict]:
    from openpyxl import load_workbook
    book = load_workbook(io.BytesIO(payload), read_only=True, data_only=True)
    sheets = []
    for sheet in book.worksheets:
        rows = [[cell(value) for value in row[:12]] for row in sheet.iter_rows(max_row=MAX_ROWS + 1, values_only=True)]
        if len(rows) > MAX_ROWS:
            raise ValueError("A register sheet exceeds its row limit")
        while rows and not any(rows[-1]):
            rows.pop()
        sheets.append({"name": clean(sheet.title), "rows": rows})
    book.close()
    return sheets


def capture(output: Path, delay: float) -> dict:
    files = []
    for code in CORE_CODES:
        page, _ = fetch(PLEVEN_PAGES[code], MAX_FILE_BYTES)
        for year, url in sorted(yearly_links(page.decode("utf-8"), code).items()):
            time.sleep(max(1, delay))
            payload, modified = fetch(url, MAX_FILE_BYTES)
            stamp = parsedate_to_datetime(modified).date().isoformat() if modified else None
            files.append({"source_code": code, "year": year, "url": url, "modified": stamp, "sheets": read_workbook(payload)})
    result = {"version": 1, "status": "complete", "captured_at": now(), "expected_files": len(files), "files": files}
    pack(result, output)
    return result


def documents(file: dict, captured_at: str, stats: Counter) -> list[dict]:
    code, year = file["source_code"], file["year"]
    # A document cannot be issued after its file was last changed, so a mistyped
    # later date stays unknown instead of becoming the newest permit.
    latest = min([datetime.fromisoformat(captured_at).date()] + ([date.fromisoformat(file["modified"])] if file["modified"] else []))
    names = [sheet["name"] for sheet in file["sheets"] if sheet["rows"]]
    if not names or names != list(QUARTERS[:len(names)]) or (year < latest.year and len(names) != 4):
        raise ValueError(f"The {year} register lacks its quarterly sheets")
    result = []
    for sheet in file["sheets"]:
        if not sheet["rows"]:
            continue
        rows = sheet["rows"]
        heading = [key(value) for value in rows[1]] if len(rows) > 1 else []
        expected = "дата на разрешението за строеж" if code == "building_permits" else "дата на удостоверение"
        subject = "обект наименование" if code == "building_permits" else "строеж-наименование"
        if str(year) not in rows[0][0] or len(heading) < 4 or heading[:2] != ["№", expected] or not heading[2].startswith(subject) or heading[3] != "местонахождение" or any(heading[4:]):
            raise ValueError(f"The {year} register changed its columns: {rows[:2]}")
        for row in rows[2:]:
            number, day, subject_text, place, *rest = [*row, "", "", "", ""][:max(4, len(row))]
            if any(rest):
                raise ValueError(f"A {year} register row has an untitled value: {row}")
            if not subject_text and not place:
                stats["blank_rows"] += bool(number or day)
                continue
            values = {"№": number, "Дата": day, "Обект": subject_text, "Местоположение": place}
            values = {name: value for name, value in values.items() if value} | {"Издател": MUNICIPALITY, "Регистър за година": str(year)}
            result.append(observation(code, values, stated_date(day, latest), f"№ {number} / {day}" if number else f"{year}, без посочен номер", captured_at, stats))
    return result


def build(captured: dict, previous: dict | None) -> tuple[dict, dict]:
    if captured.get("version") != 1 or captured.get("status") != "complete" or not captured.get("files") or len(captured["files"]) != captured.get("expected_files"):
        raise ValueError("The Pleven register capture is incomplete")
    stats, observed = {code: Counter() for code in CORE_CODES}, []
    for code in CORE_CODES:
        years = [file["year"] for file in captured["files"] if file["source_code"] == code]
        if years != list(range(FIRST_YEAR, max(years, default=0) + 1)):
            raise ValueError("The saved yearly registers have a gap")
    for file in captured["files"]:
        observed += documents(file, captured["captured_at"], stats[file["source_code"]])
    snapshot = merge(observed, captured["captured_at"], previous, {"building_permits": 2500, "exploitation_certificates": 800}, "pleven-municipal-files")
    return snapshot, {code: dict(counter) for code, counter in stats.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    first = commands.add_parser("capture")
    first.add_argument("--output", type=Path, required=True)
    first.add_argument("--delay", type=float, default=2)
    second = commands.add_parser("build")
    second.add_argument("--capture", type=Path, required=True)
    second.add_argument("--previous", type=Path)
    second.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "capture":
        print(f"Complete capture: {len(capture(args.output, args.delay)['files'])} files")
        return
    previous = earlier_snapshot(read_json(args.previous, MAX_LOCAL_BYTES)) if args.previous else None
    snapshot, stats = build(load(args.capture), previous)
    manifest, size = write_sharded_snapshot(snapshot, args.output)
    parcels = {plot for row in snapshot["documents"] for plot in row["cadastral_ids"]}
    print(json.dumps({"documents": len(snapshot["documents"]), "parcels": len(parcels), "shards": len(manifest["documents"]), "bytes": size, "rows": stats}, ensure_ascii=False))


if __name__ == "__main__":
    main()
