"""The planning records through the real API: plot, map filter, list and metadata."""
import os

os.environ['PERMITS_CITY'] = 'burgas'

import shutil
import tempfile
import unittest
from pathlib import Path

import burgas_registers
import planning_registers as planning
from city_test_support import PHP, prepare_site, request, viewport

FIRST, SECOND, THIRD = '07079.618.1', '07079.618.2', '07079.618.3'


def plan(number, status, year, plot):
    return {'Id': number, 'Name': f'САГ{number}-ГР00-1/21.12.{year} г. - {status}', 'RegionTerrain': f'Витоша: м. Пример, кв. 1, Идентификатор KKKP {plot}', 'Status': status,
            'Attachments': 'Скица – предложение&esoft.portal/A B/SKICA.pdf'}


@unittest.skipUnless(PHP, 'PHP executable required')
class PlanningApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temporary.name)
        snapshot, _ = burgas_registers.build(burgas_registers.load(burgas_registers.SAVED), None)
        prepare_site(cls.root, snapshot)
        cls.private = cls.root / 'private/cities/burgas'
        cls.before = request(cls.root, action='meta')['planning']
        cls.plot_before = request(cls.root, action='plot', id=FIRST)
        records = {code: [] for code in planning.REGISTERS}
        records['plans'] = planning.plan_records([plan(3, 'Заявление за издаване на виза за проектиране', 2026, FIRST), plan(2, 'Заявление за разрешаване изработването на ПУП', 2019, SECOND)])
        records['expropriation'] = planning.expropriation_records([{'CadNumber': plot, 'Area': 100, 'Obj': 'ЗА УЛИЦА', 'GroupType': 'За улица', 'Typology': 'Улица', 'RegionName': 'ВИТОША', 'RegPlan': 'м. Пример'} for plot in (SECOND, THIRD)])
        files = planning.build(records, {'b': [('№ П-1/01.02.2024', 'h+/=', [FIRST])]}, '2026-12-28T10:00:00Z')
        pointer = files.pop('planning-active.json')
        folder = cls.private / 'planning-snapshots' / __import__('json').loads(pointer)['snapshot_id']
        folder.mkdir(parents=True)
        for name, payload in files.items():
            (folder / name).write_bytes(payload)
        (cls.private / 'planning-active.json').write_bytes(pointer)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_a_city_without_these_registers_keeps_working(self):
        self.assertEqual(self.before, {'available': False, 'registers': [], 'groups': []})
        self.assertIsNone(self.plot_before['planning'])

    def test_plot_records_and_official_links(self):
        plot = request(self.root, action='plot', id=FIRST)
        self.assertEqual([(row['option'], row['date']) for row in plot['planning']], [('plan-visa', '2026-12-21')])
        self.assertEqual(plot['planning'][0]['files'][0]['url'], 'https://nag.sofia.bg/SearchDevelopmentPlans/ViewAttachment?filename=esoft.portal%2FA%20B%2FSKICA.pdf')
        self.assertEqual(plot['document_links'], {'b:п-1/01.02.2024': 'https://nag.sofia.bg/RegisterInfo/Info?url=h%2B%2F%3D'})
        self.assertEqual({row['option'] for row in request(self.root, action='plot', id=SECOND)['planning']}, {'plan-request', 'limit-expropriation'})

    def test_map_filter(self):
        total = viewport(self.root)['total']
        count = lambda **params: viewport(self.root, **params)['total']
        self.assertEqual(count(planning='plan-visa'), 1)
        self.assertEqual(count(planning='plan-visa,plan-request'), 2)
        self.assertEqual(count(planning='plan-visa,plan-request', planning_since='2024'), 1)
        self.assertEqual(count(planning='plan-visa,plan-request', planning_without='limit-expropriation'), 1)
        self.assertEqual(count(planning_without='limit-expropriation'), total - 2)
        for wrong in ('plan-unknown', 'PLAN', 'plan-visa;'):
            self.assertIn('error', viewport(self.root, planning=wrong))

    def test_list(self):
        rows = request(self.root, action='planning', register='plans')
        self.assertEqual((rows['total'], rows['items'][0]['option'], rows['districts']), (2, 'plan-visa', [{'name': 'Витоша', 'count': 2}]))
        self.assertIsNotNone(rows['items'][0]['plots'][0]['lat'])
        self.assertEqual(request(self.root, action='planning', planning='plan-request')['total'], 1)
        self.assertEqual(request(self.root, action='planning', q=f'пример {FIRST}')['total'], 1)
        self.assertEqual(request(self.root, action='planning', planning_since='2024')['total'], 1)
        self.assertIn('error', request(self.root, action='planning', register='expropriation'))

    def test_a_damaged_file_is_refused(self):
        path = next(self.private.glob('planning-snapshots/*/index.txt.gz'))
        saved = path.read_bytes()
        try:
            path.write_bytes(saved[:-1] + b'x')
            self.assertIn('error', viewport(self.root, planning='plan-visa'))
        finally:
            path.write_bytes(saved)


if __name__ == '__main__':
    unittest.main()
