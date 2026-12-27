#!/usr/bin/env python3
"""Exercise the production PHP API against a prepared Burgas data tree.

No hosting, credentials or database are used. Reports counts, time and memory
so a snapshot that would not fit the host is noticed before publication.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from test_parcel_catalogue_api import PDO_FIXTURE, PHP, ROOT

MEMORY = '128M'


def assemble(root: Path, cadastre: Path, boundaries: Path, registry: Path) -> None:
    private = root / 'private/cities/burgas'
    shutil.copytree(cadastre, private)
    manifest = json.loads((boundaries / 'manifest.json').read_text(encoding='utf-8'))
    shutil.copytree(boundaries, private / 'boundary-snapshots' / manifest['snapshot_id'])
    shutil.copyfile(boundaries / 'manifest.json', private / 'boundaries-active.json')
    shutil.copytree(registry / 'registry-snapshots', private / 'registry-snapshots')
    shutil.copyfile(registry / 'registry-active.json', private / 'registry-active.json')
    for path in (ROOT / 'public').glob('*.php'):
        shutil.copyfile(path, root / path.name)
    source = (root / 'api.php').read_text(encoding='utf-8')
    source, replaced = re.subn(r'\$pdo = new PDO\(\$dsn,.*?\n    \]\);', "require_once __DIR__ . '/fixture.php'; $pdo = new FixturePDO();", source, count=1, flags=re.S)
    if replaced != 1:
        raise ValueError('The API connection could not be replaced for the check')
    (root / 'api.php').write_text(source, encoding='utf-8')
    (root / 'fixture.php').write_text(PDO_FIXTURE, encoding='utf-8')
    (root / 'private/config.php').write_text("<?php return ['host'=>'x','database'=>'x','port'=>3306,'username'=>'x','password'=>'x'];", encoding='utf-8')


def request(root: Path, **params) -> dict:
    runner = "register_shutdown_function(function(){fwrite(STDERR,'PEAK='.memory_get_peak_usage(true));}); $_GET=json_decode($argv[2],true); include $argv[1].'/api.php';"
    started = time.monotonic()
    result = subprocess.run([PHP, '-d', f'memory_limit={MEMORY}', '-r', runner, str(root), json.dumps({'city': 'burgas'} | params)], capture_output=True, text=True)
    elapsed = time.monotonic() - started
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError:
        raise ValueError(f'{params}: {result.stdout[-400:]} {result.stderr[-400:]}') from None
    if 'error' in value:
        raise ValueError(f"{params}: {value['error']} {result.stderr[-400:]}")
    peak = int(re.search(r'PEAK=(\d+)', result.stderr)[1]) / 1048576
    print(f"{params.get('action'):<12} {elapsed:5.2f}s {peak:6.1f} MiB {len(result.stdout) // 1024:>6} KiB  { {k: v for k, v in params.items() if k != 'action'} }")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('cadastre', 'boundaries', 'registry'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--keep', type=Path, help='Write the assembled tree here')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='burgas-check-') as temporary:
        root = args.keep or Path(temporary)
        root.mkdir(parents=True, exist_ok=True)
        assemble(root, args.cadastre, args.boundaries, args.registry)
        meta = request(root, action='meta')
        counts = meta['counts']
        print(json.dumps({'counts': counts, 'dates': meta['filter_options']['document_date_ranges'], 'offices': meta['filter_options']['districts'], 'boundaries': meta['boundaries'].get('parcel_count')}, ensure_ascii=False))
        if counts['plots'] < 40000 or not counts['plots_by_source']['building_permits'] or not counts['plots_with_exploitation_certificate']:
            raise ValueError('Burgas counts are implausibly low')
        latest = meta['filter_options']['document_date_ranges']['building_permits']['date_max']
        city = dict(action='viewport', north=42.72, south=42.38, east=27.65, west=27.25, zoom=12)
        total = request(root, **city)['total']
        since = f'{int(latest[:4]) - 1}{latest[4:]}' if latest[5:] != '02-29' else f'{int(latest[:4]) - 1}-02-28'
        recent = request(root, **city, record_types='building_permits', permits_date_from=since)['total']
        housing = request(root, **city, record_types='building_permits', permits_date_from=since, description_tag='housing')['total']
        print(f'Plots {total}; permits since {since}: {recent}; housing: {housing}')
        if not 0 < housing <= recent < total:
            raise ValueError('The new-permit filter does not narrow the map')
        feed = request(root, action='development', type='building_permits', date_from=since)
        print(json.dumps({'newest': feed['items'][:3], 'totals': feed['totals']}, ensure_ascii=False)[:3500])
        shape = request(root, action='boundaries', north=42.4985, south=42.4945, east=27.4755, west=27.4695, zoom=17)
        if shape['status'] != 'available' or not shape['geometry_count']:
            raise ValueError(f"Central Burgas has no boundaries: {shape['status']} {shape['reason']}")
        request(root, action='search', q='жилищна сграда')
        request(root, action='plot', id=feed['items'][0]['cadastral_ids'][0])


if __name__ == '__main__':
    main()
