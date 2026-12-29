"""Notices as Burgas and Pleven publish them; every name is invented."""
import json
import unittest
from datetime import date

import planning_cities as c

HEAD = "Съобщение Публикувано на: Петък, 18 Декември 2026, 16:36 Валидно до: ДО ИМЕ ПРЕЗИМЕ ФАМИЛИЯ УЛ. „ПРИМЕР“ №1 "
TAIL = " Ст.Примерова - Гл.специалист Актуално Новини Обяви"


def notice(text, title="Съобщение", path="bg/obyavi-i-saobshteniya/saobshtenie-za-izdadena-zapoved"):
    return c.notice_records(title, HEAD + text + TAIL, path, date(2026, 12, 29), "bg/obyavi-stroitelstvo")


class CityPlanningTests(unittest.TestCase):
    def one(self, text, **values):
        rows = notice(text, **values)
        self.assertEqual(len(rows), 1, rows)
        self.assertNotIn("ФАМИЛИЯ", json.dumps(rows, ensure_ascii=False).upper())
        return rows[0]

    def test_kinds(self):
        for text, kind in (
                ("Уведомяваме Ви, че е изготвен проект за изменение на ПУП-ПРЗ и РУП за УПИ V-1694 в кв.97 по плана на ЦГЧ, гр.Бургас, ПИ с идентификатор 07079.609.123", "plan-procedure"),
                ("Уведомяваме Ви, че със Заповед №885/30.03.2022г. на заместник-кмет се разрешава да се изработи проект за ПУП-ПРЗ за ПИ с идентификатор 07079.13.1230 и се одобрява изготвено задание", "order-allow"),
                ("Уведомяваме Ви, че е издадена Заповед № 3490/14.10.2026г. на Заместник-кмет за одобряване на проект на ПУП-ПРЗ за ПИ 07079.12.678", "order-approve"),
                ("Уведомяваме Ви, че на основание чл.140 от ЗУТ е издадена виза за проектиране на преустройство на сграда с идентификатор 07079.610.295.3", "visa-issued"),
                ("съобщава, че на основание чл.225а, ал. 1 е издадена Заповед № 1415/31.05.2021 г. за премахване на незаконен строеж в ПИ 07079.610.1", "limit-removal"),
                ("На основание чл. 196, ал. 2 от ЗУТ комисия ще огледа сграда с идентификатор 07079.610.1.2", "limit-stop"),
                ("Уведомяваме Ви, че със Заповед №877/30.03.2022г. се изменя Заповед №3480/25.11.2021г. за разрешаване изменение на ПУП-ПРЗ за УПИ I-66", "order-other")):
            self.assertEqual(self.one(text)["k"], kind, text)
        for text in ("Уведомяваме Ви, че е издадено разрешение за строеж № 69/07.04.2026 г. за обект: Кабел в ПИ 07079.653.283", "На основание чл.61 откривам производство за отсичане на дървета в ПИ 07079.653.283"):
            self.assertEqual(notice(text), [])

    def test_fields(self):
        row = self.one("Уведомяваме Ви, че е издадена Заповед № 720/13.03.2026г. за одобряване на изменение на ПУП-ПРЗ за УПИ XXII-217, XXIV-216 в кв.3 по плана на ж.к. \"Зорница\", гр.Бургас /ПИ с идентификатори 07079.601.217, 07079.601.216/")
        self.assertEqual((row["n"], row["d"], row["x"], row["ids"]), ("720", "2026-03-13", "Изменение на ПУП-ПРЗ", ["07079.601.216", "07079.601.217"]))
        self.assertTrue(row["p"].startswith("УПИ XXII-217, XXIV-216, кв.3"), row["p"])
        self.assertEqual(self.one("Уведомяваме Ви, че е изготвен проект за ПУП-ПРЗ за ПИ 07079.1.2")["d"], "2026-12-18")

    def test_a_cited_old_decision_gives_no_date(self):
        row = self.one("Уведомяваме Ви, че се открива процедура за принудително отчуждаване на ПИ 07079.1.2 по план, одобрен с Решение № 43-7/26.06.2018г.")
        self.assertEqual((row.get("n"), row["d"]), (None, "2026-12-18"))

    def test_one_notice_with_several_orders(self):
        rows = notice("На основание чл.124б, ал.2 от ЗУТ, Община Бургас съобщава: - Със Заповед №3882/13.11.2026г. се разрешава да се изработи проект за ПУП-ПРЗ за ПИ 07079.1.2. - Със Заповед №3883/13.11.2026г. се разрешава да се изработи проект за ПУП-ПЗ за ПИ 07079.1.3")
        self.assertEqual([(row["n"], row["ids"]) for row in rows], [("3882", ["07079.1.2"]), ("3883", ["07079.1.3"])])
        self.assertEqual(len(c.merge_notices(rows + rows)), 2)

    def test_neighbours_are_not_expropriated(self):
        row = self.one("На основание чл.25 от ЗОС се отчуждава част от ПИ с идентификатор 07079.820.1081 с площ 1153 кв.м, при граници: ПИ 07079.820.1330, 07079.820.1078 и ПИ 07079.820.500", title="Заповед за отчуждаване №257/28.01.2026г.")
        self.assertEqual((row["k"], row["n"], row["ids"]), ("limit-expropriation", "257", ["07079.820.1081"]))

    def test_links_never_spell_a_name(self):
        for path, safe in (("bg/obyavi-i-saobshteniya/saobshtenie-do-ime-prezime-familiya", False), ("bg/obyavi-i-saobshteniya/uvedomlenie-do-ime-za-proekt", False), ("bg/obyavi-i-saobshteniya/saobshtenie-do-sobstvenitsi-i-nositeli", True),
                           ("bg/obyavi-i-saobshteniya/saobshtenie-za-izdadena-zapoved-4163/04122026-g", True)):
            self.assertEqual(c.safe_link(path, "list") == path, safe, path)

    def test_list_page(self):
        page = c.Page('<main><h3><a href="bg/a/1">Съобщение едно</a></h3><p>Текст<br>още</p><a href="bg/a/1">Прочетете повече</a><a href="bg/a/page/18">3</a></main><h3><a href="bg/x">Меню</a></h3>')
        self.assertEqual((page.headlines, len(page.links), page.text), ([("Съобщение едно", "bg/a/1")], 4, "Съобщение едно Текст още Прочетете повече3"))

    def test_pleven_rows(self):
        plan = c.pleven_row("plans", ["3", 'ТСУ-26-822-1/10.04.2019г. "Пример - Иванов" и "Проба" ООД', "РД-12-192/10.05.2019г.", "КПИИ за ПИ 56722.652.496"], "p")
        self.assertEqual((plan["k"], plan["n"], plan["d"], plan["ids"]), ("order-allow", "РД-12-192", "2019-05-10", ["56722.652.496"]))
        order = c.pleven_row("orders", ["РД-11:1211/15.10.2025г. И. Фамилия", "РД-12-131/06.04.2026г.", "Решение №536/30.01.2025г.", "Изменение на ПУП за УПИ X-1099, собственост на Име Фамилия"], "p")
        self.assertEqual((order["k"], order["n"], order["x"], order.get("b")), ("order-approve", "РД-12-131", "Изменение на ПУП за УПИ X-1099", None))
        self.assertIsNone(c.pleven_row("orders", ["Заявление входящ №", "Заповед - номер и дата", "", "Местонахождение"], "p"))
        passport = c.pleven_row("passports", ["№1/02.01.2025г.", "Жилищна сграда", "ПИ 56722.1.2"], "p")
        self.assertEqual((passport["n"], passport["k"], passport["ids"]), ("1", "building-passport", ["56722.1.2"]))
        kiosk = c.pleven_row("kiosks", ["1-в/11.06.2026г.", "Име Фамилия", "павилион", "ПИ 56722.654.416", "до 2030"], "p")
        self.assertEqual((kiosk["ids"], "b" in kiosk), (["56722.654.416"], False))

    def test_snapshot_names_the_city_registers(self):
        city = c.CITIES["pleven"]
        rows = {code: [] for code in city["names"]} | {"orders": [c.pleven_row("orders", ["", "РД-12-131/06.04.2026г.", "ПУП за ПИ 56722.1.2"], "p")]}
        manifest = json.loads(c.build(rows, {}, "2026-12-29T00:00:00Z", city["names"], city["host"], tuple(city["names"]))["manifest.json"])
        self.assertEqual([(row["code"], row["records"], len(row["lists"])) for row in manifest["registers"]], [("plans", 0, 0), ("orders", 1, 1), ("passports", 0, 0), ("kiosks", 0, 0)])


if __name__ == "__main__":
    unittest.main()
