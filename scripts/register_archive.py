#!/usr/bin/env python3
"""Company addresses from the official open-data files of the Commercial Register.

Source: data.egov.bg, dataset 2df0c2af-e769-4397-be33-fcbe269806f3 (CC0), saved by
the owner by hand because the portal does not admit automated programs. Each
file holds one day's changes. Only incorporated companies are kept, with UIC,
name, legal form, seat, street or block and the date of that entry: no persons,
contacts, entrances, floors, apartments or activities.

The importers use a row only for a company absent from the regular extract.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import re
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from refresh_business_addresses import FIELD_MAP, STREET_MARKER, clean, safe_text, valid_uic

DATA = Path(__file__).with_name("data") / "register-archive.csv.gz"
FORMS = {"EOOD": "Еднолично дружество с ограничена отговорност", "OOD": "Дружество с ограничена отговорност", "AD": "Акционерно дружество",
         "EAD": "Еднолично акционерно дружество", "SD": "Събирателно дружество", "KD": "Командитно дружество", "KDA": "Командитно дружество с акции"}
COLUMNS = ["uic", "name", "legal_form", "settlement", "address", "as_of"]
UNIT = re.compile(r"[\s,;/(-]*(?<![а-яa-z])(?:ап(?:артамент)?|ет(?:аж)?|вх(?:од)?|офис|ателие|стая)(?![а-я]).*", re.I)
EMPTY = re.compile(r"[\s\-–—.№_]*")


def text(node, key: str) -> str:
    value = node.get(key) if isinstance(node, dict) else None
    value = value[0] if isinstance(value, list) and value else value
    value = value.get("_") if isinstance(value, dict) else value
    value = " ".join(value.split()) if isinstance(value, str) else ""
    return "" if EMPTY.fullmatch(value) else safe_text(value, 120)


def seats(node):
    """Registered offices only; correspondence and branch addresses have other names."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "Seat":
                yield from value
            elif key != "$":
                yield from seats(value)
    elif isinstance(node, list):
        for item in node:
            yield from seats(item)


def address(node: dict) -> str:
    """The same wording as the regular extract, without entrance, floor and apartment."""
    estate, street, number, block = (UNIT.sub("", text(node, key)) for key in ("HousingEstate", "Street", "StreetNumber", "Block"))
    parts = []
    if estate:
        parts.append(estate if re.match(r"(?:ж\.?\s*к|кв|к-с|комплекс|м-ст|местност|в\.?\s*з)", estate, re.I) else "ж.к. " + estate)
    if street and number:
        parts.append(("" if STREET_MARKER.search(street) else "бул./ул. ") + f"{street} № {number}")
    if block:
        parts.append("бл. " + re.sub(r"^\s*(?:бл\.?|блок)\s*", "", block, flags=re.I))
    return ", ".join(parts)


def read_day(document: dict, latest: dict, status: dict) -> None:
    for message in document["Message"]:
        for body in message["Body"]:
            for deeds in body.get("Deeds", []):
                for deed in deeds.get("Deed", []) if isinstance(deeds, dict) else []:
                    facts = deed["$"]
                    uic, name = facts.get("UIC", ""), safe_text(facts.get("CompanyName"), 200)
                    status[uic] = (facts.get("DeedStatus"), name, FORMS.get(facts.get("LegalForm")))
                    for seat in seats(deed.get("SubDeed", [])):
                        entry = seat.get("$", {})
                        if entry.get("FieldOperation") == "Erase" or not seat.get("Address"):
                            continue
                        node = seat["Address"][0]
                        moment = entry.get("FieldEntryDate", "")
                        if re.match(r"20\d\d-\d\d-\d\dT", moment) and moment >= latest.get(uic, ("",))[0]:
                            foreign = text(node, "CountryCode") not in ("", "BGR")
                            latest[uic] = (moment, "" if foreign else text(node, "Settlement"), "" if foreign else address(node))


def file_day(name: str) -> str:
    found = re.search(r"(20\d\d)(\d\d)(\d\d)", name)
    if found:
        return "".join(found.groups())
    found = re.search(r"(\d\d)(\d\d)(20\d\d)", name)
    if not found:
        raise ValueError("A file without a date in its name")
    return found[3] + found[2] + found[1]


def build(path: Path) -> tuple[bytes, Counter]:
    latest, status, stats = {}, {}, Counter()
    with ZipFile(path) as archive:
        for name in sorted(archive.namelist(), key=file_day):
            read_day(json.loads(archive.read(name).decode("utf-8-sig")), latest, status)
            stats["days"] += 1
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(COLUMNS)
    for uic, (moment, settlement, place) in sorted(latest.items()):
        state, name, form = status[uic]
        if not form or not valid_uic(uic) or not name or not settlement:
            stats["not a company with an address"] += 1
        elif state == "C":
            stats["closed"] += 1
        else:
            stats["companies"] += 1
            writer.writerow([uic, name, form, settlement, place, moment[:10]])
    return gzip.compress(output.getvalue().encode(), 9, mtime=0), stats


def rows(path: Path | None = None):
    """Rows with the column names of the regular extract."""
    path = DATA if path is None else path
    if not path.is_file():
        return
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != COLUMNS:
            raise ValueError("Unexpected columns in the register archive")
        for row in reader:
            day = ".".join(reversed(row["as_of"].split("-")))
            yield {column: "" for column in FIELD_MAP.values()} | {
                FIELD_MAP["uic"]: row["uic"], FIELD_MAP["query"]: row["uic"], FIELD_MAP["name"]: row["name"], FIELD_MAP["legal_form"]: row["legal_form"],
                FIELD_MAP["country"]: "България", FIELD_MAP["settlement"]: clean(row["settlement"]), FIELD_MAP["address"]: clean(row["address"]), FIELD_MAP["as_of"]: day}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="The portal's ZIP of JSON files, kept outside the repository")
    args = parser.parse_args()
    payload, stats = build(args.source)
    DATA.write_bytes(payload)
    print(dict(stats), f"{len(payload) // 1024} KB")


if __name__ == "__main__":
    main()
