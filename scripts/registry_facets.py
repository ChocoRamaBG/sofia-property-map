"""Compact filters derived from individual original register observations.

Districts come only from a stated district field. Addresses come only from an
address field or an explicit address marker in the scope. Description tags are
literal keyword matches in object descriptions, not cadastral classifications.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date

from document_facts import BITS, FACT_MASK, GROUPS, document_bits, shown
from project_scale import LARGE, WHOLE, project_scale

REFERENCE_FORMAT = "tuple-v2-facets"
MAX_FACET_VALUES = 100000
MAX_DISTRICTS = 2000
COVERAGE_KEYS = {"district_document_count", "dated_document_count", "address_document_count", "description_document_count", "total_document_count"}

DESCRIPTION_TAGS = (
    {"key": "housing", "label_bg": "В описанието: жилище", "label_en": "Description mentions housing", "bit": 1,
     "pattern": r"жилищ|еднофамил|многофамил|апартамент"},
    {"key": "business", "label_bg": "В описанието: бизнес", "label_en": "Description mentions business", "bit": 2,
     "pattern": r"офис|административ|магазин|търгов|ресторант|хотел"},
    {"key": "infrastructure", "label_bg": "В описанието: инфраструктура", "label_en": "Description mentions infrastructure", "bit": 4,
     "pattern": r"улиц|път|канализ|водопровод|кабел|трафопост|електр|газопровод"},
    {"key": "public", "label_bg": "В описанието: обществен обект", "label_en": "Description mentions a public facility", "bit": 8,
     "pattern": r"училищ|детск|болниц|спорт|образов|медицин"},
    {"key": "parking", "label_bg": "В описанието: гараж / паркинг", "label_en": "Description mentions garages / parking", "bit": 16,
     "pattern": r"гараж|паркинг"},
)
DESCRIPTION_MASK = 31
# Version 2 adds how big the described project is; version 3 adds the facts in
# document_facts.py and what each register states. Published earlier snapshots
# stay valid and are checked against the rules they were built with.
FACETS_VERSION = 3
PROJECT_SCALES = (
    {"key": "whole", "label_bg": "Цяла сграда", "label_en": "Whole building", "bit": WHOLE},
    {"key": "large", "label_bg": "Голяма сграда", "label_en": "Large building", "bit": LARGE},
)
SCALE_MASK = WHOLE | LARGE

FACT_GROUPS = [{"key": group["key"], "label_bg": group["bg"], "label_en": group["en"], "sources": list(group["sources"]),
                "options": [{"key": item["key"], "label_bg": item["bg"], "label_en": item["en"], "bit": BITS[item["key"]]} for item in shown(group)]} for group in GROUPS]
# What a register states about its documents, under one name for each meaning.
REGISTER_FIELDS = (
    ("number", "Номер на документа", "Document number", ("№", "номер", "удостоверение", "разрешение за строеж", "виза")),
    ("effective", "Дата на влизане в сила", "Date of entry into force", ("влязло в сила на", "влязъл в сила на", "влязло в сила", "дата на влязъл в сила")),
    ("issuer", "Издател", "Issuer", ("издател", "issuer")),
    ("client", "Възложител", "Client", ("възложител", "инвеститор")),
    ("supervisor", "Строителен надзор", "Construction supervisor", ("надзор", "строителен надзор")),
    ("object", "Описание на строежа", "Project description", ("обект", "строеж/обект", "строеж / обект")),
    ("category", "Категория на строежа", "Construction category", ("категория на строежа",)),
    ("area", "Площ на сградата", "Building area", ("зп, рзп", "зп, кв.м", "рзп, кв.м")),
    ("homes", "Брой жилища и паркоместа", "Homes and parking spaces", ("жилища и паркоместа",)),
    ("basis", "Правно основание", "Legal basis", ("основание",)),
    ("district", "Район", "District", ("район", "district")),
    ("location", "Местоположение и УПИ", "Location and plot", ("местоположение", "обхват", "обхват и идентификатори", "адрес")),
)

DISTRICT_FIELDS = {"район", "district"}
ADDRESS_FIELDS = {"адрес", "address"}
SCOPE_FIELDS = {"местоположение", "обхват", "обхват и идентификатори", "scope and identifiers", "scope", "location"}
OBJECT_FIELDS = {"обект", "строеж/обект", "строеж / обект", "object", "construction / object", "construction/object"}
ADDRESS_MARKER = re.compile(r"(?:^|[,;\n])\s*(?:адрес|address)(?:\s*:\s*|\s+)([^\n]+)", re.IGNORECASE)


def normalized_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip())


def normalized_key(value: str) -> str:
    return normalized_text(value).casefold()


def stated_text(value) -> str:
    if not isinstance(value, str):
        return ""
    text = value.strip()
    return "" if text.casefold() in ("", "-", "—", "–", "n/a", "null", "няма") else text


def observation_facets(document: dict, version: int = FACETS_VERSION) -> tuple[str | None, str | None, str | None, int, int, bool]:
    """Return district key/label, issue date, address bit, tags and object coverage."""
    district = None
    address = False
    objects = []
    for field, value in document["raw_fields"].items():
        key = normalized_key(field)
        text = stated_text(value)
        if not text:
            continue
        if key in DISTRICT_FIELDS and district is None:
            district = normalized_text(text)
        if key in ADDRESS_FIELDS:
            address = True
        elif key in SCOPE_FIELDS:
            marker = ADDRESS_MARKER.search(text)
            if marker and stated_text(marker[1]):
                address = True
        if key in OBJECT_FIELDS:
            objects.append(text)
    object_text = "\n".join(objects).casefold()
    tag_mask = sum(tag["bit"] for tag in DESCRIPTION_TAGS if re.search(tag["pattern"], object_text))
    if version == 2:
        for text in objects:
            tag_mask |= project_scale(text)
    if version >= 3:
        tag_mask |= document_bits(document["source_code"], document["raw_fields"])
    # Never use capture/import dates or effective dates as a document issue date.
    return normalized_key(district) if district else None, district, document.get("issued_at"), int(address), tag_mask, bool(objects)


def build_filter_facets(documents: list[dict], version: int = FACETS_VERSION) -> tuple[dict, dict[tuple[str, str], int]]:
    """Deduplicate per-observation tuples; parcel refs store one dictionary index."""
    ordered = sorted(documents, key=lambda item: (item["source_code"], item["document_hash"]))
    observations = [(document, observation_facets(document, version)) for document in ordered]
    district_labels = {}
    district_counts = Counter()
    tag_counts = Counter()
    scale_counts = Counter()
    fact_counts = Counter()
    dates = []
    coverage = {"district_document_count": 0, "dated_document_count": 0, "address_document_count": 0,
                "description_document_count": 0, "total_document_count": len(ordered)}
    for _, (key, label, issued_at, address, tags, has_description) in observations:
        if key is not None:
            if len(key) > 200 or len(label) > 200:
                raise ValueError("A stated district exceeds the compact filter bounds")
            district_labels.setdefault(key, label)
            district_counts[key] += 1
            coverage["district_document_count"] += 1
        if issued_at is not None:
            dates.append(issued_at)
            coverage["dated_document_count"] += 1
        coverage["address_document_count"] += address
        coverage["description_document_count"] += int(has_description)
        for tag in DESCRIPTION_TAGS:
            if tags & tag["bit"]:
                tag_counts[tag["key"]] += 1
        for scale in PROJECT_SCALES:
            if tags & scale["bit"]:
                scale_counts[scale["key"]] += 1
        if version >= 3:
            for name, bit in BITS.items():
                fact_counts[name] += bool(tags & bit)
    districts = [{"key": key, "label": district_labels[key], "document_count": district_counts[key]} for key in sorted(district_labels)]
    district_positions = {row["key"]: position for position, row in enumerate(districts)}
    values = []
    positions = {}
    refs = {}
    for document, (key, _, issued_at, address, tags, _) in observations:
        value = (district_positions[key] if key is not None else None, issued_at, address, tags)
        if value not in positions:
            positions[value] = len(values)
            values.append(list(value))
        identity = (document["source_code"], document["document_hash"])
        if identity in refs:
            raise ValueError("Repeated source/document identity while preparing filters")
        refs[identity] = positions[value]
    facets = {"version": version, "districts": districts, "values": values,
              "date_min": min(dates) if dates else None, "date_max": max(dates) if dates else None,
              "address_document_count": coverage["address_document_count"], "coverage": coverage,
              "description_tags": [{key: tag[key] for key in ("key", "label_bg", "label_en", "bit")} | {"document_count": tag_counts[tag["key"]]} for tag in DESCRIPTION_TAGS]}
    if version >= 2:
        facets["project_scales"] = [scale | {"document_count": scale_counts[scale["key"]]} for scale in PROJECT_SCALES]
    if version >= 3:
        facets["fact_groups"] = [group | {"options": [option | {"document_count": fact_counts[option["key"]]} for option in group["options"]]} for group in FACT_GROUPS]
        facets["registers"] = register_statistics(ordered)
    validate_filter_facets(facets)
    return facets, refs


def register_statistics(documents: list[dict]) -> list[dict]:
    """Count what every register states, without interpreting any value."""
    rows = {}
    for document in documents:
        row = rows.setdefault(document["source_code"], {"documents": 0, "linked": 0, "dates": [], "fields": Counter()})
        row["documents"] += 1
        row["linked"] += bool(document["cadastral_ids"])
        if document.get("issued_at"):
            row["dates"].append(document["issued_at"])
        stated = {normalized_key(field) for field, value in document["raw_fields"].items() if (stated_text(value) if isinstance(value, str) else value is not None)}
        for key, _, _, names in REGISTER_FIELDS:
            row["fields"][key] += any(name in stated for name in names)
    return [{"code": code, "documents": row["documents"], "linked": row["linked"], "dated": len(row["dates"]),
             "date_min": min(row["dates"], default=None), "date_max": max(row["dates"], default=None),
             "fields": [{"key": key, "label_bg": bg, "label_en": en, "document_count": row["fields"][key]} for key, bg, en, _ in REGISTER_FIELDS if row["fields"][key]]}
            for code, row in sorted(rows.items())]


def valid_date(value) -> bool:
    if value is None:
        return True
    if not isinstance(value, str) or re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is None:
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def valid_count(value) -> bool:
    return type(value) is int and 0 <= value <= MAX_FACET_VALUES


def validate_filter_facets(facets, current: bool = True) -> None:
    """Reject malformed or unbounded filter metadata before processing refs.

    An index that is already published keeps the rules it was built with, so its
    option list may differ from today's (current=False).
    """
    if not isinstance(facets, dict) or type(facets.get("version")) is not int or not 1 <= facets["version"] <= FACETS_VERSION:
        raise ValueError("Unsupported compact registry filter contract")
    mask = DESCRIPTION_MASK | (SCALE_MASK if facets["version"] >= 2 else 0) | ((FACT_MASK if current else (1 << 60) - 1) if facets["version"] >= 3 else 0)
    districts = facets.get("districts")
    values = facets.get("values")
    if not isinstance(districts, list) or len(districts) > MAX_DISTRICTS or not isinstance(values, list) or len(values) > MAX_FACET_VALUES:
        raise ValueError("Compact registry filters exceed their dictionary bounds")
    seen = set()
    for district in districts:
        if not isinstance(district, dict) or not all(isinstance(district.get(key), str) and 1 <= len(district[key]) <= 200 for key in ("key", "label")) or district["key"] != normalized_key(district["label"]) or district["key"] in seen or not valid_count(district.get("document_count")):
            raise ValueError("Malformed or repeated stated district")
        seen.add(district["key"])
    seen_values = set()
    for value in values:
        if not isinstance(value, list) or len(value) != 4 or (value[0] is not None and (type(value[0]) is not int or not 0 <= value[0] < len(districts))) or not valid_date(value[1]) or type(value[2]) is not int or value[2] not in (0, 1) or type(value[3]) is not int or not 0 <= value[3] <= mask or (value[3] & LARGE and not value[3] & WHOLE):
            raise ValueError("Malformed per-observation filter tuple")
        identity = tuple(value)
        if identity in seen_values:
            raise ValueError("Compact filter dictionary repeats a tuple")
        seen_values.add(identity)
    if not valid_date(facets.get("date_min")) or not valid_date(facets.get("date_max")) or ((facets.get("date_min") is None) != (facets.get("date_max") is None)) or (facets.get("date_min") is not None and facets["date_min"] > facets["date_max"]):
        raise ValueError("Compact filters have invalid issue-date bounds")
    coverage = facets.get("coverage")
    if not isinstance(coverage, dict) or set(coverage) != COVERAGE_KEYS or not all(valid_count(value) for value in coverage.values()) or any(value > coverage["total_document_count"] for value in coverage.values()) or facets.get("address_document_count") != coverage["address_document_count"]:
        raise ValueError("Compact filter coverage counts are invalid")
    tags = facets.get("description_tags")
    if not isinstance(tags, list) or len(tags) != len(DESCRIPTION_TAGS):
        raise ValueError("Compact description tags are invalid")
    for expected, tag in zip(DESCRIPTION_TAGS, tags):
        if not isinstance(tag, dict) or any(tag.get(key) != expected[key] for key in ("key", "label_bg", "label_en", "bit")) or not valid_count(tag.get("document_count")) or tag["document_count"] > coverage["total_document_count"]:
            raise ValueError("Compact description tag metadata is invalid")
    scales = facets.get("project_scales")
    if facets["version"] == 1:
        if "project_scales" in facets:
            raise ValueError("Project scales require the second filter version")
    elif not isinstance(scales, list) or len(scales) != len(PROJECT_SCALES) or any(
            not isinstance(scale, dict) or {key: scale.get(key) for key in expected} != expected or not valid_count(scale.get("document_count"))
            for expected, scale in zip(PROJECT_SCALES, scales)):
        raise ValueError("Compact project scale metadata is invalid")
    if facets["version"] < 3:
        if "fact_groups" in facets or "registers" in facets:
            raise ValueError("Document facts require the third filter version")
        return
    groups = facets.get("fact_groups")
    if not isinstance(groups, list) or (current and [{**group, "options": [{key: value for key, value in option.items() if key != "document_count"} for option in group["options"]]} for group in groups] != FACT_GROUPS) \
            or not all(valid_count(option.get("document_count")) for group in groups for option in group["options"]):
        raise ValueError("Compact document fact metadata is invalid")
    registers = facets.get("registers")
    if not isinstance(registers, list) or len(registers) > 12 or not all(
            isinstance(row, dict) and set(row) == {"code", "documents", "linked", "dated", "date_min", "date_max", "fields"} and isinstance(row["code"], str)
            and all(valid_count(row[key]) for key in ("documents", "linked", "dated")) and valid_date(row["date_min"]) and valid_date(row["date_max"])
            and isinstance(row["fields"], list) and all(isinstance(field, dict) and set(field) == {"key", "label_bg", "label_en", "document_count"} and valid_count(field["document_count"]) for field in row["fields"])
            for row in registers):
        raise ValueError("Register statistics are invalid")
