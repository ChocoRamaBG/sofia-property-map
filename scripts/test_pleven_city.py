"""Pleven end to end, including its Excel layout and link rules."""
from __future__ import annotations

import os

os.environ['PERMITS_CITY'] = 'pleven'

import copy
import io
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook

import pleven_registers as registers
from city_registers import PARCEL_ID, load, pack
from city_test_support import PHP, prepare_site, publish_twice, request, viewport

STAMP = '2026-12-27T10:00:00+00:00'
PERMIT_HEAD = ['№', 'дата на разрешението за строеж', 'Обект Наименование', 'Местонахождение']
CERTIFICATE_HEAD = ['№', 'дата на Удостоверение', ' Строеж-наименование, височина, етажност, РЗП', 'Местонахождение']


def captured_registers() -> dict:
    files = []
    for code, head in (('building_permits', PERMIT_HEAD), ('exploitation_certificates', CERTIFICATE_HEAD)):
        for year in range(2020, 2027):
            sheets = []
            for quarter, name in enumerate(registers.QUARTERS):
                rows = [[f'Регистър за {year} г., Община Плевен', '', '', ''], head]
                rows += [[str(1000 + quarter * 100 + n), f'0{n % 9 + 1}.0{quarter * 2 + 1}.{year}г.', 'Плътна ограда', f'гр. Плевен, кв.{n}, УПИ I'] for n in range(1, 101)]
                sheets.append({'name': name, 'rows': rows})
            files.append({'source_code': code, 'year': year, 'url': f'https://pleven.bg/{year}.xlsx', 'modified': '2026-12-21' if year == 2026 else f'{year + 1}-01-05', 'sheets': sheets})
    permits, certificates = files[6]['sheets'][3]['rows'], files[13]['sheets'][3]['rows']
    permits += [['388', '27.11.2026г.', 'Еднофамилна жилищна сграда', 'гр. Плевен, м-т "Стража", ПИ 56722.618.1'],
                ['389', '27.12.2026г.', 'Жилищна сграда', 'гр. Плевен, ПИ 56722.618.2'],
                ['390', '20.11.2026г.', 'Жилищна сграда', 'идент.56722.618.3'],
                ['391', '20.11.2026г.', 'Преустройство на 56722.618.4.1.7', 'гр. Плевен, кв.7, УПИ XXV-618.5'],
                ['', '', '', '']]
    certificates += [['109', '26.11.2026г.', 'Жилищна сграда', 'ПИ 56722.618.3']]
    return {'version': 1, 'status': 'complete', 'captured_at': STAMP, 'expected_files': 14, 'files': files}


def snapshot(previous=None):
    return registers.build(captured_registers(), previous)[0]


class PlevenRegisterTests(unittest.TestCase):
    def page(self, years, extra=''):
        return ''.join(f'<a href="uploads/posts/x/{y}.xlsx">Удостоверения за въвеждане в {"екплоатация" if y == 2026 else "експлоатация"} {y}г._.xlsx</a>' for y in years) + extra

    def test_links_need_every_year_and_known_titles(self):
        links = registers.yearly_links(self.page(range(2020, 2027)), 'exploitation_certificates')
        self.assertEqual(sorted(links), list(range(2020, 2027)))
        self.assertTrue(links[2026].startswith('https://pleven.bg/uploads/'))
        with self.assertRaises(ValueError):
            registers.yearly_links(self.page([2020, 2021, 2023, 2024, 2025, 2026]), 'exploitation_certificates')
        with self.assertRaises(ValueError):
            registers.yearly_links(self.page(range(2020, 2027), '<a href="uploads/z.xlsx">Нещо друго</a>'), 'exploitation_certificates')
        with self.assertRaises(ValueError):
            registers.fetch('https://example.com/a.xlsx', 10)

    def test_workbook_cells_become_text(self):
        book = Workbook()
        book.active.title = 'Първо тримесечие'
        book.active.append([1.0, datetime(2026, 1, 6), ' Сграда\n ', None])
        stream = io.BytesIO()
        book.save(stream)
        self.assertEqual(registers.read_workbook(stream.getvalue())[0]['rows'][0], ['1', '06.01.2026', 'Сграда', ''])

    def test_only_complete_identifiers_link(self):
        self.assertEqual(PARCEL_ID.findall('ид.56722.1.2. УПИ I-1.3 56722.1.4.5 156722.1.6 1.56722.1.7'), ['56722.1.2'])
        rows = {row['raw_fields']['№']: row for row in snapshot()['documents'] if row['raw_fields'].get('№') in ('388', '389', '390', '391') and row['raw_fields']['Регистър за година'] == '2026'}
        self.assertEqual([rows[n]['cadastral_ids'] for n in ('388', '390', '391')], [['56722.618.1'], ['56722.618.3'], []])
        self.assertEqual(rows['388']['issued_at'], '2026-11-27')
        self.assertNotIn('issued_at', rows['389'])  # Later than the file itself.

    def test_changed_layout_or_missing_quarter_stops(self):
        for change in (lambda file: file['sheets'][0]['rows'][1].__setitem__(3, 'Нова колона'), lambda file: file['sheets'].pop(1), lambda file: file['sheets'][0]['rows'][5].append('друго')):
            captured = captured_registers()
            file = copy.deepcopy(captured['files'][0])
            captured['files'][0] = file
            file['sheets'][0]['rows'][1] = list(PERMIT_HEAD)
            change(file)
            with self.assertRaises(ValueError):
                registers.build(captured, None)

    def test_saved_capture_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary:
            pack(captured_registers(), Path(temporary) / 'a.json.gz')
            self.assertEqual(load(Path(temporary) / 'a.json.gz'), captured_registers())

    def test_publication(self):
        publish_twice(self, snapshot)


@unittest.skipUnless(PHP, 'PHP executable required')
class PlevenApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='pleven-city-')
        cls.root = Path(cls.temporary.name)
        prepare_site(cls.root, snapshot())

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_city_counts_and_newest_permit(self):
        meta = request(self.root, action='meta')
        self.assertEqual(meta['counts']['plots'], 1100, meta)
        self.assertEqual(meta['parcel_catalogue']['scope'], 'pleven_56722_land_parcels')
        self.assertEqual(meta['filter_options']['document_date_ranges']['building_permits']['date_max'], '2026-11-27')

    def test_permit_without_act_16(self):
        self.assertEqual(viewport(self.root, record_types='building_permits')['total'], 3)
        self.assertEqual(viewport(self.root, record_types='building_permits', exclude_types='exploitation_certificates')['total'], 2)

    def test_other_cities_are_not_visible(self):
        self.assertIn('error', request(self.root, action='plot', id='07079.618.1'))
        self.assertIn('error', request(self.root, action='meta', city='burgas'))


if __name__ == '__main__':
    unittest.main()
