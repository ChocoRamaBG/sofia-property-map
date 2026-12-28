"""The generated PHP rules must give the same answers as the Python rules."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

import generate_project_scale_php as generator
import test_project_scale as samples
from project_scale import project_scale

PHP = shutil.which("php")
TARGET = Path(__file__).resolve().parents[1] / "public/project-scale.php"


class GeneratedRulesTests(unittest.TestCase):
    def test_file_is_current(self):
        self.assertEqual(TARGET.read_text(encoding="utf-8"), generator.render(), "Run scripts/generate_project_scale_php.py")

    @unittest.skipUnless(PHP, "PHP executable required")
    def test_same_answers(self):
        rows = samples.LARGE_PROJECTS + samples.SMALL_BUILDINGS + samples.MINOR_WORKS
        code = "function cadastre_fold_text($t){return mb_strtolower($t,'UTF-8');} require $argv[1]; echo json_encode(array_map('project_scale', json_decode($argv[2], true)));"
        result = subprocess.run([PHP, "-r", code, str(TARGET), json.dumps(rows)], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), [project_scale(row) for row in rows])


if __name__ == "__main__":
    unittest.main()
