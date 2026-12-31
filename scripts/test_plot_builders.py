"""Builder labels for the map; every name and plot is invented."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("PERMITS_CITY", "burgas")
import plot_builders as b
from deploy_planning_ftps import read_candidate
from test_parcel_catalogue_api import PHP, ROOT

os.environ["SOFIA_PHP_BINARY"] = PHP


def document(code, date, client, *plots):
    return {"source_code": code, "issued_at": date, "document_hash": f"{code}{date}{client}", "cadastral_ids": list(plots), "raw_fields": {"Възложител": client}}


class PlotBuilderTests(unittest.TestCase):
    def test_labels_and_reply(self):
        documents = [document("building_permits", "2020-01-01", '"СТАР ПРИМЕР" ООД', "07079.1.1"), document("building_permits", "2025-01-01", '"НОВ ПРИМЕР" ЕООД, "ВТОРИ" АД', "07079.1.1"),
                     document("exploitation_certificates", "2026-01-01", '"ТРЕТИ" ООД', "07079.1.1"), document("building_permits", "2025-01-01", "Измислен Човек Примеров", "07079.1.2"),
                     document("building_permits", "2025-01-01", 'ЕТ "ЧОВЕК ПРИМЕРОВ"', "07079.1.3"), document("building_permits", "2025-01-01", '"КАБЕЛ" ЕАД', *[f"07079.2.{n}" for n in range(1, 20)]),
                     document("building_permits", "2026-06-01", '"МРЕЖА" ЕАД', "07079.1.1", "07079.1.4") | {"raw_fields": {"Възложител": '"МРЕЖА" ЕАД', "Обект": "Външно електрозахранване кабел НН"}}]
        labels = b.choose(documents, b.clients(documents))
        self.assertEqual(labels, {"07079.1.1": ["„НОВ ПРИМЕР“ ЕООД", 1]})
        files = b.build(labels, "2026-12-31T00:00:00Z")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("city.php", "plot-builders.php"):
                (root / name).write_bytes((ROOT / "public" / name).read_bytes())
            private = root / "private/cities/burgas"
            target = private / "builders-snapshots" / json.loads(files["builders-active.json"])["snapshot_id"]
            target.mkdir(parents=True)
            for name, payload in files.items():
                (target / name).write_bytes(payload)
            (private / "builders-active.json").write_bytes(files["builders-active.json"])
            self.assertEqual(len(read_candidate(target, "builders")[3]), b.SHARDS)

            def ask(regions, city="burgas"):
                code = "$_GET=json_decode($argv[1],true); require $argv[2];"
                return json.loads(subprocess.run([PHP, "-r", code, json.dumps({"city": city, "regions": regions}), str(root / "plot-builders.php")], capture_output=True, text=True, check=True).stdout)

            self.assertEqual(ask("07079.1,07079.9")["plots"], {"07079.1.1": ["„НОВ ПРИМЕР“ ЕООД", 1]})
            self.assertEqual([ask(value)["status"] for value in ("", "68134.1", "07079.1.1", ",".join(f"07079.{n}" for n in range(1, 14)))], ["invalid_request"] * 4)
            self.assertEqual(ask("68134.1", "sofia")["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
