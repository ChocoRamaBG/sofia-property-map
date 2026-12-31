"""Change check and the "What's new" record. All data is invented."""
import json
import unittest
from unittest.mock import patch

import deploy_planning_ftps as planning
import deploy_registry_ftps as registry
import site_news as news


def document(number, code="building_permits", text="Жилищна сграда", digest=None, plots=("68134.100.1",)):
    return {"source_code": code, "document_hash": (digest or f"{number}").rjust(64, "0"), "record_key": number, "issued_at": "2026-12-20", "cadastral_ids": list(plots),
            "raw_fields": {"№": number, "Обект": text, "Възложител": "ТАЙНО ЛИЦЕ"}}


class Host:
    """Only what the recorder uses of an FTP connection."""
    def __init__(self):
        self.files = {}

    def nlst(self, folder):
        return [name for name in self.files if name.rsplit("/", 1)[0] == folder]

    def storbinary(self, command, handle):
        self.files[command.split(" ", 1)[1]] = handle.read()

    def rename(self, old, new):
        self.files[new] = self.files.pop(old)


class NewsTests(unittest.TestCase):
    def test_new_and_changed_documents_are_told_apart(self):
        old = [document("1"), document("2")]
        now = [*old, document("2", digest="22", text="Жилищна сграда, поправка"), document("3", text="Кабел до сграда", plots=("68134.100.3",)), document("4", text="Многофамилна жилищна сграда", plots=("68134.100.4",)),
               document("5", code="exploitation_certificates", plots=())]
        update = news.registry_update(old, now)
        self.assertEqual((update["counts"], update["changed"]), ({"building_permits": 2, "exploitation_certificates": 1}, 1))
        self.assertEqual([(item["plot"], item["large"]) for item in update["items"]], [("68134.100.4", True), ("68134.100.3", False)])
        self.assertNotIn("ТАЙНО", json.dumps(update, ensure_ascii=False))
        self.assertIsNone(news.registry_update(old, old))

    def test_registers_that_grew(self):
        before = {"registers": [{"code": "plans", "records": 10}, {"code": "orders", "records": 5}]}
        after = {"registers": [{"code": "plans", "records": 12, "label_bg": "Планове", "label_en": "Plans"}, {"code": "orders", "records": 4}, {"code": "new", "records": 9}]}
        self.assertEqual(news.growth_update(before, after), {"counts": {"plans": 2}, "changed": 0, "items": [], "labels": {"plans": ["Планове", "Plans"]}})
        self.assertIsNone(news.growth_update(None, after))
        self.assertIsNone(news.growth_update(before, before))

    def test_every_check_is_recorded_and_history_is_bounded(self):
        host = Host()
        with patch.object(news, "read_remote", lambda ftp, path, limit: ftp.files[path]):
            news.record(host, "planning", None)
            for number in range(30):
                news.record(host, "planning", {"counts": {"plans": number + 1}, "changed": 0, "items": []})
            news.record(host, "planning", None)
        (path, payload), = host.files.items()
        value = json.loads(payload)
        self.assertTrue(path.endswith("/news-planning.json"))
        self.assertEqual((len(value["updates"]), value["updates"][0]["counts"]), (news.MAX_UPDATES, {"plans": 30}))
        with self.assertRaises(ValueError):
            news.record(host, "../x", None)

    def test_daily_company_checks_share_one_entry_a_week(self):
        history = None
        for day in range(1, 11):
            history = news.add(history, {"counts": {"companies": 5}, "changed": 0, "items": []}, f"2027-01-{day:02d}T02:00:00+00:00", True)
        self.assertEqual([update["counts"]["companies"] for update in history["updates"]], [15, 35])

    def test_dates_and_positions_are_not_a_change_but_reading_rules_are(self):
        def index(position=0, tag=1, day="2026-12-01"):
            return json.dumps({"reference_format": "f", "generated_at": day, "sources": [{"code": "building_permits", "snapshot_date": day}], "filter_facets": {"version": 3, "values": [[None, None, 0, 0], [None, None, 0, tag]]},
                               "parcels": {"68134.100.1": {"documents": [[0, "a", position, 1]]}}}).encode()
        self.assertEqual(registry.index_meaning(index()), registry.index_meaning(index(position=7, day="2026-12-08")))
        self.assertNotEqual(registry.index_meaning(index()), registry.index_meaning(index(tag=3)))

    def test_planning_uses_the_same_recorder(self):
        self.assertIs(planning.record, news.record)


if __name__ == "__main__":
    unittest.main()
