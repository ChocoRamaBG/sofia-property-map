"""Companies of documents and the Commercial Register extract. Names are invented."""
import csv
import json
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import company_register as c
from deploy_planning_ftps import read_candidate
from test_parcel_catalogue_api import PHP, ROOT

ROWS = [("106617365", "ПРИМЕР БИЛД", "Еднолично дружество с ограничена отговорност", "гр. Враца, п.к. 3000", "21.08.2026г."),
        ("106617365", "ПРИМЕР БИЛД", "Еднолично дружество с ограничена отговорност", "гр. София, п.к. 1000", "21.09.2026г."),
        ("131235435", "ДВОЙНО ИМЕ", "Дружество с ограничена отговорност", "с. Проба", "01.01.2026г."),
        ("121759222", "ДВОЙНО-ИМЕ", "Акционерно дружество", "гр. Бургас", "01.01.2026г."),
        ("831915121", "ИМЕ ФАМИЛИЯ", "Едноличен търговец", "гр. София", "01.01.2026г.")]


class CompanyRegisterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        root = Path(cls.folder.name)
        with (root / "registry_agency_data_mega.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["ЕИК/ПИК", "Фирма/Наименование", "Правна форма", "Населено място", "Състояние към дата", "Физическо лице"])
            writer.writerows([*row, "ТАЙНО ЛИЦЕ"] for row in ROWS)
        cls.items = c.companies(root, Counter())
        cls.files = c.build(cls.items, "2026-12-29T00:00:00Z")
        pointer = json.loads(cls.files["company-active.json"])
        cls.private = root / "private"
        target = cls.private / "company-snapshots" / pointer["snapshot_id"]
        target.mkdir(parents=True)
        for name, payload in cls.files.items():
            (target / name).write_bytes(payload)
        (cls.private / "company-active.json").write_bytes(cls.files["company-active.json"])
        (root / "company-register.php").write_bytes((ROOT / "public/company-register.php").read_bytes())
        cls.root, cls.snapshot = root, target

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def look(self, *names):
        code = "function bounded_registry_json($p,$l,$x=null,$h=null){return json_decode(file_get_contents($p),true);} require $argv[1]; echo json_encode(array_map(fn($r)=>$r['register']??null, company_register(array_map(fn($v)=>['value'=>$v], json_decode($argv[2],true)))), JSON_UNESCAPED_UNICODE);"
        return json.loads(subprocess.run([PHP, "-r", code, str(self.root / "company-register.php"), json.dumps(names)], capture_output=True, text=True, check=True).stdout)

    def test_lookup(self):
        exact, form, other, unknown, public = self.look("„Пример Билд“ ЕООД", "„ДВОЙНО ИМЕ“ АД", "ДВОЙНО ИМЕ ЕАД", "„НЯМА ТАКАВА“ ООД", "Столична община")
        self.assertEqual(exact, {"name": "Пример Билд", "uic": "106617365", "seat": "гр. София", "as_of": "2026-09-21"})
        self.assertEqual((form["uic"], other["uic"], unknown["uic"], unknown["name"]), ("121759222", None, None, "НЯМА ТАКАВА"))
        self.assertIsNone(public)

    def test_only_company_facts_are_kept(self):
        self.assertEqual(len(self.items), 3)
        import gzip
        text = "".join(gzip.decompress(payload).decode() for name, payload in self.files.items() if name.endswith(".gz"))
        self.assertNotIn("тайно", text.lower())
        self.assertNotIn("831915121", text)

    def test_uploader_accepts_the_snapshot(self):
        manifest, _, _, files = read_candidate(self.snapshot, "company")
        self.assertEqual((manifest["registers"], len(files)), ([{"code": "companies", "records": 3}], c.SHARDS))


if __name__ == "__main__":
    unittest.main()
