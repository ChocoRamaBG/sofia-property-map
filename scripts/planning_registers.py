#!/usr/bin/env python3
"""Read Sofia's planning registers and prepare one private snapshot.

Sources are public pages of nag.sofia.bg: development plans and applications,
planning orders, change-of-use permits, council reports, construction control
orders and planned expropriations. Links to the official page of every permit,
certificate and visa come from the same site.

A record is linked to a plot only through a full cadastral identifier that it
states. Names of natural persons, fines and administrative-offence cases are
never kept. Every register must return the total it announces, or nothing is
prepared.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import http.cookiejar
import json
import re
import time
import urllib.parse
import urllib.request
import zlib
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

HOST = "https://nag.sofia.bg"
SOFIA = ZoneInfo("Europe/Sofia")
PAUSE = 0.6
SHARDS = 256
LIST_ROWS = 4000
MAX_FILE_BYTES = 9_500_000
MAX_PLOTS_SHOWN = 40
ID = re.compile(r"(?<![0-9.])([0-9]{5}\.[0-9]{1,6}\.[0-9]{1,6})((?:\.[0-9]{1,6}){0,2})(?![0-9])")

# key, label, label_en; the order fixes the bits of the filter index.
OPTIONS = {
    "plans": (
        ("plan-visa", "Поискана виза", "Visa requested"),
        ("visa-issued", "Издадена виза", "Visa issued"),
        ("plan-request", "Поискан нов план (ПУП)", "New plan requested"),
        ("plan-procedure", "План в процедура", "Plan in procedure"),
        ("plan-force", "Влязъл в сила план", "Plan in force"),
        ("plan-special", "Проект по чл. 135а", "Project under art. 135a"),
        ("plan-stopped", "Спрян или обжалван план", "Plan stopped or appealed"),
    ),
    "orders": (
        ("order-allow", "Разрешен нов план", "New plan allowed"),
        ("order-approve", "Одобрен или изменен план", "Plan approved or amended"),
        ("order-refuse", "Отказан или прекратен план", "Plan refused or ended"),
        ("order-other", "Друга заповед", "Other order"),
    ),
    "other": (
        ("change-use", "Променено предназначение на обект", "Changed use of a unit"),
        ("council-report", "Доклад до общинския съвет", "Report to the council"),
        ("building-passport", "Технически паспорт", "Building passport"),
        ("kiosk-permit", "Разрешен павилион или автомат", "Kiosk or vending machine permit"),
    ),
    "limits": (
        ("limit-expropriation", "Предвидено отчуждаване", "Planned expropriation"),
        ("limit-removal", "Заповед за премахване на строеж", "Order to remove a structure"),
        ("limit-stop", "Спрян или опасен строеж", "Stopped or dangerous building"),
        ("limit-movable", "Премахване на павилион или реклама", "Removal of a kiosk or sign"),
    ),
}
GROUP_LABELS = {
    "plans": ("Планове и заявления", "Plans and applications"),
    "orders": ("Заповеди за плана", "Planning orders"),
    "other": ("Други решения", "Other decisions"),
    "limits": ("Ограничения и рискове", "Restrictions and risks"),
}
BITS = {key: 1 << position for position, key in enumerate(key for options in OPTIONS.values() for key, _, _ in options)}
REGISTERS = {
    "plans": ("Подробни устройствени планове и заявления", "Development plans and applications", "/SearchDevelopmentPlans/Index"),
    "orders": ("Градоустройствени заповеди", "Planning orders", "/registerurbanplanningorders"),
    "change": ("Разрешения за промяна на предназначението", "Change-of-use permits", "/RegisterChangeOfPurposePortal"),
    "reports": ("Доклади до Столичния общински съвет", "Reports to the municipal council", "/registerchiefarchitectreports"),
    "control": ("Заповеди на строителния контрол", "Construction control orders", "/registerconstructioncontrolorders"),
    "expropriation": ("Имоти, подлежащи на отчуждаване", "Plots subject to expropriation", "/RegisterExpropriation"),
}
LINKED_DOCUMENTS = {"b": "/RegisterBuildingPermitsPortal/Index", "c": "/RegisterCertificateForExploitationBuildings", "v": "/RegisterVisasOfProection"}


class Page(HTMLParser):
    """The search form fields and the rows of a plain result table."""

    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.forms, self.rows, self.form, self.select, self.cell = [], [], None, None, None
        self.feed(text)

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if tag == "form":
            self.form = {"id": values.get("id") or "", "action": values.get("action") or "", "fields": {}, "options": defaultdict(list)}
            self.forms.append(self.form)
        elif self.form is not None and tag == "input" and values.get("name") and values.get("type") not in ("submit", "button", "checkbox"):
            self.form["fields"].setdefault(values["name"], values.get("value") or "")
        elif self.form is not None and tag == "select" and values.get("name"):
            self.select = values["name"]
            self.form["fields"].setdefault(self.select, "")
        elif self.select and self.form is not None and tag == "option" and values.get("value"):
            self.form["options"][self.select].append(values["value"])
        elif tag == "tr":
            self.rows.append([])
        elif tag == "td" and self.rows:
            self.cell = {"text": "", "links": []}
            self.rows[-1].append(self.cell)
        elif tag == "a" and self.cell is not None:
            self.cell["links"].append([values.get("href") or "", ""])
        elif tag == "br" and self.cell is not None:
            self.cell["text"] += "\n"

    def handle_endtag(self, tag):
        if tag == "form":
            self.form = None
        elif tag == "select":
            self.select = None
        elif tag == "td":
            self.cell = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell["text"] += data
            if self.cell["links"]:
                self.cell["links"][-1][1] += data


class Site:
    """Unhurried, identified requests to the public register pages."""

    def __init__(self):
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.opener.addheaders = [("User-Agent", "SofiaPermits register reader (+https://sofiapermits.site.je)"), ("Accept-Language", "bg")]

    def get(self, path: str, fields: dict | None = None) -> str:
        data = urllib.parse.urlencode(fields).encode() if fields is not None else None
        for attempt in range(4):
            time.sleep(PAUSE if attempt == 0 else 8 * attempt)
            try:
                request = urllib.request.Request(urllib.parse.urljoin(HOST, path), data=data, headers={"X-Requested-With": "XMLHttpRequest"} if data is not None else {})
                with self.opener.open(request, timeout=120) as response:
                    return response.read().decode("utf-8")
            except (OSError, UnicodeDecodeError) as error:
                if attempt == 3:
                    raise
                print(f"  retry {path[:60]}: {type(error).__name__}", flush=True)

    def form(self, path: str) -> dict:
        return next(form for form in Page(self.get(path)).forms if form["id"].endswith("SearchForms"))

    def search(self, form: dict, **values) -> str:
        return self.get(form["action"], form["fields"] | values)

    def grid(self, path: str, size: int = 1000, **values) -> list[dict]:
        """All rows of a register grid, checked against its announced total."""
        page = self.search(self.form(path), **values)
        found = re.search(r'"url":"([^"]*[Rr]ead[^"]*)"', page)
        if not found:
            raise ValueError(f"{path}: the register grid was not found")
        address = found[1].replace("\\u0026", "&")
        rows, received, total, number = {}, 0, None, 1
        sort = ("Hash" if re.search("Permits|ChangeOf|Certificate", path) else "Id") + "-asc"  # Pages must not overlap.
        while total is None or (number - 1) * size < total:
            answer = json.loads(self.get(address, {"sort": sort, "page": number, "pageSize": size, "group": "", "filter": ""}))
            total = answer["Total"] if total is None else max(total, answer["Total"])
            received += len(answer["Data"])
            # Some registers repeat one record for every building it covers.
            for row in answer["Data"]:
                known = rows.setdefault(row.get("Hash") or row["Id"], row)
                if known is not row and row.get("Scope") and row["Scope"] not in known["Scope"]:
                    known["Scope"] += "\n" + row["Scope"]
            number += 1
        print(f"{path}: {received} of {total} rows, {len(rows)} records", flush=True)
        if not total or received < total:
            raise ValueError(f"{path}: incomplete register, {received} of {total}")
        return list(rows.values())

    def orders(self) -> list[list[dict]]:
        """The orders page shows 500 rows; it asks to narrow the period."""
        form = self.form(REGISTERS["orders"][2])
        rows, requests = [], 0

        def collect(first: date, last: date, region: str = "") -> None:
            nonlocal requests
            requests += 1
            page = self.search(form, FromDate=first.strftime("%d.%m.%Y"), ToDate=last.strftime("%d.%m.%Y"), RegionId=region)
            if "повече от 500" not in page:
                rows.extend(row for row in Page(page).rows if len(row) >= 11)
            elif first < last:
                middle = first + (last - first) // 2
                collect(first, middle, region)
                collect(middle + timedelta(days=1), last, region)
            elif not region:
                for option in form["options"]["RegionId"]:
                    collect(first, last, option)
            else:
                raise ValueError(f"Too many planning orders on {first} in one district")

        collect(date(1900, 1, 1), datetime.now(SOFIA).date())
        print(f"{REGISTERS['orders'][2]}: {len(rows)} rows in {requests} requests", flush=True)
        if len(rows) < 1000:
            raise ValueError("The planning orders register is incomplete")
        return rows


def squeeze(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip(" ,;")


def plots(*texts) -> list[str]:
    """Full identifiers; a building's or unit's identifier begins with its plot's."""
    return sorted({match[1] for text in texts for match in ID.finditer(str(text or ""))})


def kendo_date(value) -> str | None:
    found = re.search(r"/Date\((-?[0-9]+)\)/", str(value or ""))
    if not found:
        return None
    day = datetime.fromtimestamp(int(found[1]) / 1000, timezone.utc).astimezone(SOFIA).date()
    return day.isoformat() if 1900 <= day.year <= datetime.now(SOFIA).year + 1 else None


def written_date(text: str) -> str | None:
    found = re.search(r"(?<![0-9])([0-3]?[0-9])\.([01]?[0-9])\.((?:19|20)[0-9]{2})(?![0-9])", text)
    try:
        return date(int(found[3]), int(found[2]), int(found[1])).isoformat() if found else None
    except ValueError:
        return None


def without_people(text) -> str:
    """Drop the part of a title that introduces an owner or applicant."""
    return squeeze(re.sub(r"(?i)[,;–-]?\s*(?:собственост на|възложител[ия]?|заявител[ия]?|по заявление (?:на|от)|наследници на|на името на)(?![а-я]).*$", "", str(text or "")))[:600]


def companies(text) -> str:
    """Only legal entities are kept from a list of clients."""
    found = [squeeze(part) for part in re.split(r"[,;\n]", str(text or "")) if re.search(r"(?<![а-яА-Я])(?:ЕООД|ООД|ЕАД|АД|АДСИЦ|КД|СД|ДЗЗД)(?![а-яА-Я])", part)]
    return "; ".join(found)[:300]


def place(text) -> str:
    """Neighbourhood, block and regulated plot, without repeating identifiers."""
    parts = [squeeze(part) for part in re.split(r",(?![^\"]*\"\s*,)", str(text or ""))]
    return squeeze(", ".join(part for part in parts if part and not ID.search(part) and "дентификатор" not in part))[:300]


def record(register: str, option: str, label: str, **values) -> dict:
    return {"r": register, "k": option, "t": label} | {key: value for key, value in values.items() if key == "ids" or value not in (None, "", [], False)}


def attachment(path: str) -> str:
    return "v" + path.strip()


def plan_records(rows: list[dict]) -> list[dict]:
    result = []
    for row in sorted(rows, key=lambda item: -item["Id"]):
        name, status = squeeze(row["Name"]), squeeze(row.get("Status"))
        if re.search("Заявление за издаване на виза", status):
            option = "plan-visa"
        elif re.search("Заявление за разрешаване", status):
            option = "plan-request"
        elif status.startswith("Влезли в сила"):
            option = "plan-force"
        elif "135а" in status:
            option = "plan-special"
        elif re.search("Обжалвани|Отменен|Прекратен", status):
            option = "plan-stopped"
        else:
            option = "plan-procedure"
        head = re.match(r"([А-Яа-яA-Za-z0-9-]+)\s*/\s*([0-9.]{8,10})", name)
        files = []
        for item in str(row.get("Attachments") or "").split(";"):
            label, _, path = item.strip().partition("&")
            # The application form itself may name its author, unless redacted.
            letter = "аявление" in label or re.search(r"(?i)motiv|zaqv|zaiav|zayav|molba", path.rsplit("/", 1)[-1])
            if path.startswith("esoft.portal/") and (not letter or "Redacted" in path):
                files.append([squeeze(label)[:80], attachment(path)])
        result.append(record("plans", option, status or "Подробен устройствен план", n=head[1] if head else None, d=written_date(head[2]) if head else None,
                             x=None if head else without_people(name), s=squeeze(str(row.get("RegionTerrain") or "").split(":")[0])[:60],
                             p=place(str(row.get("RegionTerrain") or "").partition(":")[2]), i=squeeze(row.get("OfficeName"))[:160], u=str(row["Id"]), f=files[:12],
                             ids=plots(row.get("RegionTerrain"), name)))
    return result


def order_records(rows: list[list[dict]]) -> list[dict]:
    orders = {}
    for cells in rows:
        link = next((href for href, _ in cells[2]["links"] if "Info?url=" in href), None)
        if not link:
            continue
        address = urllib.parse.unquote(link.split("Info?url=")[1])
        parts = [squeeze(part) for part in cells[2]["text"].split("\n") if squeeze(part)]
        verb = parts[1] if len(parts) > 1 else ""
        if address not in orders:
            option = ("order-refuse" if re.search("Отказ|Прекратя|Отменя|Оттегл|Спира|нищожност", verb) else "order-allow" if re.search("Допускам|Разрешавам", verb)
                      else "order-approve" if re.search("Одобр|Изменям|Утвърж", verb) else "order-other")
            files = [[squeeze(label)[:80], "d" + urllib.parse.unquote(href.split("url=")[1].split("&")[0])] for href, label in cells[10]["links"]
                     if "DownloadDocumentFile?url=" in href and re.search("заличени|рафична", label)]
            orders[address] = record("orders", option, verb or "Заповед", n=re.split(r"/[0-9]", parts[0])[0] if parts else None, d=squeeze(cells[1]["text"]).replace(".", "-"),
                                     i=squeeze(cells[4]["text"])[:160], s=squeeze(cells[5]["text"])[:60], u=address, c="да" == squeeze(cells[3]["text"]).casefold(), f=files[:6]) | {"ids": [], "plans": []}
        order = orders[address]
        order["ids"] = sorted({*order["ids"], *plots(cells[7]["text"])})
        plan = re.sub(r"^[А-Я]+ - ", "", squeeze(cells[6]["text"]))
        if plan and plan not in order["plans"]:
            order["plans"].append(plan)
        order.setdefault("p", place(cells[7]["text"]))
    for order in orders.values():
        order["x"] = "; ".join(order.pop("plans"))[:300]
        if not re.fullmatch(r"(?:19|20)[0-9]{2}-[0-9]{2}-[0-9]{2}", order.get("d", "")):
            order.pop("d", None)
    return [{key: value for key, value in order.items() if value != ""} for order in orders.values()]


def change_records(rows: list[dict]) -> list[dict]:
    return [record("change", "change-use", squeeze(row.get("DocumentTypeName")), n=squeeze(row["Number"]).split("/")[0], d=written_date(row["Number"]),
                   e=kendo_date((row.get("TakeEffect") or {}).get("DateTime")), x=without_people(row.get("Object")), b=companies(row.get("Employer")),
                   i=squeeze(row.get("Issuer"))[:160], s=squeeze(row.get("Region"))[:60], p=place(row.get("Scope")), u=row["Hash"], ids=plots(row.get("Scope"))) for row in rows]


def report_records(rows: list[dict]) -> list[dict]:
    return [record("reports", "council-report", "Доклад до общинския съвет", n=squeeze(row["RegNumber"])[:80], d=kendo_date((row.get("RegDate") or {}).get("DateTime")),
                   x=without_people(row.get("Contested")), i=squeeze(row.get("Issuer"))[:160], s=squeeze(row.get("RegionName"))[:60], p=place(row.get("Scope")), u=row["Hash"],
                   ids=plots(row.get("Scope"))) for row in rows]


def control_records(rows: list[dict]) -> list[dict]:
    """Orders about structures. Fines and offence cases concern people: left out."""
    result = []
    for row in rows:
        sanction, kind = squeeze(row.get("Sanction")), squeeze(row.get("ObjectType"))
        if not str(row.get("Type") or "").startswith("Заповед") or "комисия" in str(row.get("Type")) or not sanction or re.search("Глоба|глоба|наказател", sanction):
            continue
        if re.search("Преместваем|Рекламен", kind) or re.search("преместваем|рекламен|информационен", sanction):
            option = "limit-movable"
        elif re.search("Премахване", sanction):
            option = "limit-removal"
        else:
            option = "limit-stop"
        # The described object may name its owner, so only its kind is kept.
        result.append(record("control", option, sanction[:200], n=squeeze(row["RegNumber"])[:60], d=kendo_date((row.get("RegDate") or {}).get("DateTime")), x=kind,
                             i=squeeze(row.get("Issuer"))[:160], s=squeeze(row.get("RegionName"))[:60], p=place(row.get("Scope")), u=row["Hash"], ids=plots(row.get("Scope"))))
    return result


def expropriation_records(rows: list[dict]) -> list[dict]:
    merged = {}
    for row in rows:
        for plot in plots(row.get("CadNumber")):
            key = (plot, squeeze(row.get("Obj")), squeeze(row.get("Typology")))
            item = merged.setdefault(key, record("expropriation", "limit-expropriation", squeeze(row.get("GroupType"))[:120], x=squeeze(row.get("Obj"))[:200],
                                                 y=squeeze(row.get("Typology"))[:80], s=squeeze(row.get("RegionName")).title()[:60], p=squeeze(row.get("RegPlan"))[:160]) | {"a": 0, "ids": [plot]})
            item["a"] = round(item["a"] + float(row.get("Area") or 0), 1)
    return list(merged.values())


def number_key(value) -> str:
    return re.sub(r"[\s№]+", "", str(value or "")).casefold()


LISTED = ("plans", "orders", "change", "reports", "control")


def build(records: dict[str, list[dict]], links: dict[str, list[tuple[str, str, list[str]]]], generated_at: str, names: dict = REGISTERS, host: str = HOST, listed: tuple = LISTED) -> dict[str, bytes]:
    """Snapshot files by name. The same records always give the same bytes."""
    by_plot, years, pages = defaultdict(list), defaultdict(dict), defaultdict(dict)
    for rows in records.values():
        for row in rows:
            stored = {key: value for key, value in row.items() if key != "ids"} | ({"m": len(row["ids"])} if len(row["ids"]) > 1 else {})
            for plot in row["ids"]:
                by_plot[plot].append(stored)
                years[plot][row["k"]] = max(years[plot].get(row["k"], 0), int(row.get("d", "0")[:4]))
    for kind, rows in links.items():
        for number, address, ids in rows:
            for plot in ids:
                pages[plot].setdefault(f"{kind}:{number_key(number)}", address)
    files, shards = {}, defaultdict(dict)
    for plot in sorted({*by_plot, *pages}):
        rows = sorted(by_plot.get(plot, []), key=lambda row: (row.get("d", ""), row["r"], row.get("u", "")), reverse=True)[:120]
        shards[zlib.crc32(plot.encode()) % SHARDS][plot] = ({"r": rows} if rows else {}) | ({"l": pages[plot]} if plot in pages else {})
    encode = lambda value: json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    pack = lambda text: gzip.compress(text.encode("utf-8"), 9, mtime=0)
    for shard, content in shards.items():
        files[f"plots-{shard:03d}.json.gz"] = pack(encode(content))
    keys = list(BITS)
    lines = []
    for plot in sorted(years):
        present = [key for key in keys if key in years[plot]]
        lines.append(f"{plot}\t{sum(BITS[key] for key in present)}\t{','.join(str(years[plot][key]) for key in present)}\n")
    files["index.txt.gz"] = pack("".join(lines))
    lists = {}
    for code in listed:
        rows = records[code] if code == "plans" and host == HOST else sorted(records[code], key=lambda row: (row.get("d", ""), row.get("n", ""), row["u"]), reverse=True)
        lists[code] = []
        for start in range(0, len(rows), LIST_ROWS):
            name = f"list-{code}-{start // LIST_ROWS:02d}.jsonl.gz"
            files[name] = pack("".join(encode(row | {"ids": row["ids"][:MAX_PLOTS_SHOWN]} | ({"m": len(row["ids"])} if len(row["ids"]) > MAX_PLOTS_SHOWN else {})) + "\n" for row in rows[start:start + LIST_ROWS]))
            lists[code].append(name)
    if any(len(payload) > MAX_FILE_BYTES for payload in files.values()):
        raise ValueError("A planning file exceeds the hosting limit")
    record_counts = Counter(row["k"] for rows in records.values() for row in rows)
    plot_counts = Counter(key for present in years.values() for key in present)
    registers = []
    for code, (bg, en, path) in names.items():
        rows = records[code]
        dates = sorted(row["d"] for row in rows if row.get("d"))
        registers.append({"code": code, "label_bg": bg, "label_en": en, "source_url": host + path, "records": len(rows), "linked": sum(bool(row["ids"]) for row in rows),
                          "plots": len({plot for row in rows for plot in row["ids"]}), "date_min": dates[0] if dates else None, "date_max": dates[-1] if dates else None, "lists": lists.get(code, [])})
    content = {"version": 1, "registers": registers,
               "groups": [{"key": group, "label_bg": GROUP_LABELS[group][0], "label_en": GROUP_LABELS[group][1], "options": [
                   {"key": key, "label_bg": bg, "label_en": en, "bit": BITS[key], "record_count": record_counts[key], "plot_count": plot_counts[key]} for key, bg, en in options]} for group, options in OPTIONS.items()],
               "links": {kind: len(rows) for kind, rows in links.items()},
               "files": {name: {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()} for name, payload in sorted(files.items())}}
    snapshot = hashlib.sha256(encode(content).encode()).hexdigest()[:32]
    manifest = (encode(content | {"snapshot_id": snapshot, "generated_at": generated_at}) + "\n").encode()
    files["manifest.json"] = manifest
    files["planning-active.json"] = (encode({"version": 1, "snapshot_id": snapshot, "manifest_sha256": hashlib.sha256(manifest).hexdigest()}) + "\n").encode()
    return files


LABELS_FILE = Path(__file__).resolve().parents[1] / "src/lib/planningOptions.json"


def labels() -> str:
    """The same names for the interface; test_planning_registers.py compares them."""
    return json.dumps([{"key": group, "bg": GROUP_LABELS[group][0], "en": GROUP_LABELS[group][1], "options": [{"key": key, "bg": bg, "en": en} for key, bg, en in options]}
                       for group, options in OPTIONS.items()], ensure_ascii=False, indent=1) + "\n"


def capture(site: Site) -> tuple[dict, dict]:
    period = {"FromDate": "01.01.1900", "ToDate": datetime.now(SOFIA).strftime("%d.%m.%Y")}
    records = {
        "plans": plan_records(site.grid(REGISTERS["plans"][2])),
        "change": change_records(site.grid(REGISTERS["change"][2], **period)),
        "reports": report_records(site.grid(REGISTERS["reports"][2], 500, **period)),
        "control": control_records(site.grid(REGISTERS["control"][2], **period)),
        "expropriation": expropriation_records(site.grid(REGISTERS["expropriation"][2])),
        "orders": order_records(site.orders()),
    }
    links = {}
    for kind, path in LINKED_DOCUMENTS.items():
        rows = site.grid(path, **period)
        links[kind] = [(row.get("Number") or row.get("RegNumber"), row["Hash"], plots(row.get("Scope"))) for row in rows]
        links[kind] = [item for item in links[kind] if item[0] and item[2]]
    return records, links


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--labels", action="store_true", help="only write the interface names")
    args = parser.parse_args()
    if args.labels:
        LABELS_FILE.write_text(labels(), encoding="utf-8")
        return
    if args.output is None:
        parser.error("--output is required")
    records, links = capture(Site())
    files = build(records, links, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    args.output.mkdir(parents=True)
    for name, payload in files.items():
        (args.output / name).write_bytes(payload)
    manifest = json.loads(files["manifest.json"])
    # Totals only: this log is public.
    print(f"{len(files)} files, {sum(map(len, files.values())):,} bytes; links {manifest['links']}; index {len(files['index.txt.gz']):,} bytes")
    for row in manifest["registers"]:
        print({key: row[key] for key in ("code", "records", "linked", "plots", "date_min", "date_max")})
    for group in manifest["groups"]:
        print(group["key"], {option["key"]: (option["record_count"], option["plot_count"]) for option in group["options"]})
    print("Largest plot shard:", max((len(gzip.decompress(payload)), name) for name, payload in files.items() if name.startswith("plots-")))


if __name__ == "__main__":
    main()
