"""Source identities and historical column labels for Sofia register exports."""

from city_profiles import CITY

SOFIA_SOURCES = {
    "building_permits": {
        "label_bg": "Регистър на разрешенията за строеж",
        "label_en": "Building permits register",
        "source_url": "https://nag.sofia.bg/RegisterBuildingPermitsPortal/Index",
        "form_id": "RegisterBuildingPermitsPortalSearchForms",
        "required_headers": ["№", "Издател", "Район", "Обхват"],
        "columns": ["Разрешение за строеж", "Поле 2", "Поле 3", "Влязло в сила на", "Издател", "Възложител", "Обект", "Район", "Местоположение"],
    },
    "exploitation_certificates": {
        "label_bg": "Регистър на удостоверенията за въвеждане в експлоатация",
        "label_en": "Certificates for putting buildings into use",
        "source_url": "https://nag.sofia.bg/RegisterCertificateForExploitationBuildings",
        "form_id": "RegisterCertificateForExploitationBuildingsSearchForms",
        "required_headers": ["№", "Издател", "Надзор", "Район", "Обхват"],
        "columns": ["Удостоверение", "Поле 2", "Издател", "Строителен надзор", "Обект", "Район", "Местоположение"],
    },
    "projecting_visas": {
        "label_bg": "Регистър на визите за проектиране",
        "label_en": "Design visas register",
        "source_url": "https://nag.sofia.bg/RegisterVisasOfProection",
        "form_id": "RegisterVisasOfProectionSearchForms",
        # This register embeds the first page in the HTML, including after
        # Search. Subsequent page-size/pager operations use AJAX Grid_ReadData.
        "binding_mode": "server-initialized",
        "required_headers": ["Номер", "Дата", "Издател", "Район", "Обхват"],
        "columns": ["Дата", "Виза", "Основание", "Издател", "Район", "Местоположение"],
    },
    "exploitation_certificates_legacy": {
        "label_bg": "Архивен регистър на удостоверенията за въвеждане в експлоатация",
        "label_en": "Archived certificates for putting buildings into use",
        "source_url": "http://up.gis-sofia.bg/",
        "columns": ["Удостоверение", "Издател", "Възложител", "Обект", "Район", "Местност", "Квартал", "УПИ", "Пл. №", "Адрес"],
    },
}
SOFIA_CORE_CODES = ("building_permits", "exploitation_certificates", "projecting_visas")

# Burgas publishes yearly files on the national open-data portal. It has no
# design-visa register, so that type is absent rather than published as empty.
BURGAS_ORGANISATION = "cbf41545-cc03-4d36-ac03-ccb747d89912"
BURGAS_SOURCES = {
    "building_permits": {
        "label_bg": "Община Бургас — регистри на издадените разрешения за строеж",
        "label_en": "Burgas Municipality building permits registers",
        "source_url": f"https://data.egov.bg/organisation/{BURGAS_ORGANISATION}/datasets?q=%D1%81%D1%82%D1%80%D0%BE%D0%B5%D0%B6",
        "columns": [],
    },
    "exploitation_certificates": {
        "label_bg": "Община Бургас — обекти, въведени в експлоатация (IV и V категория)",
        "label_en": "Burgas Municipality buildings put into use (categories IV and V)",
        "source_url": "https://data.egov.bg/organisation/dataset/7af811a7-3810-4e7c-aa83-d434237ac679",
        "columns": [],
    },
}
BURGAS_CORE_CODES = ("building_permits", "exploitation_certificates")

# Pleven publishes yearly Excel files on its own site, also without design visas.
PLEVEN_PAGES = {
    "building_permits": "https://pleven.bg/bg/publichni-registri/razresheniya-za-stroezh-do-30062017g",
    "exploitation_certificates": "https://pleven.bg/bg/registar-za-izdadenite-udostovereniya-za-vavezhdane-v-eksploatatsiya/registar-za-izdadenite-udostovereniya-za-vavezhdane-v-eksploatatsiya",
}
PLEVEN_SOURCES = {
    "building_permits": {
        "label_bg": "Община Плевен — регистър на издадените разрешения за строеж",
        "label_en": "Pleven Municipality building permits register",
        "source_url": PLEVEN_PAGES["building_permits"],
        "columns": [],
    },
    "exploitation_certificates": {
        "label_bg": "Община Плевен — удостоверения за въвеждане в експлоатация",
        "label_en": "Pleven Municipality certificates for putting buildings into use",
        "source_url": PLEVEN_PAGES["exploitation_certificates"],
        "columns": [],
    },
}

SOURCES, CORE_CODES = {
    "sofia": (SOFIA_SOURCES, SOFIA_CORE_CODES),
    "burgas": (BURGAS_SOURCES, BURGAS_CORE_CODES),
    "pleven": (PLEVEN_SOURCES, BURGAS_CORE_CODES),
}[CITY.key]


def labelled_fields(source_code: str, fields: dict) -> dict:
    """Give index-only historical exports labels without changing cell values."""
    labels = SOURCES[source_code]["columns"]
    result = {}
    for label, value in fields.items():
        if label.startswith("Column ") and label[7:].isdigit():
            index = int(label[7:]) - 1
            label = labels[index] if index < len(labels) else f"Поле {index + 1}"
        result[label] = value
    return result
