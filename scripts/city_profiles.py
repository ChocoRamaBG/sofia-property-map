"""Fixed identities of the cities served by the parcel and register pipeline.

One process works on exactly one city, chosen with PERMITS_CITY. Sofia is the
default and keeps its original hosted layout. Every other city has its own
private directory, active pointers and immutable snapshots, so refreshing one
city cannot change or exhaust the file limits of another.
"""
from __future__ import annotations

import io
import json
import os
import posixpath
import re
from dataclasses import dataclass
from ftplib import FTP_TLS, error_perm
from pathlib import Path

PRIVATE_ROOT = "/htdocs/private"


@dataclass(frozen=True)
class City:
    key: str
    ekatte: str
    label_bg: str
    source_count: int
    source_prefix: str
    label_prefix: str  # Removed from the catalogue label to give the district label.
    label_pattern: str
    district_field: str
    district_from_label: str
    catalogue: str
    bounds: tuple[float, float, float, float]  # west, south, east, north
    private: str
    register_hosts: tuple[str, ...]

    @property
    def cadastral_id(self) -> re.Pattern:
        return re.compile(re.escape(self.ekatte) + r"\.[0-9]{1,6}\.[0-9]{1,6}")

    def source_key(self, position: int) -> str:
        return f"{self.source_prefix}-{position:02d}"

    def label_valid(self, label) -> bool:
        return isinstance(label, str) and len(label) <= 200 and re.fullmatch(self.label_pattern, label) is not None

    def district_label(self, label: str) -> str:
        if not self.label_valid(label):
            raise ValueError("Official source caption does not belong to the selected city")
        return re.fullmatch(self.district_from_label, label)[1]


PROFILES = {
    "sofia": City(
        key="sofia", ekatte="68134", label_bg="гр. София", source_count=24, source_prefix="sofia-district",
        label_prefix="гр. София (68134) - ", label_pattern=r"гр\. София \(68134\) - район .+",
        district_field="regname", district_from_label=r"гр\. София \(68134\) - (район .+)",
        catalogue="cadastre-sofia-sources.json", bounds=(22, 41, 25, 44), private=PRIVATE_ROOT,
        register_hosts=("nag.sofia.bg",)),
    # Burgas has no city districts in the cadastre: one export covers EKATTE
    # 07079 and its regname column is empty. The stated settlement name is used.
    "burgas": City(
        key="burgas", ekatte="07079", label_bg="гр. Бургас", source_count=1, source_prefix="burgas-district",
        label_prefix="", label_pattern=r"гр\. Бургас \(07079\)",
        district_field="ekattefn", district_from_label=r"(гр\. Бургас) \(07079\)",
        catalogue="cadastre-burgas-sources.json", bounds=(27, 42, 28, 43), private=f"{PRIVATE_ROOT}/cities/burgas",
        register_hosts=("data.egov.bg",)),
    "pleven": City(
        key="pleven", ekatte="56722", label_bg="гр. Плевен", source_count=1, source_prefix="pleven-district",
        label_prefix="", label_pattern=r"гр\. Плевен \(56722\)",
        district_field="ekattefn", district_from_label=r"(гр\. Плевен) \(56722\)",
        catalogue="cadastre-pleven-sources.json", bounds=(24, 43, 25, 44), private=f"{PRIVATE_ROOT}/cities/pleven",
        register_hosts=("pleven.bg",)),
}


def selected_city() -> City:
    key = os.environ.get("PERMITS_CITY", "").strip() or "sofia"
    if key not in PROFILES:
        raise ValueError("PERMITS_CITY must name a configured city")
    return PROFILES[key]


CITY = selected_city()
CATALOGUE_PATH = Path(__file__).resolve().parent / CITY.catalogue


def ensure_city_directory(ftp: FTP_TLS) -> None:
    """Create only the missing directories below the protected private root.

    The caller has already verified private/.htaccess, which Apache applies to
    every directory below it.
    """
    if CITY.private == PRIVATE_ROOT:
        return
    if not CITY.private.startswith(PRIVATE_ROOT + "/"):
        raise ValueError("City data must stay inside the protected private directory")
    original = ftp.pwd()
    try:
        path = PRIVATE_ROOT
        for part in CITY.private[len(PRIVATE_ROOT) + 1:].split("/"):
            path += "/" + part
            try:
                ftp.cwd(path)
            except error_perm:
                ftp.mkd(path)
                ftp.cwd(path)
        # A marker keeps the directory non-empty: some FTP servers answer NLST
        # on an empty directory with an error, which publishers must not guess at.
        names = set()
        try:
            names = {posixpath.basename(name.rstrip("/")) for name in ftp.nlst(CITY.private)}
        except error_perm as error:
            if not str(error).startswith("550"):
                raise
        if "city.json" not in names:
            ftp.storbinary(f"STOR {CITY.private}/city.json", io.BytesIO(json.dumps({"version": 1, "city": CITY.key}).encode("ascii")))
        if "city.json" not in {posixpath.basename(name.rstrip("/")) for name in ftp.nlst(CITY.private)}:
            raise ValueError("City data directory could not be listed after creation")
    finally:
        ftp.cwd(original)
