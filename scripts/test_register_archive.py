"""The open-data archive of the Commercial Register. All names are invented."""
import csv
import gzip
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import city_company_addresses as city
import company_register as register
import refresh_business_addresses as business
import register_archive as archive


def value(text):
    return [{"_": text}]


def deed(uic, name, form="EOOD", status="N", moment="2022-06-07T07:43:38", town="гр. Бургас", **place):
    seat = {"$": {"FieldOperation": "Add", "FieldEntryDate": moment}, "Contacts": [{"EMail": value("tajno@example.com")}],
            "Address": [{"CountryCode": value("BGR"), "Settlement": value(town), "Apartment": value("77"), **{key: value(text) for key, text in place.items()}}]}
    return {"$": {"UIC": uic, "CompanyName": name, "LegalForm": form, "DeedStatus": status},
            "SubDeed": [{"Seat": [seat], "Managers": [{"Manager": [{"Person": [{"Name": value("ТАЙНО ЛИЦЕ")}]}]}]}]}


class ArchiveTests(unittest.TestCase):
    def build(self, days):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with ZipFile(folder / "all.zip", "w") as target:
            for name, deeds in days.items():
                target.writestr(name, json.dumps({"Message": [{"Body": [{"Deeds": [{"Deed": deeds}]}]}]}))
        payload, stats = archive.build(folder / "all.zip")
        (folder / "a.csv.gz").write_bytes(payload)
        return folder, list(archive.rows(folder / "a.csv.gz")), stats, gzip.decompress(payload).decode()

    def test_only_current_company_facts_are_kept(self):
        _, rows, stats, text = self.build({
            "20220607.json": [deed("106617365", "ПРИМЕР", Street="ул. Първа", StreetNumber="1, ет. 77")],
            "trgovski-registr-09012023g.json": [deed("106617365", "ПРИМЕР НОВ", moment="2023-01-09T01:00:00", HousingEstate="Лазур", Street="-", StreetNumber="-", Block="63"),
                                                deed("131235435", "ЕДНО ИМЕ", form="ET", Street="ул. Втора", StreetNumber="2"),
                                                deed("121759222", "ЗАКРИТА", status="C", Street="ул. Втора", StreetNumber="2")]})
        self.assertEqual([(r["ЕИК/ПИК"], r["Фирма/Наименование"], r["Адрес"], r["Състояние към дата"]) for r in rows], [("106617365", "ПРИМЕР НОВ", "ж.к. Лазур, бл. 63", "09.01.2023")])
        self.assertEqual(stats["closed"], 1)
        for hidden in ("ТАЙНО", "example.com", "77", "ЕДНО ИМЕ"):
            self.assertNotIn(hidden, text)

    def test_extract_always_wins(self):
        folder, rows, _, _ = self.build({"20220607.json": [deed("106617365", "СТАРО", Street="Първа", StreetNumber="1"), deed("121759222", "САМО АРХИВ", Street="Първа", StreetNumber="1")]})
        fields = list(business.FIELD_MAP.values())
        with (folder / "registry_agency_data_mega.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()  # The company has moved away; its old address must not return.
            writer.writerow(dict.fromkeys(fields, "") | {"ЕИК/ПИК": "106617365", "UIC_Query": "106617365", "Фирма/Наименование": "НОВО", "Правна форма": "Еднолично дружество с ограничена отговорност",
                                                          "Държава": "БЪЛГАРИЯ", "Населено място": "гр. Враца", "Адрес": "ул. Друга № 5"})
        source = {"files": [{"name": "registry_agency_data_mega.csv"}]}
        selected, counts = business.select_companies(folder, source, rows)
        self.assertEqual((selected["106617365"][2]["name"], counts["archive_companies"]), ("НОВО", 1))
        named = register.companies(folder, Counter(), rows)
        self.assertEqual((named["106617365"][1], named["121759222"][0]), ("НОВО", "2022-06-07"))
        with patch.dict(city.TOWNS, {city.CITY.key: "бургас"}):
            self.assertEqual(set(city.companies(folder, Counter(), rows)), {"121759222"})

    def test_later_rows_can_move_or_close_a_company(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        fields = [field for field in business.FIELD_MAP.values() if field != "Физическо лице"]
        base = {"Правна форма": "Еднолично дружество с ограничена отговорност", "Държава": "БЪЛГАРИЯ", "Населено място": "гр. Бургас", "Адрес": "ул. Първа № 1", "Състояние към дата": "01.09.2026г."}
        moved, closed = {"UIC_Query": "106617365", "ЕИК/ПИК": "106617365", "Фирма/Наименование": "ПРИМЕР"}, {"UIC_Query": "121759222", "ЕИК/ПИК": "121759222", "Фирма/Наименование": "ЗАКРИТА"}
        later = [moved | base | {"Населено място": "гр. Враца", "Състояние към дата": "28.12.2026г."}, {"UIC_Query": "121759222", "ЕИК/ПИК": "121759222", "Състояние към дата": "28.12.2026г."}]
        with (folder / "registry_agency_data_mega.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows([moved | base, closed | base, *later])
        old = [closed | base | {"Състояние към дата": "07.06.2022"}]
        with patch.dict(city.TOWNS, {city.CITY.key: "бургас"}):
            self.assertEqual(city.companies(folder, Counter(), old), {})
        self.assertEqual(set(register.companies(folder, Counter(), old)), {"106617365"})
        selected, _ = business.select_companies(folder, {"files": [{"name": "registry_agency_data_mega.csv"}]}, old)
        self.assertEqual(selected["121759222"][0], "2026-12-28")
        self.assertNotEqual(selected["121759222"][4], None)

    def test_published_archive_is_clean(self):
        rows = list(archive.rows())
        self.assertGreater(len(rows), 90_000)
        self.assertEqual(len({r["ЕИК/ПИК"] for r in rows}), len(rows))
        for row in rows:
            self.assertTrue(business.valid_uic(row["ЕИК/ПИК"]) and row["Правна форма"].lower() in register.FORMS)
            self.assertIsNone(business.CONTACT.search(row["Адрес"]))
            self.assertNotRegex(row["Адрес"], r"(?i)(?<![а-я])(?:ап|ет|вх|апартамент|етаж|вход)\.?\s*№?\s*\d")


if __name__ == "__main__":
    unittest.main()
