"""Burgas end to end: official-format ZIP -> snapshots -> registers -> PHP API.

Run in its own process: the pipeline works on one city per process.
"""
from __future__ import annotations

import os

os.environ['PERMITS_CITY'] = 'burgas'

import json
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path

import burgas_registers as registers
import city_registers
from city_test_support import PHP, ROOT, prepare_site, publish_twice, request, viewport

STAMP = '2026-12-27T10:00:00+00:00'


def captured_registers() -> dict:
    top = ['РЕГИСТЪР НА ИЗДАДЕНИ РАЗРЕШЕНИЯ ЗА СТРОЕЖ ЗА 2026г. ДЦАУ ПРИМОРИЕ', '', '', '', '', '', '', '']
    head = ['Разрешение за строеж', '', '', 'Издадено от /ДЦАУ/', 'Наименование на строежа', 'Местонахождение на строежа, административен адрес', 'Възложител', 'Категория на строежа по ЗУТ']
    sub = ['№', 'дата', 'влязло в сила на', '', '', '', '', '']
    permits = [top, head, sub,
               ['№П-1', '02.12.2026г.', '20.12.2026г.', 'Приморие', '„ЖИЛИЩНА СГРАДА“', 'ПИ с идентификатор 07079.618.1 по КК на гр. Бургас', 'С. Димитрова и И. Димитров', 'V'],
               ['№П-2', '2026/05/05', '', 'Приморие', 'Кабел НН', 'ПИ 07079.618.2, 07079.618.3.', '„БУРГОССТРОЙ“ ЕООД', 'VI'],
               ['№П-3', '03.05.2026', '', 'Приморие', 'Преустройство на обект 07079.618.4.1.2', 'УПИ I, кв. 1', '', 'V'],
               ['№П-4', '05.05.2015г.', '', 'Приморие', 'Жилищна сграда', 'ПИ 07079.618.5', '', 'V'],
               ['219', '', '', '', '', '', '', '']]
    permits += [[f'№П-{n}', '05.01.2020г.', '', 'Приморие', 'Ограда', 'УПИ I', '', 'VI'] for n in range(10, 1010)]
    certificates = [['№ по ред', 'Наименование на строежа', 'Местонахождение', '№/Дата на издаване'],
                    ['1', 'Жилищна сграда', 'ПИ с идентификатор 07079.618.5 по КК', '1/05.01.2026г.']]
    certificates += [[str(n), 'Склад', 'УПИ II', f'{n}/06.01.2010г.'] for n in range(2, 1002)]
    files = [('building_permits', 'Регистър РС Приморие', permits), ('exploitation_certificates', 'Регистър на обектите, въведени в експлоатация 2026г.', certificates)]
    return {'version': 1, 'status': 'complete', 'captured_at': STAMP, 'organisation': registers.BURGAS_ORGANISATION, 'expected_files': 2,
            'files': [{'source_code': code, 'year': 2026, 'resource': 'x', 'name': name, 'rows': rows} for code, name, rows in files]}


class FirstPublicationTests(unittest.TestCase):
    def test_first_and_second_publication_stay_in_the_city_directory(self):
        publish_twice(self, lambda previous: registers.build(captured_registers(), previous)[0])


class BurgasRegisterTests(unittest.TestCase):
    def test_only_complete_parcel_identifiers_link(self):
        found = registers.BURGAS_PARCEL_ID.findall('07079.1.2. 07079.1.3.4 07079.1.5, 07079.1.60.7.8 107079.1.9')
        self.assertEqual(found, ['07079.1.2', '07079.1.5'])

    def test_dates_stay_unknown_when_ambiguous_or_in_the_future(self):
        latest = date(2026, 12, 27)
        self.assertEqual(city_registers.stated_date('11.01.24г.', latest), '2024-01-11')
        self.assertEqual(city_registers.stated_date('2026/01/05', latest), '2026-01-05')
        self.assertEqual(city_registers.stated_date('282/19.12. 2011 г.', latest), '2011-12-19')
        self.assertEqual(city_registers.spreadsheet_date('42478', 2016), '18.04.2016')
        self.assertEqual(city_registers.spreadsheet_date('42478', 2019), '42478')
        for text in ('', '.', '31.02.2024', '01.01.2099', '01.01.2024 и 02.01.2024'):
            self.assertIsNone(city_registers.stated_date(text, latest), text)

    def test_person_names_are_withheld_and_organisations_kept(self):
        for name in ('Хр. Стоянов и Н. Стоянова', 'Иван Петров', 'Кр. Желязкова', 'ЕТ „Иван Петров“'):
            self.assertEqual(registers.public_applicant(name), registers.WITHHELD)
        self.assertEqual(registers.public_applicant('1. "Електроразпределение Юг" ЕАД 2. Община Бургас'), '"Електроразпределение Юг" ЕАД; Община Бургас')
        self.assertNotIn('Димитров', registers.public_applicant('"ГОЛДЪН ДЮНС" ЕООД, Л. Димитров'))

    def test_unknown_layout_stops(self):
        for heading in (['№', 'дата', 'Нова колона'], ['№', 'дата', 'Строеж']):
            with self.assertRaises(ValueError):
                registers.layout([heading, ['1', '2', '3']], 'building_permits')

    def test_untitled_and_extra_columns(self):
        resource = next(iter(registers.UNTITLED_LAYOUTS))
        rows = [['', '№', 'дата', 'влязло в сила на', '', '', '', ''], ['1', 'И-1', '05.01.2024год.', '', 'Изгрев', 'Сграда', 'УПИ', 'пета']]
        self.assertEqual(registers.layout(rows, 'building_permits', resource)[0][5], 'Обект')
        with self.assertRaises(ValueError):
            registers.layout(rows, 'building_permits')
        head = ['№', 'Дата', 'Влязло в сила на', 'Издадено от /ДЦАУ/', 'Наименование на строежа', 'Местонахождение на строежа, административен адрес /', 'Възложител', 'Категория на строежа по ЗУТ', 'ЗП /кв.м./', 'РЗП /кв.м./', 'Платени такси', '', 'Забележка']
        fields, _ = registers.layout([head], 'building_permits')
        self.assertEqual([fields.get(i) for i in (8, 9, 10, 11, 12)], ['ЗП, кв.м', 'РЗП, кв.м', None, None, 'Забележка'])

    def test_saved_capture_never_contains_person_names(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'data' / 'saved.json.gz'
            registers.save(captured_registers(), path)
            saved = city_registers.load(path)
            text = json.dumps(saved, ensure_ascii=False)
            self.assertNotIn('Димитров', text)
            self.assertIn('БУРГОССТРОЙ', text)
            again, _ = registers.build(saved, None)
            direct, _ = registers.build(captured_registers(), None)
            self.assertEqual({row['document_hash'] for row in again['documents']}, {row['document_hash'] for row in direct['documents']})
            with self.assertRaises(ValueError):
                registers.check_complete(saved)  # One year only is a gap.

    def test_missing_year_stops(self):
        rows = [{'name': f'Регистър на издадените разрешителни за строеж за {year}г.'} for year in range(2016, 2027) if year != 2020]
        with self.assertRaises(ValueError):
            registers.yearly(rows, registers.PERMIT_DATASET, 2016, False)


@unittest.skipUnless(PHP, 'PHP executable required')
class BurgasApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='burgas-city-')
        cls.root = Path(cls.temporary.name)
        cls.prepared = prepare_site(cls.root, registers.build(captured_registers(), None)[0])

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def request(self, **params):
        return request(self.root, **params)

    def viewport(self, **params):
        return viewport(self.root, **params)

    def test_counts_and_sources(self):
        meta = self.request(action='meta')
        self.assertEqual(meta['counts']['plots'], 1100, meta)
        self.assertEqual(meta['parcel_catalogue']['scope'], 'burgas_07079_land_parcels')
        self.assertEqual(meta['counts']['plots_by_source']['building_permits'], 4)
        self.assertEqual(meta['counts']['plots_with_exploitation_certificate'], 1)
        self.assertEqual({row['code'] for row in meta['imports']}, {'building_permits', 'exploitation_certificates'})
        self.assertEqual(meta['filter_options']['document_date_ranges']['building_permits']['date_max'], '2026-12-02')
        self.assertEqual([row['label_bg'] for row in meta['filter_options']['cadastre']['districts']], ['гр. Бургас'])

    def test_recent_housing_permit_filter(self):
        self.assertEqual(self.viewport()['total'], 1100)
        recent = dict(record_types='building_permits', permits_date_from='2026-05-01')
        self.assertEqual(self.viewport(**recent)['total'], 3)
        self.assertEqual(self.viewport(**recent, description_tag='housing')['total'], 1)
        self.assertEqual(self.viewport(record_types='building_permits', permits_date_from='2026-11-02')['total'], 1)
        self.assertEqual(self.viewport(record_types='projecting_visas')['total'], 0)
        self.assertEqual(self.viewport(cadastre_districts='burgas-district-00')['total'], 1100)

    def test_only_whole_buildings(self):
        permits = dict(record_types='building_permits')
        self.assertEqual({scale['key']: scale['document_count'] > 0 for scale in self.request(action='meta')['filter_options']['project_scales']}, {'whole': True, 'large': True})
        self.assertEqual(self.viewport(**permits)['total'], 4)
        for scale in ('whole', 'large'):
            self.assertEqual(self.viewport(**permits, scale=scale)['total'], 2)  # Not the cable or the refit.
            self.assertEqual(self.request(action='development', type='building_permits', scale=scale)['totals']['documents'], 2)
        self.assertIn('error', self.viewport(**permits, scale='huge'))

    def test_stated_document_facts(self):
        options = self.request(action='meta')['filter_options']
        self.assertEqual({row['code'] for row in options['registers']}, {'building_permits', 'exploitation_certificates'})
        counts = {option['key']: option['document_count'] for group in options['fact_groups'] for option in group['options']}
        self.assertGreater(counts['work-new'], 0)
        permits = dict(record_types='building_permits')
        total = self.viewport(**permits)['total']
        kinds = [self.viewport(**permits, facts=key)['total'] for key in counts if key.startswith('work-')]
        self.assertGreater(max(kinds), 0)
        self.assertLess(max(kinds), total)
        self.assertLessEqual(self.viewport(**permits, facts='work-new,work-network')['total'], total)
        self.assertEqual(self.viewport(**permits, facts='basis-plan')['total'], 0)  # Permits state no visa basis.
        found = self.request(action='development', type='building_permits', facts='work-new')['items']
        self.assertTrue(found and all('work-new' in item['facts']['keys'] for item in found))
        for wrong in ('work-unknown', 'Work', 'work-new;'):
            self.assertIn('error', self.viewport(**permits, facts=wrong))

    def test_earlier_snapshots_without_project_size_stay_readable(self):
        import build_registry_snapshot as builder
        from unittest.mock import patch
        from registry_facets import build_filter_facets
        with tempfile.TemporaryDirectory(prefix='burgas-v1-') as temporary, patch.object(builder, 'build_filter_facets', lambda documents: build_filter_facets(documents, 1)):
            root = Path(temporary)
            prepare_site(root, registers.build(captured_registers(), None)[0])
            permits = dict(record_types='building_permits')
            self.assertEqual(viewport(root, **permits, description_tag='housing')['total'], 2)
            self.assertEqual(request(root, action='meta')['filter_options']['project_scales'], [])
            self.assertIn('error', viewport(root, **permits, scale='large'))

    def test_permit_without_another_document_type(self):
        permits = dict(record_types='building_permits')
        self.assertEqual(self.viewport(**permits)['total'], 4)
        self.assertEqual(self.viewport(**permits, exclude_types='exploitation_certificates')['total'], 3)
        self.assertEqual(self.viewport(**permits, exclude_types='exploitation_certificates,projecting_visas')['total'], 3)
        self.assertEqual(self.viewport(exclude_types='exploitation_certificates')['total'], 1099)
        self.assertEqual(self.request(action='search', q='07079.618.5', **permits)['total'], 1)
        self.assertEqual(self.request(action='search', q='07079.618.5', **permits, exclude_types='exploitation_certificates')['total'], 0)
        area = dict(north=42.51, south=42.499, east=27.51, west=27.499, zoom=17)
        shown = {row['id'] for row in self.request(action='boundaries', **area, exclude_types='exploitation_certificates')['features']}
        self.assertNotIn('07079.618.5', shown)
        self.assertIn('07079.618.1', shown)
        for wrong in ('building_permits', 'no_records', 'other'):
            self.assertIn('error', self.viewport(**permits, exclude_types=wrong))

    def test_only_companies_are_named_in_documents(self):
        code = "function cadastre_fold_text($t){return mb_strtolower($t);} require $argv[1]; echo json_encode(array_map(fn($v)=>array_column(development_supervisors(['надзор'=>$v]),'value'), json_decode($argv[2],true)), JSON_UNESCAPED_UNICODE);"
        values = ['"БУЛ КОНТРОЛ\' ЕООД', '"БОНЕД КОНСУЛТИНГ" ЕООД', 'Иван Петров', '']
        result = subprocess.run([PHP, '-r', code, str(ROOT / 'public/development-data.php'), json.dumps(values)], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), [['„БУЛ КОНТРОЛ“ ЕООД'], ['„БОНЕД КОНСУЛТИНГ“ ЕООД'], [], []])
        code = "function cadastre_fold_text($t){return mb_strtolower($t);} require $argv[1]; echo json_encode(array_map(fn($v)=>development_private_clients(['възложител'=>$v]), json_decode($argv[2],true)));"
        values = ['ПРИМЕР БИЛД ЕООД, ИМЕ ПЪРВО, ИМЕ ВТОРО, ИМЕ ПРЕЗИМЕ ФАМИЛИЯ - ДРУГА', 'Име Първо и Име Второ', 'Столична община, "ПРИМЕР ДВЕ" ООД',
                  'Етажна собственост', registers.WITHHELD, 'ИМЕ ПЪРВО; ИМЕ ПЪРВО', '1. Име Първо 2005']
        result = subprocess.run([PHP, '-r', code, str(ROOT / 'public/development-data.php'), json.dumps(values)], capture_output=True, text=True, check=True)
        self.assertEqual([(row['count'], row['withheld']) for row in json.loads(result.stdout)], [(3, False), (2, False), (0, False), (0, False), (0, True), (1, False), (1, False)])
        documents = [row for source in self.request(action='plot', id='07079.618.5')['sources'] for row in source['documents']]
        self.assertTrue(all(set(row['private_clients']) == {'count', 'withheld', 'stored'} for row in documents))
        self.assertTrue(documents and all(isinstance(row['companies'], list) for row in documents))

    def test_chosen_plots_have_shapes_at_any_zoom(self):
        chosen = self.request(action='plots', ids='07079.618.5,07079.618.900,07079.1.1')
        self.assertEqual(sorted(row['id'] for row in chosen['features']), ['07079.618.5', '07079.618.900'])
        self.assertEqual(chosen['unlocated_ids'], ['07079.1.1'])
        self.assertTrue(chosen['complete'])
        self.assertTrue(all(row['properties']['area_m2'] and row['properties']['lat'] for row in chosen['features']))
        for wrong in ('', 'x', '07079.618.5,07079.618.5', ','.join(f'07079.618.{n}' for n in range(1, 22))):
            self.assertIn('error', self.request(action='plots', ids=wrong))

    def test_plot_details_have_register_evidence_without_person_names(self):
        plot = self.request(action='plot', id='07079.618.1')
        self.assertEqual(plot['cadastre']['area_m2'], 900)
        self.assertEqual(plot['plot']['catalogue_status'], 'current')
        fields = plot['sources'][0]['documents'][0]['raw_fields']
        self.assertEqual(fields['Възложител'], registers.WITHHELD)
        self.assertEqual(plot['sources'][0]['documents'][0]['issued_at'], '2026-12-02')

    def test_stored_names_need_the_password(self):
        import gzip
        found = {}
        for file in captured_registers()['files']:
            registers.documents(file, STAMP, registers.Counter(), found)
        self.assertEqual(list(found.values()), [['С. Димитрова и И. Димитров']])
        stored, access = self.root / 'private/cities/burgas/people-names.json.gz', self.root / 'private/people-access.php'
        stored.write_bytes(gzip.compress(json.dumps(found, ensure_ascii=False).encode()))
        access.write_text("<?php return ['password_hash' => '" + subprocess.run([PHP, '-r', "echo password_hash('x', PASSWORD_BCRYPT, ['cost' => 4]);"], capture_output=True, text=True, check=True).stdout + "'];")
        try:
            locked = self.request(action='plot', id='07079.618.1')
            self.assertNotIn('Димитров', json.dumps(locked, ensure_ascii=False))
            self.assertTrue(locked['sources'][0]['documents'][0]['private_clients']['stored'])
            self.assertFalse(self.request(action='search', q='Димитров').get('results'))
            code = "require $argv[1].'/people-access.php'; $_COOKIE[PEOPLE_COOKIE]=people_token(time()+600, people_hash()); require $argv[1].'/fixture.php'; $_GET=['city'=>'burgas','action'=>'plot','id'=>'07079.618.1']; include $argv[1].'/api.php';"
            document = json.loads(subprocess.run([PHP, '-r', code, str(self.root)], capture_output=True, text=True, check=True).stdout)['sources'][0]['documents'][0]
            self.assertEqual((document['private_clients']['names'], document['raw_fields']['Възложител']), (['С. Димитрова и И. Димитров'], 'С. Димитрова и И. Димитров'))
        finally:
            stored.unlink(); access.unlink()

    def test_boundaries_and_search(self):
        shape = self.request(action='boundaries', north=42.502, south=42.499, east=27.503, west=27.499, zoom=17)
        self.assertEqual(shape['status'], 'available', shape)
        self.assertGreater(shape['geometry_count'], 0)
        self.assertEqual(self.request(action='search', q='БУРГОССТРОЙ')['total'], 2)

    def test_activity_feed(self):
        feed = self.request(action='development', type='building_permits', date_from='2026-05-01')
        self.assertEqual(feed['totals']['documents'], 2, feed.get('error'))
        self.assertEqual(feed['items'][0]['issued_at'], '2026-12-02')
        self.assertIn('07079.618.1', feed['items'][0]['address'])

    def test_cities_do_not_mix(self):
        self.assertIn('error', self.request(action='plot', id='68134.100.1'))
        self.assertEqual(self.request(action='search', q='68134.100.1')['total'], 0)
        self.assertIn('error', self.request(action='meta', city='../sofia'))
        self.assertIn('error', self.viewport(cadastre_districts='sofia-district-00'))

    def test_unpublished_city_reports_no_data_instead_of_sofia_rows(self):
        active = self.root / 'private/cities/burgas/registry-active.json'
        hidden = active.with_suffix('.hidden')
        active.rename(hidden)
        try:
            self.assertIn('not been published', self.request(action='meta')['error'])
        finally:
            hidden.rename(active)


if __name__ == '__main__':
    unittest.main()
