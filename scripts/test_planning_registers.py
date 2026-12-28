"""Rows as the official registers return them; names are invented."""
import gzip
import json
import unittest

import planning_registers as p


def cell(text="", *links):
    return {"text": text, "links": [list(link) for link in links]}


PLAN = {"Id": 2893, "Name": "САГ26-ГР00-2746/21.12.2026 г. - Заявление за разрешаване изработването на ПУП - дата на публикуване 23.12.2026г.", "OfficeName": None,
        "RegionTerrain": 'Овча купел: "КВ. "ГОРНА БАНЯ", кв. 102, Идентификатор KKKP 68134.4332.776', "Status": "Заявление за разрешаване изработването на ПУП",
        "Attachments": "Скица – предложение&esoft.portal/A/SKICA.pdf; Скица – предложение&esoft.portal/A/MOTIVIRANO PREDLOJENIE.pdf; Заявление&esoft.portal/A/ZAQVLENIE.pdf; Заявление&esoft.portal/A/ZAQVLENIE_Redacted.pdf"}
CHANGE = {"Number": "318/03.12.2026", "Hash": "abc=", "DocumentTypeName": "Разрешение за промяна на предназначението", "TakeEffect": {"DateTime": "/Date(1797544800000)/"}, "Issuer": "Началник отдел КС",
          "Employer": 'ИМЕ ФАМИЛИЯ, "ПРИМЕР" ООД', "Object": "АТЕЛИЕ 3", "Region": "Лозенец", "Scope": 'Местност: "ЛОЗЕНЕЦ ІІІ ЧАСТ", Квартал по регулация: 126, УПИ: III-449, Идентификатор КККР (сграда/СОС): 68134.902.449.1.10'}
CONTROL = {"RegNumber": "САГ26-РА30-7", "Hash": "x=", "RegDate": {"DateTime": "/Date(1787691600000)/"}, "Type": "Заповед", "Issuer": "Кмет", "Sanction": "Премахване на строеж", "ObjectType": "Сграда",
           "Object": "ПОСТРОЙКА НА ИМЕ ФАМИЛИЯ", "RegionName": "Подуяне", "Scope": "УПИ I - 570, Идентификатор КККР (имот): 68134.610.570, Идентификатор КККР (сграда/СОС): 68134.610.570.2, 68134.610.570.4"}
ORDER = [cell("266270"), cell("2026.03.31"), cell("РВТ26-РА50-43/31.03.2026 \n Одобрявам \n", ("/RegisterUrbanPlanningOrders/Info?url=JZ8%3D", "")), cell("Не"), cell("Кмет на район Витоша"), cell("Витоша"),
         cell("ИПР - изменение на план за регулация"), cell(" Местност В.З. СИМЕОНОВО, Квартал по регулация 1А, УПИ № III - 942, Идентификатор КККР (имот) 68134.1980.942,"), cell(), cell(),
         cell("", ("/ServerFiles/DownloadDocumentFile?url=5jR%3D", "Градоустройствена заповед със заличени лични данни"), ("/ServerFiles/DownloadDocumentFile?url=zzz", "Градоустройствена заповед"))]


class PlanningTests(unittest.TestCase):
    def test_plan(self):
        row = p.plan_records([PLAN])[0]
        self.assertEqual((row["k"], row["n"], row["d"], row["s"], row["ids"]), ("plan-request", "САГ26-ГР00-2746", "2026-12-21", "Овча купел", ["68134.4332.776"]))
        # An application form that is not redacted may name its author.
        self.assertEqual([path for _, path in row["f"]], ["vesoft.portal/A/SKICA.pdf", "vesoft.portal/A/ZAQVLENIE_Redacted.pdf"])

    def test_people_are_not_kept(self):
        rows = p.change_records([CHANGE]) + p.control_records([CONTROL])
        self.assertNotIn("ФАМИЛИЯ", json.dumps(rows, ensure_ascii=False))
        self.assertEqual((rows[0]["b"], rows[0]["ids"], rows[0]["d"]), ('"ПРИМЕР" ООД', ["68134.902.449"], "2026-12-03"))
        self.assertEqual((rows[1]["k"], rows[1]["ids"]), ("limit-removal", ["68134.610.570"]))
        for change in ({"Type": "Наказателно постановление"}, {"Sanction": "Глоба"}, {"Type": "Резолюция"}):
            self.assertEqual(p.control_records([CONTROL | change]), [])
        self.assertEqual(p.without_people("ПУП за имот, собственост на Име Фамилия"), "ПУП за имот")

    def test_an_order_for_many_plots_is_one_record(self):
        second = [*ORDER]
        second[7] = cell("УПИ № IV - 271, Идентификатор КККР (имот) 68134.1980.271,")
        rows = p.order_records([ORDER, second])
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["k"], rows[0]["n"], rows[0]["d"], rows[0]["x"], rows[0]["ids"]), ("order-approve", "РВТ26-РА50-43", "2026-03-31", "изменение на план за регулация", ["68134.1980.271", "68134.1980.942"]))
        self.assertEqual([path for _, path in rows[0]["f"]], ["d5jR="])

    def test_records_without_a_plot_stay_in_the_lists(self):
        order = [*ORDER]
        order[7] = cell("")
        records = {"plans": p.plan_records([PLAN | {"RegionTerrain": None}]), "orders": p.order_records([order]), "change": p.change_records([CHANGE | {"Scope": "", "Employer": None}]),
                   "reports": p.report_records([{"RegNumber": "1", "Hash": "r"}]), "control": p.control_records([CONTROL | {"Scope": None, "RegDate": None}]), "expropriation": p.expropriation_records([{"CadNumber": None}])}
        manifest = json.loads(p.build(records, {}, "2026-12-28T00:00:00Z")["manifest.json"])
        self.assertEqual([(row["records"], row["linked"], row["plots"]) for row in manifest["registers"]], [(1, 0, 0)] * 5 + [(0, 0, 0)])

    def test_interface_names_are_current(self):
        self.assertEqual(p.LABELS_FILE.read_text(encoding="utf-8"), p.labels(), "Run scripts/planning_registers.py --labels")

    def test_page_parser(self):
        page = p.Page('<form id="XSearchForms" action="/a"><input name="q" value="1"><select name="R"><option value=""></option><option value="7">А</option></select></form><table><tr><td>a<br>b <a href="/x?url=1">файл</a></td></tr></table>')
        self.assertEqual((page.forms[0]["fields"], page.forms[0]["options"]["R"]), ({"q": "1", "R": ""}, ["7"]))
        self.assertEqual(page.rows[0][0], {"text": "a\nb файл", "links": [["/x?url=1", "файл"]]})

    def test_snapshot(self):
        records = {code: [] for code in p.REGISTERS} | {"plans": p.plan_records([PLAN]), "control": p.control_records([CONTROL]),
                                                        "expropriation": p.expropriation_records([{"CadNumber": "68134.610.570", "Area": 378, "Obj": "ЗА ПАРК", "GroupType": "За благоустройствени дейности", "Typology": "Парк", "RegionName": "БАНКЯ", "RegPlan": "м. Х"}] * 2)}
        files = p.build(records, {"b": [("№ 63/20.10.2025", "h=", ["68134.610.570"])]}, "2026-12-28T00:00:00Z")
        index = gzip.decompress(files["index.txt.gz"]).decode().splitlines()
        self.assertEqual(index[1].split("\t"), ["68134.610.570", str(p.BITS["limit-expropriation"] | p.BITS["limit-removal"]), "0,2026"])
        shard = json.loads(gzip.decompress(files[f"plots-{p.zlib.crc32(b'68134.610.570') % p.SHARDS:03d}.json.gz"]))["68134.610.570"]
        self.assertEqual((shard["l"], [row["k"] for row in shard["r"]], shard["r"][1]["a"]), ({"b:63/20.10.2025": "h="}, ["limit-removal", "limit-expropriation"], 756.0))
        self.assertEqual(files["index.txt.gz"], p.build(records, {"b": []}, "2027-01-01T00:00:00Z")["index.txt.gz"])


if __name__ == "__main__":
    unittest.main()
