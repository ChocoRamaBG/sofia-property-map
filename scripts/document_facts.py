"""Facts that a register document states about itself, for filters and details.

Every rule reads only the document's own fields. A missing fact stays missing:
nothing is estimated, and no natural person's name leaves this module. The rules
are data, so scripts/generate_document_facts_php.py gives PHP the same ones.
"""
from __future__ import annotations

import re

from project_scale import COMPILED, REBUILT, WHOLE, plain, project_scale

FIELDS = {
    "object": ("обект", "строеж/обект", "строеж / обект", "object", "construction / object"),
    "client": ("възложител", "инвеститор", "contracting authority", "investor"),
    "category": ("категория на строежа",),
    "basis": ("основание",),
    "effective": ("влязло в сила на", "влязъл в сила на", "влязло в сила", "дата на влязъл в сила"),
    "areas": ("зп, рзп",),
    "gross": ("рзп, кв.м",),
    "footprint": ("зп, кв.м",),
    "homes": ("жилища и паркоместа",),
    "note": ("забележка",),
}
PERMITS, VISAS = "building_permits", "projecting_visas"
CERTIFICATES = ("exploitation_certificates", "exploitation_certificates_legacy")
PROJECTS = (PERMITS, *CERTIFICATES)

NETWORK = (r"^(?:(?:външно|външни|основно|резервно|временно|подземно|монтаж на|изместване на|подмяна на|покривна|наземна|пасивна|нов[аои]?|преустройство на|реконструкция на|реконструкция и [а-я]+ на|изграждане на|разполагане на|преместване на) )*"
           r"(?:[а-я-]+ (?:електр|фотоволт|енерги|соларн)|кабел|кабл|ел[\. ]|електр|оптич|трафо|бктп|ктп|мтт|тп |вл |подстанц|фотовол|фец|фвец|соларн|слънчев|водопров|канализ|вик |скво|сво|ско|улич|улиц|път |пътн|газо|газиф|топлоз|топлопр|водоснаб|отклонен|"
           r"захранв|захранение|приемо|приемн[ао]-|базов|телекомуник|физическа инфра|инфраструктура|антен|мачт|станция|автоматична телем|зарядн|дъждов|електронн|съобщителн|мрежа|инсталац)")
KIND = "building"  # Asked only when a building itself is the subject.
CATEGORIES = (("i", "първа|1"), ("ii", "втора|2"), ("iii", "трета|3"), ("iv", "четвърта|4"), ("v", "пета|5"), ("vi", "шеста|6"))


def category(roman: str, words: str) -> str:
    name = f"(?:{roman}|{words})"
    return rf"(?<![a-z0-9а-я.,]){name}(?: ?-? ?(?:ва|ра|та|рта))?(?: (?:първа|втора|трета|четвърта|пета|шеста))? категория|категория(?: на строежа)? ?[-–:]? ?{name}(?![a-z0-9а-я])"


def option(key, bg, en, field="object", match=None, unless=None, scope=None, number=None, low=None, high=None, only=None):
    return {"only": only, "key": key, "bg": bg, "en": en, "field": field, "match": match, "unless": unless, "scope": scope, "number": number, "low": low, "high": high}


# single: the first matching option wins. sources: registers stating this fact.
GROUPS = (
    {"key": "work", "bg": "Какво се прави", "en": "Type of work", "sources": PROJECTS, "single": True, "options": (
        # Finished buildings may mention a change too, so this reads permits only.
        option("work-amendment", "Промяна в старо разрешение", "Change to an earlier permit", field="opening", only=PERMITS,
               match=r"^[^а-я]*(?:заповед[^а-я]*)?(?:за )?(?:допълва|допълнение|преработка|изменение|изменям|промяна по време|промени по време|отегл|оттегл|отмяна|отменя|анулир)"),
        option("work-network", "Мрежи, пътища и инсталации", "Networks, roads and installations", match=NETWORK),
        option("work-extension", "Надстройка или пристройка", "Added floor or extension", match=r"^.{0,150}?" + COMPILED["EXTENSION"].pattern),
        option("work-conversion", "Преустройство, ново предназначение", "Conversion or change of use", match=r"^.{0,90}?(?:преустр|промяна (?:на )?предназн|смяна (?:на )?предназн|приспособ|обособяв|обединяв|разделян|присъединяв)|[-–] ?" + REBUILT),
        option("work-renewal", "Ремонт и обновяване", "Repair and renewal", match=r"^.{0,24}?(?:" + COMPILED["RENEWAL"].pattern + r"|укрепван|подмяна|саниране)"),
        option("work-new", "Нова сграда", "New building", match="", scope=KIND),
        option("work-other", "Огради, гаражи и друго", "Fences, garages and other", match=r"[а-я]"),
    )},
    {"key": "building", "bg": "Вид сграда", "en": "Kind of building", "sources": PROJECTS, "single": False, "options": (
        option("building-block", "Жилищен блок", "Apartment building", match=r"многофам|жилищ[а-я]* (?:сград|блок|комплекс)|блок с апарт|апартаментн", unless=r"^(?!.*многофам).{0,110}(?:едн[оа]фам|двуфам|индивидуалн|вилн)", scope=KIND),
        option("building-house", "Къща или вила", "House or villa", match=r"едн[оа]фам|двуфам|къща|къщи|вил(?:а|и|на|ни)(?![а-я])|индивидуалн[аи] жилищ", unless=r"къщ[аи] за гости", scope=KIND),
        option("building-office", "Офиси и администрация", "Offices", match=r"офис|административ|администрация|бизнес цент", scope=KIND),
        option("building-shop", "Магазини и заведения", "Shops and restaurants", match=r"магазин|търговск|супермаркет|хипермаркет|ресторант|заведени|кафе|аптек|шоурум", scope=KIND),
        option("building-hotel", "Хотел", "Hotel", match=r"хотел|хостел|къщ[аи] за гости|туристическ", scope=KIND),
        option("building-industry", "Склад и производство", "Warehouse or industry", match=r"склад(?!ов[аои][а-я]* помещ| за инвентар)|цех|производств|завод|логистич|хале|промишл|сервиз", scope=KIND),
        option("building-public", "Училище, болница, спорт и др.", "School, hospital, sport etc.", match=r"училищ|учебн|детск|ясл[аи]|болниц|медицин|клиник|спортн|църк|храм|параклис|читалищ|култур|музей|университ|общежит|социалн|възрастни|хоспис|библиотек", scope=KIND),
        option("building-parking", "С гаражи или паркинг", "With garages or parking", match=r"гараж|паркинг|паркомест", scope=KIND),
    )},
    {"key": "gross", "bg": "Разгъната площ (РЗП)", "en": "Gross floor area", "sources": PROJECTS, "single": False, "options": (
        option("gross-1", "До 500 м²", "Up to 500 m²", number="gross_m2", low=1, high=500),
        option("gross-2", "500 – 2 000 м²", "500 – 2,000 m²", number="gross_m2", low=500, high=2000),
        option("gross-3", "2 000 – 10 000 м²", "2,000 – 10,000 m²", number="gross_m2", low=2000, high=10000),
        option("gross-4", "Над 10 000 м²", "Over 10,000 m²", number="gross_m2", low=10000, high=2000000),
    )},
    {"key": "floors", "bg": "Етажи", "en": "Floors", "sources": PROJECTS, "single": False, "options": (
        option("floors-1", "1 – 3", "1 – 3", number="floors", low=1, high=4),
        option("floors-2", "4 – 6", "4 – 6", number="floors", low=4, high=7),
        option("floors-3", "7 и повече", "7 or more", number="floors", low=7, high=60),
    )},
    {"key": "category", "bg": "Категория на строежа", "en": "Construction category", "sources": PROJECTS, "single": True, "options": tuple(
        option(f"category-{position}", f"{roman.upper()} категория", f"Category {roman.upper()}", field="category", match=category(roman, words)) for position, (roman, words) in enumerate(CATEGORIES, 1))},
    {"key": "client", "bg": "Възложител", "en": "Client", "sources": (PERMITS,), "single": True, "options": (
        option("client-public", "Държава или община", "State or municipality", field="client", match=r"(?<![а-я])(?:столична община|община |общ\. |со(?![а-я])|министерств|агенция|държавн|дирекция|районна администр|национал|университет|училище|болниц|мбал|умбал|софийска вода|топлофикац|метрополитен)"),
        option("client-company", "Фирма", "Company", field="client", match=r"(?<![а-яa-z])(?:еоод|ео ?од|оод|еад|ад|кд|кда|сд|ет|дззд|адсиц|ltd|gmbh)(?![а-яa-z])"),
        option("client-private", "Частно лице или друг", "Private person or other", field="client", match=r"[а-яa-z]"),
    )},
    {"key": "force", "bg": "Влизане в сила", "en": "Entry into force", "sources": (PERMITS,), "single": False, "options": (
        option("force-yes", "Влязло в сила", "In force", field="effective", match=r"[0-9]{1,2}\.[0-9]{1,2}\.(?:20|19)?[0-9]{2}|[34][0-9]{4}"),
    )},
    {"key": "basis", "bg": "Основание на визата", "en": "Basis of the visa", "sources": (VISAS,), "single": False, "options": (
        option("basis-plan", "Основно строителство", "Main construction", field="basis", match=r"чл\.? ?140(?![0-9])", unless=r"чл\.? ?(?:4[1-8]|49|5[0-6])(?![0-9])"),
        option("basis-change", "С промяна на плана", "With a plan amendment", field="basis", match=r"чл\.? ?13[34](?![0-9])"),
        option("basis-auxiliary", "Гаражи и допълващи постройки", "Garages and outbuildings", field="basis", match=r"чл\.? ?4[1-8](?![0-9])"),
        option("basis-temporary", "Временни обекти", "Temporary structures", field="basis", match=r"чл\.? ?(?:49|5[0-6])(?![0-9])"),
    )},
)


def shown(group: dict) -> list[dict]:
    """Rules run in their own order; people see the new building first."""
    return sorted(group["options"], key=lambda item: item["key"] != "work-new")


FIRST_BIT = 7  # Bits 0-6 hold description tags and project sizes.
BITS = {item["key"]: 1 << position for position, item in enumerate((item for group in GROUPS for item in group["options"]), FIRST_BIT)}
FACT_MASK = sum(BITS.values())

AMOUNT = r"([0-9][0-9 ]*(?:[.,][0-9]+)?)"
FLOOR_WORDS = {"едно": 1, "дву": 2, "три": 3, "четири": 4, "пет": 5, "шест": 6, "седем": 7, "осем": 8, "девет": 9, "десет": 10}
# key, label, unit, lowest and highest believable value, only for a building, patterns by field.
NUMBERS = (
    ("gross_m2", "РЗП", "Gross floor area", "м²", 10, 500000, False, (
        ("gross", AMOUNT), ("areas", r"рзп[^0-9]{0,12}" + AMOUNT), ("areas", r"кв\.? ?м\.?[;,] ?" + AMOUNT),
        ("note", r"рзп[^0-9]{0,12}" + AMOUNT), ("object", r"(?:рзп|разгъната застроена площ)[^0-9;]{0,24}" + AMOUNT))),
    ("footprint_m2", "Застроена площ", "Footprint", "м²", 5, 100000, False, (
        ("footprint", AMOUNT), ("areas", r"(?<![а-я])зп[^0-9]{0,12}" + AMOUNT), ("object", r"(?<![а-я])(?:зп|(?<!разгъната )застроена площ)(?!=? ?и рзп)[^0-9;]{0,16}" + AMOUNT))),
    ("floors", "Етажи", "Floors", "", 1, 45, True, (
        ("object", r"(?<![0-9.,+-])([0-9]{1,2}) ?-? ?(?:броя |бр\.? ?)?(?:надземни |жилищни )?етаж(?:а|на|ен|ни)(?![а-я])"),)),
    ("height_m", "Кота корниз", "Cornice height", "м", 3, 200, True, (
        ("object", r"(?:к\. ?к\.|кк|кота корниз)[^0-9;]{0,14}([0-9]{1,3}(?:[.,][0-9]+)?) ?м"),)),
    ("homes", "Жилища", "Homes", "", 1, 1500, True, (
        ("homes", r"([0-9]{1,4}) ?бр\.? ?(?:жил|апарт)"), ("note", r"([0-9]{1,4}) ?(?:бр\.?|броя)? ?(?:жил|апарт)"), ("note", r"бр\. ?жил\. ?([0-9]{1,4})"),
        ("object", r"(?<![№0-9.,] )(?<![№0-9.,])([0-9]{1,4}) ?(?:бр\.?|броя)? ?(?:жилища(?![а-я])|жил\.|апартамента(?![а-я]))"), ("object", r"(?:брой жилища|жилища) ?[-–:]? ?([0-9]{1,4}) ?(?:бр|/)"))),
    ("parking", "Паркоместа", "Parking spaces", "", 1, 5000, False, (
        ("homes", r"([0-9]{1,4}) ?(?:бр\.? ?)?паркомест"), ("object", r"(?<![№0-9.,])([0-9]{1,4}) ?(?:бр\.?|броя)? ?паркомест"), ("object", r"паркоместа ?[-–:]? ?([0-9]{1,4}) ?(?:бр|/)"))),
    ("power_kw", "Мощност", "Power", "kW", 1, 500000, False, (
        ("object", r"(?<![0-9.,])([0-9]{1,6}(?:[.,][0-9]+)?) ?k[wв]"),)),
)


def folded(value) -> str:
    return re.sub(r"\s+", " ", str(value).casefold()).strip()


def amount(text: str) -> float | None:
    text = text.replace(" ", "")
    # "1.250" is a thousands separator, "126.16" and "7224.54" are decimals.
    if re.fullmatch(r"[0-9]{1,3}[.,][0-9]{3}", text):
        text = re.sub(r"[.,]", "", text)
    return float(text.replace(",", ".")) if text else None


def stated_fields(raw: dict) -> dict:
    names = {folded(label): value for label, value in raw.items()}
    result = {}
    for field, labels in FIELDS.items():
        text = next((folded(names[label]) for label in labels if label in names and folded(names[label]) not in ("", "-", "–", "—", "няма")), "")
        if text:
            result[field] = text
    return result


def document_facts(code: str, raw: dict) -> tuple[list[str], dict]:
    """Return option keys and stated numbers of one original document."""
    fields = stated_fields(raw)
    words = plain(fields.get("object", ""))
    # Openings such as "Заповед за допълване на разрешение" are not the subject.
    subject = COMPILED["LEAD"].sub("", COMPILED["AMENDS"].sub("", COMPILED["LEAD"].sub("", words))).strip()
    whole = bool(project_scale(fields["object"]) & WHOLE) if "object" in fields else False
    category_text = (fields["category"] if "category" in fields else words).replace("і", "i")
    texts = {**fields, "opening": words, "object": subject, "category": category_text + " категория" if "category" in fields else category_text}
    numbers = {}
    if code != VISAS:
        for key, _, _, _, low, high, building, patterns in NUMBERS:
            if building and not whole:
                continue
            found = []
            for field, pattern in patterns:
                if field in fields and not found:
                    found = [value for value in (amount(match) for match in re.findall(pattern, fields[field])) if value is not None and low <= value <= high]
            if key == "floors" and whole:
                found += [value for word, value in FLOOR_WORDS.items() if re.search(rf"(?<![а-я]){word} ?-?етаж(?:на|ен|ни)(?![а-я])", words)]
                found += [int(value) + 1 for value in re.findall(r"(?<![а-я])[мпг]/?г? ?\+ ?([0-9]{1,2})(?![0-9.,])", fields["object"])]
                found += [int(value) + 1 for value in re.findall(r"(?<![0-9.,])([0-9]{1,2}) ?\+ ?[ат](?![а-я])", fields["object"])]
            if found:
                numbers[key] = max(found)
    keys = []
    for group in GROUPS:
        if code not in group["sources"]:
            continue
        for item in group["options"]:
            if item["only"] and item["only"] != code:
                continue
            if item["number"]:
                matched = item["number"] in numbers and item["low"] <= numbers[item["number"]] < item["high"]
            else:
                text = texts.get(item["field"], "")
                if item["scope"] == KIND:
                    text = text[:260]  # Later text is usually the location.
                matched = text != "" and (item["scope"] != KIND or whole) and re.search(item["match"], text) is not None \
                    and not (item["unless"] and re.search(item["unless"], text))
            if matched:
                keys.append(item["key"])
                if group["single"]:
                    break
    return keys, numbers


def document_bits(code: str, raw: dict) -> int:
    """Fact bits with the project size. A change to an old permit is no project."""
    keys, _ = document_facts(code, raw)
    text = stated_fields(raw).get("object", "")
    return sum(BITS[key] for key in keys) | (project_scale(text) if text and "work-amendment" not in keys else 0)
