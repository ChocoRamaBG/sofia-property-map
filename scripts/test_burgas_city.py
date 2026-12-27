"""Burgas end to end: official-format ZIP -> snapshots -> registers -> PHP API.

Run in its own process: the pipeline works on one city per process.
"""
from __future__ import annotations

import os

os.environ['PERMITS_CITY'] = 'burgas'

import io
import json
import re
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from datetime import date
from ftplib import error_perm
from pathlib import Path
from unittest.mock import patch

import shapefile
from pyproj import CRS, Transformer

import build_boundary_snapshot as boundary
import burgas_registers as registers
import refresh_cadastre as cadastre
from build_registry_snapshot import write_sharded_snapshot
from city_profiles import CATALOGUE_PATH
from test_parcel_catalogue_api import PDO_FIXTURE, PHP, ROOT

STAMP = '2026-12-27T10:00:00+00:00'
PRJ = 'PROJCS["BGS2005",GEOGCS["GCS_GRS_1980",DATUM["D_GRS_1980",SPHEROID["GRS_1980",6378137.0,298.257222101]],PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]],PROJECTION["Lambert_Conformal_Conic"],PARAMETER["False_Easting",500000.0],PARAMETER["False_Northing",4725824.3591],PARAMETER["Central_Meridian",25.5],PARAMETER["Standard_Parallel_1",42.0],PARAMETER["Standard_Parallel_2",43.3333333333333],PARAMETER["Latitude_Of_Origin",42.6678756833333],UNIT["Meter",1.0]]'
TEXT_FIELDS = ['cadnum', 'cattype', 'ekatte', 'ekattefn', 'immaddr', 'oldident', 'parcel', 'place', 'propcode', 'proptype', 'purpcode', 'purptype', 'quarname', 'quarter', 'regname', 'strename', 'strnum', 'usecode', 'usetype', 'validate']


def official_zip(path: Path, count: int = 1100) -> None:
    folder = path.parent / 'shape'
    folder.mkdir(parents=True)
    stem = folder / 'parcels'
    forward = Transformer.from_crs(CRS.from_epsg(4326), CRS.from_epsg(7801), always_xy=True)
    writer = shapefile.Writer(str(stem), shapeType=shapefile.POLYGON, encoding='utf-8')
    for name in ('AREA', 'PERIM'):
        writer.field(name, 'N', 15, 6)
    for name in ('cadimm', 'cadreg'):
        writer.field(name, 'N', 19, 0)
    for name in TEXT_FIELDS:
        writer.field(name, 'C', 254)
    for number in range(1, count + 1):
        x, y = forward.transform(27.40 + (number % 40) * .001, 42.48 + (number // 40) * .001)
        writer.poly([[[x, y], [x, y + 30], [x + 30, y + 30], [x + 30, y], [x, y]]])
        text = dict.fromkeys(TEXT_FIELDS, '') | {'cadnum': f'07079.618.{number}', 'ekatte': '07079', 'ekattefn': 'гр. Бургас',
            'purpcode': '1', 'purptype': 'Урбанизирана', 'usecode': '1000', 'usetype': 'Ниско застрояване', 'propcode': '5', 'proptype': 'Частна'}
        writer.record(AREA=900, PERIM=120, cadimm=number, cadreg=618, **text)
    writer.close()
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as archive:
        for suffix in ('.shp', '.shx', '.dbf'):
            archive.write(str(stem) + suffix, 'поземлени имоти/Имоти (Polygon)' + suffix)
        archive.writestr('поземлени имоти/Имоти (Polygon).cpg', 'utf-8')
        archive.writestr('поземлени имоти/Имоти (Polygon).prj', PRJ)


def captured_registers() -> dict:
    top = ['РЕГИСТЪР НА ИЗДАДЕНИ РАЗРЕШЕНИЯ ЗА СТРОЕЖ ЗА 2026г. ДЦАУ ПРИМОРИЕ', '', '', '', '', '', '', '']
    head = ['Разрешение за строеж', '', '', 'Издадено от /ДЦАУ/', 'Наименование на строежа', 'Местонахождение на строежа, административен адрес', 'Възложител', 'Категория на строежа по ЗУТ']
    sub = ['№', 'дата', 'влязло в сила на', '', '', '', '', '']
    permits = [top, head, sub,
               ['№П-1', '02.12.2026г.', '20.12.2026г.', 'Приморие', '„ЖИЛИЩНА СГРАДА“', 'ПИ с идентификатор 07079.618.1 по КК на гр. Бургас', 'С. Димитрова и И. Димитров', 'V'],
               ['№П-2', '2026/05/05', '', 'Приморие', 'Кабел НН', 'ПИ 07079.618.2, 07079.618.3.', '„БУРГОССТРОЙ“ ЕООД', 'VI'],
               ['№П-3', '03.05.2026', '', 'Приморие', 'Преустройство на обект 07079.618.4.1.2', 'УПИ I, кв. 1', '', 'V'],
               ['219', '', '', '', '', '', '', '']]
    permits += [[f'№П-{n}', '05.01.2020г.', '', 'Приморие', 'Ограда', 'УПИ I', '', 'VI'] for n in range(10, 1010)]
    certificates = [['№ по ред', 'Наименование на строежа', 'Местонахождение', '№/Дата на издаване'],
                    ['1', 'Жилищна сграда', 'ПИ с идентификатор 07079.618.5 по КК', '1/05.01.2026г.']]
    certificates += [[str(n), 'Склад', 'УПИ II', f'{n}/06.01.2010г.'] for n in range(2, 1002)]
    files = [('building_permits', 'Регистър РС Приморие', permits), ('exploitation_certificates', 'Регистър на обектите, въведени в експлоатация 2026г.', certificates)]
    return {'version': 1, 'status': 'complete', 'captured_at': STAMP, 'organisation': registers.BURGAS_ORGANISATION, 'expected_files': 2,
            'files': [{'source_code': code, 'year': 2026, 'resource': 'x', 'name': name, 'rows': rows} for code, name, rows in files]}


def prepare_site(root: Path) -> dict:
    """Build a complete private Burgas tree beside unmodified production PHP."""
    work, private = root / 'work', root / 'private' / 'cities' / 'burgas'
    archives = work / 'archives'
    archives.mkdir(parents=True)
    private.mkdir(parents=True)
    path = archives / 'burgas-district-00.zip'
    official_zip(path)
    shutil.rmtree(archives / 'shape')
    catalogue, _ = cadastre.load_catalogue(CATALOGUE_PATH)
    evidence = {'version': 1, 'source_url': cadastre.official_download_url(catalogue['sources'][0]['download_path']), 'zip_bytes': path.stat().st_size,
                'zip_sha256': cadastre.file_digest(path), 'captured_at': '2026-12-27T10:00:00Z', 'published_at': None}
    path.with_suffix('.download.json').write_bytes(cadastre.json_bytes(evidence))
    cadastre.create_snapshot(CATALOGUE_PATH, archives, private, True, 1)
    cadastre.validate_publish_tree(private)
    manifest = boundary.build(CATALOGUE_PATH, archives, work / 'boundaries')
    target = private / 'boundary-snapshots' / manifest['snapshot_id']
    shutil.copytree(work / 'boundaries', target)
    shutil.copyfile(target / 'manifest.json', private / 'boundaries-active.json')
    snapshot, stats = registers.build(captured_registers(), None)
    write_sharded_snapshot(snapshot, private)
    source = (ROOT / 'public/api.php').read_text(encoding='utf-8')
    source, replaced = re.subn(r'\$pdo = new PDO\(\$dsn,.*?\n    \]\);', '$pdo = new FixturePDO();', source, count=1, flags=re.S)
    assert replaced == 1
    (root / 'api.php').write_text(source, encoding='utf-8')
    for name in ('city.php', 'boundary-data.php', 'parcel-catalogue.php', 'development-data.php'):
        shutil.copyfile(ROOT / 'public' / name, root / name)
    (root / 'fixture.php').write_text(PDO_FIXTURE, encoding='utf-8')
    (root / 'private' / 'config.php').write_text("<?php return ['host'=>'fixture','database'=>'fixture','port'=>3306,'username'=>'fixture','password'=>'fixture'];", encoding='utf-8')
    return {'snapshot': snapshot, 'stats': stats, 'manifest': manifest}


class MemoryFtp:
    """The few FTP operations publishers use, on a dictionary."""
    def __init__(self):
        self.files, self.dirs, self.here = {'/htdocs/private/.htaccess': b'Require all denied\n'}, {'/', '/htdocs/private'}, '/'
    def __enter__(self): return self
    def __exit__(self, *_): return False
    def connect(self, *_): pass
    def login(self, *_): pass
    def prot_p(self): pass
    def pwd(self): return self.here
    def cwd(self, path):
        if path not in self.dirs: raise error_perm('550 No such directory')
        self.here = path
    def mkd(self, path):
        if path in self.dirs: raise error_perm('550 Exists')
        self.dirs.add(path)
    def nlst(self, path):
        names = {x[len(path) + 1:].split('/')[0] for x in [*self.files, *self.dirs] if x.startswith(path + '/')}
        if not names: raise error_perm('550 No files found')
        return sorted(names)
    def storbinary(self, command, handle): self.files[command[5:]] = handle.read()
    def retrbinary(self, command, append):
        if command[5:] not in self.files: raise error_perm('550 No such file')
        append(self.files[command[5:]])
    def rename(self, old, new): self.files[new] = self.files.pop(old)
    def delete(self, path): del self.files[path]


class FirstPublicationTests(unittest.TestCase):
    def test_first_and_second_publication_stay_in_the_city_directory(self):
        import deploy_boundary_ftps, deploy_cadastre_ftps, deploy_registry_ftps
        server = MemoryFtp()
        for name in ('city.php', 'api.php', 'boundary-data.php', 'parcel-catalogue.php'):
            server.files['/htdocs/' + name] = (ROOT / 'public' / name).read_bytes()
        def run(module, *arguments):
            with patch.object(module, 'FTP_TLS', lambda **_: server), patch('sys.argv', ['deploy', *map(str, arguments)]), \
                    patch.dict(os.environ, FTP_HOST='h', FTP_USER='u', FTP_PASSWORD='p'), redirect_stdout(io.StringIO()):
                module.main()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prepare_site(root)
            private = root / 'private/cities/burgas'
            for turn in ('first', 'second'):
                states = {name: root / f'{turn}-{name}.json' for name in ('cadastre', 'boundary', 'registry')}
                run(deploy_cadastre_ftps, 'fetch', '--output', states['cadastre'])
                run(deploy_boundary_ftps, 'fetch', '--output', states['boundary'])
                run(deploy_registry_ftps, 'fetch', '--output', states['registry'])
                previous = json.loads(states['registry'].read_text())
                self.assertEqual(previous.get('version'), None if turn == 'first' else 1)
                output = private if turn == 'first' else root / 'second'
                if turn == 'second':
                    snapshot, _ = registers.build(captured_registers(), previous)
                    write_sharded_snapshot(snapshot, output)
                    self.assertEqual(len(snapshot['documents']), len(previous['documents']))
                else:
                    run(deploy_cadastre_ftps, 'publish', '--input', private, '--previous', states['cadastre'])
                    run(deploy_boundary_ftps, 'publish', '--input', root / 'work/boundaries', '--previous', states['boundary'])
                run(deploy_registry_ftps, 'publish', '--input', output, '--previous', states['registry'])
        written = [name for name in server.files if name.startswith('/htdocs/private/') and not name.endswith('.htaccess')]
        self.assertTrue(all(name.startswith('/htdocs/private/cities/burgas/') for name in written))
        for name in ('registry', 'cadastre', 'boundaries'):
            self.assertIn(f'/htdocs/private/cities/burgas/{name}-active.json', written)


class BurgasRegisterTests(unittest.TestCase):
    def test_only_complete_parcel_identifiers_link(self):
        found = registers.PARCEL_ID.findall('07079.1.2. 07079.1.3.4 07079.1.5, 07079.1.60.7.8 107079.1.9')
        self.assertEqual(found, ['07079.1.2', '07079.1.5'])

    def test_dates_stay_unknown_when_ambiguous_or_in_the_future(self):
        latest = date(2026, 12, 27)
        self.assertEqual(registers.stated_date('11.01.24г.', latest), '2024-01-11')
        self.assertEqual(registers.stated_date('2026/01/05', latest), '2026-01-05')
        self.assertEqual(registers.stated_date('282/19.12. 2011 г.', latest), '2011-12-19')
        self.assertEqual(registers.spreadsheet_date('42478', 2016), '18.04.2016')
        self.assertEqual(registers.spreadsheet_date('42478', 2019), '42478')
        for text in ('', '.', '31.02.2024', '01.01.2099', '01.01.2024 и 02.01.2024'):
            self.assertIsNone(registers.stated_date(text, latest), text)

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
            saved = registers.load(path)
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
        cls.prepared = prepare_site(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def request(self, **params):
        runner = "require $argv[1].'/fixture.php'; $_GET=json_decode($argv[2],true,32,JSON_THROW_ON_ERROR); include $argv[1].'/api.php';"
        result = subprocess.run([PHP, '-r', runner, str(self.root), json.dumps({'city': 'burgas'} | params)], capture_output=True, text=True, check=True)
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError:
            self.fail(result.stdout + result.stderr)

    def viewport(self, **params):
        return self.request(action='viewport', north=43, south=42, east=28, west=27, zoom=12, **params)

    def test_counts_and_sources(self):
        meta = self.request(action='meta')
        self.assertEqual(meta['counts']['plots'], 1100, meta)
        self.assertEqual(meta['parcel_catalogue']['scope'], 'burgas_07079_land_parcels')
        self.assertEqual(meta['counts']['plots_by_source']['building_permits'], 3)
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

    def test_plot_details_have_register_evidence_without_person_names(self):
        plot = self.request(action='plot', id='07079.618.1')
        self.assertEqual(plot['cadastre']['area_m2'], 900)
        self.assertEqual(plot['plot']['catalogue_status'], 'current')
        fields = plot['sources'][0]['documents'][0]['raw_fields']
        self.assertEqual(fields['Възложител'], registers.WITHHELD)
        self.assertEqual(plot['sources'][0]['documents'][0]['issued_at'], '2026-12-02')

    def test_boundaries_and_search(self):
        shape = self.request(action='boundaries', north=42.482, south=42.479, east=27.403, west=27.399, zoom=17)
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
