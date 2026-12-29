"""Names of private clients: hidden, not searchable, shown only after a password. All names are invented."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("PERMITS_CITY", "burgas")
import burgas_registers
import deploy_people_access as deploy
from city_test_support import official_zip, prepare_site  # noqa: F401
from test_parcel_catalogue_api import PHP, ROOT

PASSWORD = "дълга примерна парола 1"


def php(code, *arguments):
    result = subprocess.run([PHP, "-r", code, *arguments], capture_output=True, text=True)
    if result.returncode:
        raise AssertionError(result.stderr + result.stdout)
    return result.stdout


class PeopleAccessTests(unittest.TestCase):
    def split(self, value):
        return json.loads(php("require $argv[1]; echo json_encode(people_split($argv[2]), JSON_UNESCAPED_UNICODE);", str(ROOT / "public/people-access.php"), value))

    def test_split(self):
        for value, organizations, people in (
                ("ПРИМЕР БИЛД ЕООД, ИМЕ ПЪРВО, ИМЕ ПРЕЗИМЕ ФАМИЛИЯ - ДРУГА", ["ПРИМЕР БИЛД ЕООД"], ["ИМЕ ПЪРВО", "ИМЕ ПРЕЗИМЕ ФАМИЛИЯ - ДРУГА"]),
                ("Име Първо и Име Второ", [], ["Име Първо", "Име Второ"]),
                ("ИМЕ ПЪРВО И ПРИМЕР ЕООД", ["ПРИМЕР ЕООД"], ["ИМЕ ПЪРВО"]),
                ("Име Първо и „Пример“ ООД", ["„Пример“ ООД"], ["Име Първо"]),
                ("„Пример“ ЕООД чрез Име Фамилия", ["„Пример“ ЕООД"], ["чрез Име Фамилия"]),
                ("„Пример“ ЕООД, представлявано от Име Фамилия", ["„Пример“ ЕООД"], ["представлявано от Име Фамилия"]),
                ("ЕТ „Име Фамилия“", [], ["ЕТ „Име Фамилия“"]),
                ("СТРОЙКОНТРОЛ И КОНСУЛТ ЕООД", ["СТРОЙКОНТРОЛ И КОНСУЛТ ЕООД"], []),
                ("Столична община", ["Столична община"], [])):
            self.assertEqual(self.split(value), [organizations, people], value)

    def test_public_values_and_search(self):
        source = (ROOT / "public/api.php").read_text(encoding="utf-8")
        functions = source[source.index("function keyword_value_mask("):source.index("function keyword_database_masks(")]
        code = "require $argv[1]; function cadastre_fold_text($t){return mb_strtolower($t);} " + functions + """
            $f=['ВЪЗЛОЖИТЕЛ'=>'ПРИМЕР БИЛД ЕООД, ИМЕ ФАМИЛИЯ','ОБЕКТ'=>'Сграда'];
            echo json_encode([people_public_fields($f)['ВЪЗЛОЖИТЕЛ'], keyword_document_mask($f,['фамилия']), keyword_document_mask($f,['пример билд']), keyword_document_mask($f,['сграда']), people_names($f)], JSON_UNESCAPED_UNICODE);"""
        self.assertEqual(json.loads(php(code, str(ROOT / "public/people-access.php"))), ["ПРИМЕР БИЛД ЕООД, 1 частно лице", 0, 1, 1, ["ИМЕ ФАМИЛИЯ"]])

    def test_a_withheld_name_is_not_a_name(self):
        code = "require $argv[1]; echo json_encode(people_names(['Възложител'=>$argv[2]]), JSON_UNESCAPED_UNICODE);"
        path = str(ROOT / "public/people-access.php")
        self.assertEqual(json.loads(php(code, path, burgas_registers.WITHHELD)), [])
        self.assertEqual(json.loads(php(code, path, "„Пример“ ООД; " + burgas_registers.WITHHELD)), [])

    def test_password(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "private").mkdir()
            (root / "people-access.php").write_bytes((ROOT / "public/people-access.php").read_bytes())
            (root / "index.php").write_text("<?php require __DIR__.'/people-access.php'; if (isset($_GET['s'])) { echo people_state(); exit; } [$b,$c]=people_session(); http_response_code($c); echo json_encode($b);")
            import socket, time, urllib.request, urllib.error
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0)); port = probe.getsockname()[1]
            server = subprocess.Popen([PHP, "-S", f"127.0.0.1:{port}", "-t", folder], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

            def call(query="", body=None, cookie=""):
                request = urllib.request.Request(f"http://127.0.0.1:{port}/index.php{query}", data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json", "Cookie": cookie})
                try:
                    with opener.open(request, timeout=10) as response:
                        return response.status, response.read().decode(), response.headers.get("Set-Cookie", "")
                except urllib.error.HTTPError as error:
                    return error.code, error.read().decode(), ""
            try:
                for _ in range(50):
                    try: call("?s=1"); break
                    except OSError: time.sleep(.1)
                self.assertEqual(call("?s=1")[1], "off")
                self.assertEqual(call(body={"password": PASSWORD})[0], 503)
                stored = deploy.config(PASSWORD, b"")
                self.assertNotIn(PASSWORD.encode(), stored)
                self.assertEqual(deploy.config(PASSWORD, stored), stored)
                self.assertNotEqual(deploy.config(PASSWORD + "2", stored), stored)
                (root / "private/people-access.php").write_bytes(stored)
                self.assertEqual(call("?s=1")[1], "locked")
                self.assertEqual(call()[0], 405)
                status, _, cookie = call(body={"password": PASSWORD})
                self.assertEqual(status, 200)
                self.assertTrue(all(flag in cookie.lower() for flag in ("httponly", "secure", "samesite=strict")), cookie)
                value = cookie.split(";")[0]
                self.assertEqual(call("?s=1", cookie=value)[1], "open")
                self.assertEqual(call("?s=1", cookie=value[:-1] + ("0" if value[-1] != "0" else "1"))[1], "locked")
                later = value.replace(value.split("=")[1][:10], str(int(value.split("=")[1][:10]) + 100))
                self.assertEqual(call("?s=1", cookie=later)[1], "locked")
                self.assertEqual([call(body={"password": "грешна"})[0] for _ in range(6)], [403] * 5 + [429])
                self.assertEqual(call(body={"password": PASSWORD})[0], 429)
                (root / "private/people-access.php").write_bytes(deploy.config("", stored))
                self.assertEqual(call("?s=1", cookie=value)[1], "off")
            finally:
                server.kill(); server.wait()

    def test_weak_or_reused_passwords_are_refused(self):
        os.environ["FTP_PASSWORD"] = "hosting-password-x"
        try:
            for value, reason in (("кратка", "too short"), ("д" * 37, "too long"), ("първи ред\nвтори ред", "one line"), ("hosting-password-x", "differ")):
                with self.assertRaisesRegex(ValueError, reason):
                    deploy.config(value, b"")
        finally:
            del os.environ["FTP_PASSWORD"]


if __name__ == "__main__":
    unittest.main()
