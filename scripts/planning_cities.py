#!/usr/bin/env python3
"""Read the planning notices of Burgas and the planning registers of Pleven.

Burgas publishes every plan project, order, visa and expropriation as a notice on
burgas.bg; Pleven publishes yearly spreadsheets on pleven.bg. Both give the same
private snapshot as scripts/planning_registers.py.

Notices are addressed to people. A record keeps only what the document is, its
number and date, the stated regulated plot and full cadastral identifiers. The
text of a notice is never kept, and neither is a link that spells a name.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import time
import urllib.request
from collections import Counter
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit

from planning_registers import ID, build, companies, plots, record, squeeze, without_people, written_date

PAUSE = 0.5
LIMIT = 12 * 1024 * 1024
MONTHS = {name: number for number, name in enumerate("януари февруари март април май юни юли август септември октомври ноември декември".split(), 1)}
CITIES = {
    "burgas": {"host": "https://www.burgas.bg", "names": {
        "plans": ("Проекти, визи и процедури", "Projects, visas and procedures", "/bg/obyavi-stroitelstvo"),
        "orders": ("Заповеди и решения за плана", "Planning orders and decisions", "/bg/obyavi-stroitelstvo"),
        "expropriation": ("Отчуждаване", "Expropriation", "/bg/obyavi-stroitelstvo"),
        "control": ("Незаконни и опасни строежи", "Illegal and dangerous buildings", "/bg/obyavi-stroitelstvo")}},
    "pleven": {"host": "https://pleven.bg", "names": {
        "plans": ("Решения за изработване на ПУП", "Decisions to draft a plan", "/bg/publichni-registri/registar-na-izdadenite-resheniya-za-izrabotvane-na-pup"),
        "orders": ("Заповеди за одобряване на ПУП", "Orders approving a plan", "/bg/publichni-registri/zapovedi-za-odobryavane-izmenenie-na-pup"),
        "passports": ("Технически паспорти", "Building passports", "/bg/publichni-registri/registar-na-izdadenite-tehnicheski-pasporti"),
        "kiosks": ("Преместваеми обекти", "Movable objects", "/bg/publichni-registri/registar-na-razresheniyata-za-postavyane-na-premestvaemi-obekti")}},
}


class Municipality:
    """Unhurried, identified requests to one municipal site."""

    def __init__(self, host: str):
        self.host = host
        self.names = {urlsplit(host).netloc, urlsplit(host).netloc.removeprefix("www.")}

    def get(self, path: str) -> bytes:
        url = urljoin(self.host + "/", quote(path.lstrip("/"), safe="/:%-._~()!,'"))
        if urlsplit(url).netloc not in self.names:
            raise ValueError("A link leaves the municipal site")
        request = urllib.request.Request(url, headers={"User-Agent": "SofiaPermits register reader (+https://sofiapermits.site.je)", "Accept-Language": "bg"})
        for attempt in range(4):
            time.sleep(PAUSE if attempt == 0 else 10 * attempt)
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    if urlsplit(response.url).netloc not in self.names:
                        raise ValueError("The municipal site redirected elsewhere")
                    payload = response.read(LIMIT + 1)
                    if len(payload) > LIMIT:
                        raise ValueError("A municipal file exceeds its size limit")
                    return payload
            except OSError:
                if attempt == 3:
                    raise
        raise AssertionError

    def page(self, path: str) -> "Page":
        return Page(self.get(path).decode("utf-8", "replace"))


class Page(HTMLParser):
    """Text of the main part, all links and the headlines of a list."""

    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.links, self.headlines, self.parts = [], [], []
        self.href, self.label, self.heading, self.skipped, self.main = None, "", False, 0, 0
        self.feed(text)

    @property
    def text(self) -> str:
        return squeeze("".join(self.parts))

    def handle_starttag(self, tag, attributes):
        if tag in ("script", "style"):
            self.skipped += 1
        elif tag == "main":
            self.main += 1
        elif tag == "h3":
            self.heading = True
        elif tag == "a":
            self.href, self.label = dict(attributes).get("href"), ""
        if tag in ("p", "br", "div", "li", "h1", "h2", "h3", "td"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skipped = max(0, self.skipped - 1)
        elif tag == "main":
            self.main -= 1
        elif tag == "h3":
            self.heading = False
        elif tag == "a" and self.href:
            link = (squeeze(self.label), self.href)
            self.links.append(link)
            if self.heading and self.main:
                self.headlines.append(link)
            self.href = None
        if tag in ("p", "div", "li", "h1", "h2", "h3", "td"):
            self.parts.append(" ")

    def handle_data(self, data):
        if self.skipped:
            return
        self.label += data
        if self.main:
            self.parts.append(data)


# ---------------------------------------------------------------- Burgas

PLAN = r"(?:пуп|руп|кпии|пни|подробен устройствен|работен устройствен|комплексен проект|план за (?:регулация|застрояване)|план-схема|парцеларен)"
LEAD = re.compile(r"Уведомяваме|На основание|съобщава|С Решение|Със? Заповед|О ?Б ?Я ?В ?Л ?Е ?Н ?И ?Е|е изготвен|е издаден")


def notice_kind(text: str) -> str | None:
    """What a notice is about; None when it says nothing about a plan or a risk."""
    text = text.casefold()
    has = lambda pattern: re.search(pattern, text) is not None
    if has(r"принудително отчуждав|отчуждаване на|за отчуждаване|се отчуждава|отчуждавам"):
        return "limit-expropriation"
    if has(r"издадено(?:то)? (?:е )?разрешение за строеж|отсичане|пазарни(?:те)? стойности|чл\. ?210"):
        return None  # Permits have their own register.
    if has(r"преместваем|чл\. ?57а") and has(r"премахван"):
        return "limit-movable"
    if has(r"премахване на (?:незак|строеж|обект|постро|сград)|чл\. ?225а?(?![0-9])"):
        return "limit-removal"
    if has(r"чл\. ?19[56]|опасн[аи]? (?:сград|строеж)|спиране на строеж"):
        return "limit-stop"
    if has(r"издаден[аи]? (?:е |са )?виз[аи]|виза за проектиране"):
        return "visa-issued"
    if not has(PLAN):
        return None
    if has(r"(?:изготвен|изработен|обнародван)[а-я]*(?! задани)[^.;]{0,50}(?:проект|план|руп|пуп)"):
        return "plan-procedure"
    if has(r"(?:отказва|за отказ|прекратява)"):
        return "order-refuse"
    if has(r"(?:изменя|поправка на) (?:се )?(?:заповед|решение)"):
        return "order-other"
    allowed, approved = (re.search(pattern, text) for pattern in (r"разреш(?:ава|ено|аване|ен)|допуска", r"одобр(?:ява|яване|ен|ена|ени|ено)(?![а-я])"))
    if allowed and approved:  # An approved plan may mention the earlier permission.
        return "order-allow" if allowed.start() < approved.start() else "order-approve"
    if allowed or approved:
        return "order-allow" if allowed else "order-approve"
    return "order-other" if has(r"заповед|решение") else None


REGISTER = {"limit-expropriation": "expropriation", "limit-movable": "control", "limit-removal": "control", "limit-stop": "control", "visa-issued": "plans", "plan-procedure": "plans"}
LABELS = {"limit-expropriation": "Отчуждаване на имот", "limit-movable": "Премахване на преместваем обект", "limit-removal": "Премахване на незаконен строеж", "limit-stop": "Проверка на опасен строеж",
          "visa-issued": "Издадена виза за проектиране", "plan-procedure": "Изготвен проект за план", "order-refuse": "Отказ или прекратяване", "order-other": "Друга заповед за план",
          "order-allow": "Разрешено изработване на план", "order-approve": "Одобрен план"}


def without_neighbours(text: str) -> str:
    """Neighbouring plots only describe the borders of the plot in question."""
    return re.sub(r"(?i)(?:границ|съсед)[а-я]*[^0-9]{0,60}(?:[0-9]{5}(?:\.[0-9]{1,6}){2,4}[^0-9]{0,40})+", " ", text)


def plan_title(text: str) -> str:
    """The kind of plan in words that cannot name anyone."""
    found = []
    for match in re.finditer(r"(?i)ПУП\s*[-–]?\s*(ПРЗ|ПУР|ПР|ПЗ|ПП)(?![а-я])|(?<![а-я])(РУП|КПИИ)(?![а-я])", text):
        name = f"ПУП-{match[1].upper()}" if match[1] else match[2].upper()
        if name not in found:
            found.append(name)
    if not found:
        return ""
    return ("Изменение на " if re.search(r"(?i)изменение(?:то)? на", text) else "") + " и ".join(found[:3])


def regulated_plot(text: str) -> str:
    found = re.search(r"(УПИ\s+[IVXLСХІІV0-9][IVXLСХІІV0-9A-CА-В,;и УП\-–.]{0,90}?),?\s*(?:в |находящ[а-я]* се в )?(кв\.?\s?[0-9]{1,4}[а-я]?)(?![а-я])(?:\s*,?\s*по плана на ([^,;/()]{2,60}))?", text)
    if not found:
        return ""
    where = squeeze(re.split(r"\s(?:ПИ|с |представляващ|съответ|гр\.)", found[3] or "")[0])
    return ", ".join(part for part in (squeeze(found[1]), squeeze(found[2]), where) if part)[:200]


def published(text: str) -> str | None:
    found = re.search(r"Публикувано на:\s*[А-Яа-я]+,\s*([0-9]{1,2})\s+([А-Яа-я]+)\s+((?:19|20)[0-9]{2})", text)
    month = MONTHS.get(found[2].casefold()) if found else None
    return date(int(found[3]), month, int(found[1])).isoformat() if month else None


GENERIC = ("vsichki", "sobstvenits", "nositeli", "zainteres", "sasobstvenits")


def safe_link(path: str, fallback: str) -> str:
    """The address of a notice to a person spells the name: link the list instead."""
    receivers = re.findall(r"(?<![a-z])do-([a-z]+)", path)
    named = any(not name.startswith(GENERIC) for name in receivers) or re.search(r"(?<![a-z])(?:g-n|g-zha|gospod)", path)
    return fallback if named else path


def notice_records(title: str, body: str, path: str, today: date, fallback: str) -> list[dict]:
    """One record per order in a notice."""
    day = published(body)
    _, _, text = body.partition("Публикувано на")
    text = text.split("Актуално Новини")[0]
    lead = LEAD.search(text)
    text = without_neighbours(text[lead.start():] if lead else "")
    parts = [part for part in re.split(r"(?=(?<![а-яА-Я])Със? (?:Заповед|Решение)\s*№)", text) if re.match(r"Със? (?:Заповед|Решение)", part)]
    single = len(parts) < 2
    result = []
    for part in [text] if single else parts:
        kind = (notice_kind(title) if single else None) or notice_kind(part[:900])
        if kind is None:
            continue
        ids = plots(title, part) if single else plots(part)
        order = re.search(r"(?i)(?:заповед|зап\.|решение)[а-я ]{0,30}№\s*([0-9A-ZА-Я-]{1,20})\s*(?:/|от)\s*([0-3]?[0-9]\.[01]?[0-9]\.(?:19|20)[0-9]{2})", part if not single else title + " " + part)
        dated = written_date(order[2]) if order and kind not in ("plan-procedure", "visa-issued") else None
        # A much older order is only cited by the notice; it is not its subject.
        if dated and (dated > today.isoformat() or day and int(day[:4]) - int(dated[:4]) > 2):
            dated = None
        result.append(record(REGISTER.get(kind, "orders"), kind, LABELS[kind], n=order[1] if dated else None, d=dated or day, x=plan_title(title + " " + part) if not kind.startswith("limit-") else "",
                             i="Община Бургас", p=regulated_plot(part) or regulated_plot(title), u=safe_link(path, fallback), ids=ids))
    return result


def merge_notices(rows: list[dict]) -> list[dict]:
    """The same order is announced to every owner and once more to the public."""
    merged = {}
    for row in sorted(rows, key=lambda item: item.get("d", "")):
        key = (row["k"], row["n"], row.get("d")) if row.get("n") else (row["k"], row.get("x"), row.get("p"), tuple(row["ids"])) if row["ids"] or row.get("p") else (row["k"], row["u"], row.get("d"))
        known = merged.setdefault(key, row)
        if known is row:
            continue
        known["ids"] = sorted({*known["ids"], *row["ids"]})
        for field in ("x", "p"):
            if not known.get(field) and row.get(field):
                known[field] = row[field]
        if len(row["u"]) > len(known["u"]):  # A page of its own is better than the list.
            known["u"] = row["u"]
        if not known.get("n") and row.get("d"):
            known["d"] = row["d"]
    return list(merged.values())


def burgas_list(site: Municipality, path: str) -> list[tuple[str, str]]:
    """All notices of a category; the site shows nine on a page."""
    first = site.page(path)
    offsets = [int(found[1]) for _, href in first.links if (found := re.search(r"/page/([0-9]+)$", href))]
    pages = [first] + [site.page(f"{path}/page/{offset}") for offset in range(9, max(offsets, default=0) + 1, 9)]
    if any(not page.headlines for page in pages):
        raise ValueError(f"{path}: a page of the list is empty")
    return list(dict.fromkeys((title, href.lstrip("/")) for page in pages for title, href in page.headlines))


def burgas(site: Municipality) -> dict[str, list[dict]]:
    today, rows, stats = datetime.now(timezone.utc).date(), [], Counter()
    notices = burgas_list(site, "bg/obyavi-stroitelstvo")
    orders = [item for item in burgas_list(site, "bg/zapovedi-na-kmeta") if "отчужд" in item[0].casefold()]
    projects = burgas_list(site, "bg/proekti-za-izmenenie-na-podrobni-ustroystveni-planove-/pup")
    print(f"Lists: {len(notices)} notices, {len(orders)} expropriation orders, {len(projects)} projects", flush=True)
    if len(notices) < 2000:
        raise ValueError("The list of notices is incomplete")
    done = set()
    for source, items in (("notice", notices), ("order", orders), ("project", projects)):
        for position, (title, path) in enumerate(items, 1):
            if path in done or urlsplit(path).netloc not in ("", "www.burgas.bg", "burgas.bg"):
                continue
            done.add(path)
            path = urlsplit(path).path.lstrip("/")
            body = site.page(path).text
            if source == "project":
                found = [record("plans", "plan-procedure", "Проект за план", d=published(body), x=without_people(title)[:300], i="Община Бургас", u=path, ids=plots(title, without_neighbours(body)))]
            else:
                found = notice_records(title, body, path, today, "bg/obyavi-stroitelstvo")
            stats["used" if found else "other"] += 1
            rows += found
            if position % 250 == 0:
                print(f"  {source} {position} of {len(items)}", flush=True)
    print(f"Notices: {dict(stats)}; {len(rows)} records before merging", flush=True)
    rows = merge_notices(rows)
    return {code: [row for row in rows if row["r"] == code] for code in CITIES["burgas"]["names"]}


# ---------------------------------------------------------------- Pleven

def cell(value) -> str:
    return value.strftime("%d.%m.%Y") if isinstance(value, (datetime, date)) else squeeze(int(value) if isinstance(value, float) and value.is_integer() else value)


def workbook_rows(payload: bytes, old: bool) -> list[list[str]]:
    if old:
        import xlrd
        book = xlrd.open_workbook(file_contents=payload)
        return [[cell(value) for value in sheet.row_values(row)[:12]] for sheet in book.sheets() for row in range(sheet.nrows)]
    from openpyxl import load_workbook
    book = load_workbook(io.BytesIO(payload), read_only=True, data_only=True)
    rows = [[cell(value) for value in row[:12]] for sheet in book.worksheets for row in sheet.iter_rows(max_row=5000, values_only=True)]
    book.close()
    return rows


def pleven_row(code: str, row: list[str], page: str) -> dict | None:
    """A register row, or None for headings and empty rows."""
    filled = [value for value in row if value]
    if len(filled) < 2:
        return None
    if code in ("plans", "orders"):
        position = next((index for index, value in enumerate(row) if re.match(r"№?\s*РД[\s0-9:-]*[-:][0-9]+\s*/\s*[0-9]", value)), None)
        # Some applications have an РД number too: the order stands after them.
        later = [index for index, value in enumerate(row) if re.match(r"№?\s*РД[\s0-9:-]*[-:][0-9]+\s*/\s*[0-9]", value)]
        position = later[-1] if later else None
        text = without_people(filled[-1])
        if position is None or row[position] == filled[-1]:
            return None
        number, applicant = re.sub(r"^№\s*", "", row[position]), row[position - 1] if position else ""
        refused = re.search(r"(?i)^(?:отказ|прекрат|отмен)", text)
        kind = "order-refuse" if refused else "order-allow" if code == "plans" else "order-approve"
        return record(code, kind, LABELS[kind], n=re.split(r"\s*/\s*", number)[0], d=written_date(number), x=text[:400], b=companies(re.sub(r"^.*?г\.\s*(?:от\s+)?", "", applicant)), i="Община Плевен", u=page, ids=plots(text))
    number = row[0]
    if not re.search(r"[0-9]", number) or written_date(number) is None:
        return None
    if code == "passports":
        return record(code, "building-passport", "Технически паспорт на строеж", n=re.split(r"/", number.lstrip("№ "))[0], d=written_date(number), x=without_people(row[1])[:300], p=squeeze(" ".join(row[2:]))[:200], u=page, ids=plots(*row[1:]))
    return record(code, "kiosk-permit", "Разрешение за поставяне", n=re.split(r"/", number)[0], d=written_date(number), b=companies(row[1]), x=without_people(row[2])[:300] if len(row) > 2 else "",
                  p=squeeze(row[3])[:200] if len(row) > 3 else "", u=page, ids=plots(*row[2:]))


def pleven(site: Municipality) -> dict[str, list[dict]]:
    records = {}
    for code, (_, _, path) in CITIES["pleven"]["names"].items():
        page = path.lstrip("/")
        files = list(dict.fromkeys(href for _, href in site.page(page).links if re.search(r"(?i)uploads/.+\.xlsx?$", href)))
        rows = {}
        for href in files:
            for row in workbook_rows(site.get(urlsplit(href).path), href.lower().endswith(".xls")):
                item = pleven_row(code, row, page)
                if item:  # A partial year is published again inside the whole one.
                    rows.setdefault((item["k"], item["n"], item.get("d"), item.get("x")), item)
        print(f"{code}: {len(files)} files, {len(rows)} records", flush=True)
        if len(files) < 5 or len(rows) < 100:
            raise ValueError(f"{code}: the register is incomplete")
        records[code] = list(rows.values())
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    key = os.environ.get("PERMITS_CITY", "")
    if key not in CITIES:
        raise SystemExit("PERMITS_CITY must be burgas or pleven")
    city = CITIES[key]
    records = {"burgas": burgas, "pleven": pleven}[key](Municipality(city["host"]))
    files = build(records, {}, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), city["names"], city["host"], tuple(city["names"]))
    args.output.mkdir(parents=True)
    for name, payload in files.items():
        (args.output / name).write_bytes(payload)
    manifest = json.loads(files["manifest.json"])
    # Totals only: this log is public.
    for row in manifest["registers"]:
        print({field: row[field] for field in ("code", "records", "linked", "plots", "date_min", "date_max")})
    for group in manifest["groups"]:
        print(group["key"], {option["key"]: (option["record_count"], option["plot_count"]) for option in group["options"] if option["record_count"]})


if __name__ == "__main__":
    main()
