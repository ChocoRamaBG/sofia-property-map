"""Companies linked by address in Burgas; every company and address is invented."""
import json
import os
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path

os.environ.setdefault("PERMITS_CITY", "burgas")
import city_company_addresses as c
from deploy_planning_ftps import read_candidate
from test_parcel_catalogue_api import PHP, ROOT

PLOTS = [("07079.1.1", "ул. Примерна", "5", "гр. Бургас, ул. Примерна № 5"),
         ("07079.1.2", "ул. Двойна", "7", "гр. Бургас, ул. Двойна № 7"), ("07079.1.3", "ул. Двойна", "7", "гр. Бургас, ул. Двойна № 7"),
         ("07079.1.4", "ул. Селска", "3", "гр. Бургас, кв. Пробно, ул. Селска № 3"),
         ("07079.1.5", "", "", "гр. Бургас, ж.к. Измислен, бл. 50"), ("07079.1.6", "", "", "гр. Бургас, ж.к. Измислен, бл. 50А")]


def link(address):
    stats = Counter()
    streets, blocks, stated = c.reference(({"cadnum": a, "strename": b, "strnum": n, "immaddr": d} for a, b, n, d in PLOTS), stats)
    return c.link({"106617365": {"uic": "106617365", "name": "ПРИМЕР", "legal_form": "Дружество с ограничена отговорност", "activity": "", "as_of": "2026-01-01", "raw": address}}, streets, blocks, stated, stats)


class CityCompanyTests(unittest.TestCase):
    def test_only_one_exact_plot_is_linked(self):
        for address, plot in (("бул./ул. ПРИМЕРНА № 5, ет. 2, ап. 3", "07079.1.1"), ("бул./ул. ул. Примерна № 5 Телефон: 0888123456", "07079.1.1"), ("ул. Двойна № 7", None), ("ул. Примерна № 6", None),
                              ("ж.к. ИЗМИСЛЕН, бл. 50, вх. А, ет. 1, ап. 1", "07079.1.5"), ('ж.к. "Измислен", бл. 50 А, вх. 2', "07079.1.6"), ("ж.к. Измислен, бл. 51", None), ("ж.к. Друг, бл. 50", None),
                              ("ул. Селска № 3", None), ("кв. Пробно, ул. Селска № 3", "07079.1.4"), ("кв. Друг, ул. Примерна № 5", None), ("", None)):
            found = link(address)
            self.assertEqual(list(found), [plot] if plot else [], address)
            text = json.dumps(found, ensure_ascii=False)
            self.assertFalse(any(part in text for part in ("0888", "ап.", "вх.", "raw")), text)

    def test_snapshot_and_reply(self):
        stats = Counter({"linked companies": 1, "companies in the city": 2})
        files = c.build(link("ул. Примерна № 5"), stats, "2026-12-29T00:00:00Z", "a" * 40, {"07079.1.1": (42.5, 27.46)})
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("city.php", "city-businesses.php", "business-data.php"):
                (root / name).write_bytes((ROOT / "public" / name).read_bytes())
            private = root / "private/cities/burgas"
            target = private / "addresses-snapshots" / json.loads(files["addresses-active.json"])["snapshot_id"]
            target.mkdir(parents=True)
            for name, payload in files.items():
                (target / name).write_bytes(payload)
            (private / "addresses-active.json").write_bytes(files["addresses-active.json"])
            self.assertEqual(len(read_candidate(target, "addresses")[3]), c.SHARDS + 1)

            def ask(**query):
                code = "$_GET=json_decode($argv[1],true); $_SERVER['REQUEST_METHOD']='GET'; require $argv[2];"
                return json.loads(subprocess.run([PHP, "-r", code, json.dumps(query), str(root / "business-data.php")], capture_output=True, text=True, check=True).stdout)

            reply = ask(city="burgas", action="plot", id="07079.1.1", offset="0", limit="20")
            self.assertEqual((reply["total"], reply["companies"][0]["registered_address"], reply["companies"][0]["match_method"]), (1, "гр. Бургас, ул. Примерна № 5", "cadastre_address"))
            self.assertEqual(ask(city="burgas", action="plot", id="07079.9.9")["total"], 0)
            view = {"city": "burgas", "action": "viewport", "north": "42.6", "south": "42.4", "east": "27.6", "west": "27.3"}
            near = ask(**view, zoom="17")
            self.assertEqual((near["items"][0]["cadastral_id"], near["items"][0]["company_name"], near["company_total"], near["coverage"]["counts"]["city_candidates"]), ("07079.1.1", "ПРИМЕР", 1, 2))
            self.assertEqual(ask(**view, zoom="11")["items"][0]["kind"], "cluster")
            self.assertEqual(ask(**view, zoom="17", q="друго")["total"], 0)
            self.assertEqual(ask(city="burgas", action="search", q="пример")["results"][0]["cadastral_id"], "07079.1.1")
            self.assertEqual(ask(city="burgas", action="search", q="п")["status"], "invalid_request")
            for query in ({"id": "68134.1.1"}, {"id": "07079.1.1", "limit": "0"}, {"id": "07079.1.1", "action": "viewport"}, {"id": "07079.1.1", "action": "other"}):
                self.assertEqual(ask(**({"city": "burgas", "action": "plot"} | query))["status"], "invalid_request")
            self.assertEqual(ask(city="pleven", action="plot", id="56722.1.1")["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
