"""Shared synthetic city used by the tests of every added city.

Set PERMITS_CITY before importing: one process works on one city.
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from contextlib import redirect_stdout
from ftplib import error_perm
from pathlib import Path
from unittest.mock import patch

import shapefile
from pyproj import CRS, Transformer

import build_boundary_snapshot as boundary
import refresh_cadastre as cadastre
from build_registry_snapshot import write_sharded_snapshot
from city_profiles import CATALOGUE_PATH, CITY
from test_parcel_catalogue_api import PDO_FIXTURE, PHP, ROOT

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
        x, y = forward.transform(CITY.bounds[0] + .5 + (number % 40) * .001, CITY.bounds[1] + .5 + (number // 40) * .001)
        writer.poly([[[x, y], [x, y + 30], [x + 30, y + 30], [x + 30, y], [x, y]]])
        text = dict.fromkeys(TEXT_FIELDS, '') | {'cadnum': f'{CITY.ekatte}.618.{number}', 'ekatte': CITY.ekatte, 'ekattefn': CITY.label_bg,
            'purpcode': '1', 'purptype': 'Урбанизирана', 'usecode': '1000', 'usetype': 'Ниско застрояване', 'propcode': '5', 'proptype': 'Частна'}
        writer.record(AREA=900, PERIM=120, cadimm=number, cadreg=618, **text)
    writer.close()
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as archive:
        for suffix in ('.shp', '.shx', '.dbf'):
            archive.write(str(stem) + suffix, 'поземлени имоти/Имоти (Polygon)' + suffix)
        archive.writestr('поземлени имоти/Имоти (Polygon).cpg', 'utf-8')
        archive.writestr('поземлени имоти/Имоти (Polygon).prj', PRJ)


def prepare_site(root: Path, snapshot: dict) -> dict:
    """Build a complete private city tree beside unmodified production PHP."""
    work, private = root / 'work', root / 'private' / 'cities' / CITY.key
    archives = work / 'archives'
    archives.mkdir(parents=True)
    private.mkdir(parents=True)
    path = archives / f'{CITY.source_key(0)}.zip'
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
    write_sharded_snapshot(snapshot, private)
    source = (ROOT / 'public/api.php').read_text(encoding='utf-8')
    source, replaced = re.subn(r'\$pdo = new PDO\(\$dsn,.*?\n    \]\);', '$pdo = new FixturePDO();', source, count=1, flags=re.S)
    assert replaced == 1
    (root / 'api.php').write_text(source, encoding='utf-8')
    for name in ('city.php', 'boundary-data.php', 'parcel-catalogue.php', 'people-access.php', 'company-register.php', 'city-businesses.php', 'planning-data.php', 'news.php', 'development-data.php', 'project-scale.php', 'document-facts.php'):
        shutil.copyfile(ROOT / 'public' / name, root / name)
    (root / 'fixture.php').write_text(PDO_FIXTURE, encoding='utf-8')
    (root / 'private' / 'config.php').write_text("<?php return ['host'=>'fixture','database'=>'fixture','port'=>3306,'username'=>'fixture','password'=>'fixture'];", encoding='utf-8')
    return {'snapshot': snapshot, 'manifest': manifest}


def request(root: Path, **params) -> dict:
    runner = "require $argv[1].'/fixture.php'; $_GET=json_decode($argv[2],true,32,JSON_THROW_ON_ERROR); include $argv[1].'/api.php';"
    result = subprocess.run([PHP, '-r', runner, str(root), json.dumps({'city': CITY.key} | params)], capture_output=True, text=True, check=True)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        raise AssertionError(result.stdout + result.stderr) from None


def viewport(root: Path, **params) -> dict:
    west, south, east, north = CITY.bounds
    return request(root, action='viewport', north=north, south=south, east=east, west=west, zoom=12, **params)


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


def publish_twice(case, build_again) -> None:
    """First and repeated publication write only inside the city's directory."""
    import deploy_boundary_ftps, deploy_cadastre_ftps, deploy_registry_ftps
    server = MemoryFtp()
    for name in ('city.php', 'api.php', 'boundary-data.php', 'parcel-catalogue.php', 'people-access.php', 'company-register.php', 'city-businesses.php', 'planning-data.php'):
        server.files['/htdocs/' + name] = (ROOT / 'public' / name).read_bytes()

    def run(module, *arguments):
        with patch.object(module, 'FTP_TLS', lambda **_: server), patch('sys.argv', ['deploy', *map(str, arguments)]), \
                patch.dict(os.environ, FTP_HOST='h', FTP_USER='u', FTP_PASSWORD='p'), redirect_stdout(io.StringIO()):
            module.main()

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        prepare_site(root, build_again(None))
        private = root / 'private/cities' / CITY.key
        for turn in ('first', 'second'):
            states = {name: root / f'{turn}-{name}.json' for name in ('cadastre', 'boundary', 'registry')}
            run(deploy_cadastre_ftps, 'fetch', '--output', states['cadastre'])
            run(deploy_boundary_ftps, 'fetch', '--output', states['boundary'])
            run(deploy_registry_ftps, 'fetch', '--output', states['registry'])
            previous = json.loads(states['registry'].read_text())
            case.assertEqual(previous.get('version'), None if turn == 'first' else 1)
            output = private if turn == 'first' else root / 'second'
            if turn == 'second':
                snapshot = build_again(previous)
                write_sharded_snapshot(snapshot, output)
                case.assertEqual(len(snapshot['documents']), len(previous['documents']))
            else:
                run(deploy_cadastre_ftps, 'publish', '--input', private, '--previous', states['cadastre'])
                run(deploy_boundary_ftps, 'publish', '--input', root / 'work/boundaries', '--previous', states['boundary'])
            run(deploy_registry_ftps, 'publish', '--input', output, '--previous', states['registry'])
    written = [name for name in server.files if name.startswith('/htdocs/private/') and not name.endswith('.htaccess')]
    case.assertTrue(all(name.startswith(f'/htdocs/private/cities/{CITY.key}/') for name in written))
    for name in ('registry', 'cadastre', 'boundaries'):
        case.assertIn(f'/htdocs/private/cities/{CITY.key}/{name}-active.json', written)
