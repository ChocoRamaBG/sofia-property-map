import unittest
from datetime import datetime, timedelta, timezone

import prune_snapshots as prune

NOW = datetime(2026, 12, 31, tzinfo=timezone.utc)


class PruneTests(unittest.TestCase):
    def test_newest_three_and_the_active_copy_stay(self):
        copies = {f"copy-{day:04d}": NOW - timedelta(days=day) for day in range(1, 8)}
        self.assertEqual(prune.choose(copies, "copy-0001", NOW), ["copy-0004", "copy-0005", "copy-0006", "copy-0007"])
        self.assertNotIn("copy-0006", prune.choose(copies, "copy-0006", NOW))

    def test_unfinished_uploads_are_kept(self):
        self.assertEqual(prune.choose({"copy-0001": NOW, "new-upload": None}, "copy-0001", NOW), [])

    def test_a_missing_active_copy_stops_everything(self):
        for copies in ({}, {"other-copy": NOW}, {"copy-0001": None, "other-copy": NOW}):
            with self.assertRaises(ValueError):
                prune.choose(copies, "copy-0001", NOW)


if __name__ == "__main__":
    unittest.main()
