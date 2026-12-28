"""Facts must be stated by the document, equal in PHP, and free of names."""
import json
import re
import shutil
import subprocess
import unittest

import generate_document_facts_php as generator
from document_facts import BITS, FIRST_BIT, document_facts

PHP = shutil.which("php")
PERMIT, VISA, CERTIFICATE = "building_permits", "projecting_visas", "exploitation_certificates"
# Real descriptions and the facts that a person reads in them.
SAMPLES = [
    (PERMIT, {"Обект": "Многофамилна жилищна сграда на 5 етажа с подземен паркинг"}, {"work-new", "building-block", "building-parking", "floors-2"}, {"floors": 5}),
    (PERMIT, {"СТРОЕЖ/ОБЕКТ": "МНОГОФАМИЛНА ЖИЛИЩНА СГРАДА С ПОДЗЕМЕН ГАРАЖ със ЗП 221,80 кв.м., РЗП 725,70 кв.м. и РЗП общо 1 360,00 кв.м."}, {"work-new", "building-block", "building-parking", "gross-2"}, {"gross_m2": 1360, "footprint_m2": 221.8}),
    (PERMIT, {"Обект": "Жилищна сграда високо застрояване, с преход в етажността (до 8 етажа)"}, {"work-new", "building-block", "floors-3"}, {"floors": 8}),
    (PERMIT, {"Обект": "Монтаж на фотоволтаична инсталация 50 kW за собствени нужди"}, {"work-network"}, {"power_kw": 50}),
    (PERMIT, {"Обект": "Преустройство на приемно-предавателна станция №1623"}, {"work-network"}, {}),
    (PERMIT, {"Обект": "Преустройство и промяна на предназначението на помещения в апартаменти № 4, № 5"}, {"work-conversion"}, {}),
    (PERMIT, {"Обект": "Външна стоманобетонна стълба към 2-етажна жилищна сграда"}, {"work-other"}, {}),
    (PERMIT, {"Обект": "ХОТЕЛ С ПОДЗЕМНИ ГАРАЖИ", "Категория на строежа": "ІІІ-та", "Влязло в сила на": "29.11.2026 г."}, {"work-new", "building-hotel", "building-parking", "category-3", "force-yes"}, {}),
    (CERTIFICATE, {"Обект": "„Еднофамилна жилищна сграда“ РЗП – 185,10 кв.м V-та (пета) категория"}, {"work-new", "building-house", "gross-1", "category-5"}, {"gross_m2": 185.1}),
    (CERTIFICATE, {"Обект": "„Жилищна сграда – Блок 10 (жилища – 30 бр., паркоместа - 30 бр)“"}, {"work-new", "building-block", "building-parking"}, {"homes": 30, "parking": 30}),
    (PERMIT, {"Възложител": "„Пример Строй“ ЕООД"}, {"client-company"}, {}),
    (PERMIT, {"Възложител": "Столична община, район Примерен"}, {"client-public"}, {}),
    (PERMIT, {"Възложител": "Име Фамилия"}, {"client-private"}, {}),
    (VISA, {"ОСНОВАНИЕ": "ЧЛ. 140, АЛ. 1 ОТ ЗУТ; ЧЛ. 134, АЛ. 6 ОТ ЗУТ"}, {"basis-plan", "basis-change"}, {}),
    (VISA, {"ОСНОВАНИЕ": "ЧЛ. 140, АЛ. 3 ОТ ЗУТ; ЧЛ. 41, АЛ. 2 ОТ ЗУТ"}, {"basis-auxiliary"}, {}),
    (VISA, {"ОСНОВАНИЕ": "ЧЛ. 50 ОТ ЗУТ"}, {"basis-temporary"}, {}),
    # Reported by the owner: an order changing a permit from 2015 is no new building.
    (PERMIT, {"Обект": "Допълване на РС №П-68/ 10.08.2015г. за обект „Жилищна сграда със сградно ВиК отклонение“, с „Преработка по време на строителство“"}, {"work-amendment", "building-block"}, {}),
    (PERMIT, {"Обект": "ДОПЪЛВАМ Разрешение за строеж № П-56/08.11.2018 г. за обект:\"Жилищна сграда"}, {"work-amendment", "building-block"}, {}),
    (CERTIFICATE, {"Обект": "Жилищна сграда-преработка по време на строителство"}, {"work-new", "building-block"}, {}),
    (CERTIFICATE, {"Обект": "Фризьорски и козметичен салон –пр-во на гараж в бл. 81"}, {"work-conversion"}, {}),
    (CERTIFICATE, {"Обект": "Фризьорски салон в бл. 51, вх. 3"}, {"work-other"}, {}),
    (PERMIT, {"Обект": "Пристройка и преустройство на съществуваща жилищна сграда"}, {"work-extension", "building-block"}, {}),
    (PERMIT, {}, set(), {}),
]


class DocumentFactTests(unittest.TestCase):
    def test_stated_facts(self):
        for code, raw, keys, numbers in SAMPLES:
            with self.subTest(raw=raw):
                found = document_facts(code, raw)
                self.assertEqual((set(found[0]), found[1]), (keys, numbers))

    def test_bits_are_unique_and_leave_earlier_versions_alone(self):
        self.assertEqual(len(set(BITS.values())), len(BITS))
        self.assertEqual(min(BITS.values()), 1 << FIRST_BIT)
        self.assertLess(max(BITS.values()), 1 << 53)  # Exact in a browser too.
        self.assertTrue(all(re.fullmatch(r"[a-z]{2,20}-[a-z0-9]{1,20}", key) for key in BITS))

    def test_generated_files_are_current(self):
        for path, content in generator.OUTPUTS.items():
            self.assertEqual(path.read_text(encoding="utf-8"), content(), "Run scripts/generate_document_facts_php.py")

    @unittest.skipUnless(PHP, "PHP executable required")
    def test_php_gives_the_same_facts(self):
        code = "function cadastre_fold_text($t){return mb_strtolower($t,'UTF-8');} require $argv[1]; $o=[]; foreach (json_decode($argv[2], true) as $d) $o[] = document_facts($d[0], $d[1]); echo json_encode($o);"
        rows = json.dumps([[code_, raw] for code_, raw, *_ in SAMPLES])
        result = json.loads(subprocess.run([PHP, "-r", code, str(generator.ROOT / "public/document-facts.php"), rows], capture_output=True, text=True, check=True).stdout)
        for found, (code_, raw, *_) in zip(result, SAMPLES):
            keys, numbers = document_facts(code_, raw)
            self.assertEqual((found["keys"], dict(found["numbers"] or {})), (keys, numbers))


if __name__ == "__main__":
    unittest.main()
