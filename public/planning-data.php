<?php
declare(strict_types=1);

require_once __DIR__ . '/city.php';

// Planning registers of one city: plans, applications, orders and restrictions.
// Reads one immutable private snapshot; it never writes and never guesses a plot.
const PLANNING_HOST = 'https://nag.sofia.bg';
// Other cities have no page per record in a register, only pages of their own site.
const PLANNING_SITES = ['burgas' => 'https://www.burgas.bg/', 'pleven' => 'https://pleven.bg/'];
const PLANNING_MAX_BYTES = 9500000;
const PLANNING_MAX_TEXT = 48 * 1024 * 1024;
const PLANNING_PAGES = ['plans' => '/SearchDevelopmentPlans/Info?id=', 'orders' => '/RegisterUrbanPlanningOrders/Info?url=', 'change' => '/RegisterInfo/Info?url=',
    'reports' => '/RegisterChiefArchitectReports/Info?url=', 'control' => '/RegisterConstructionControlOrders/Info?url='];
const PLANNING_DOCUMENT_PAGES = ['b' => '/RegisterInfo/Info?url=', 'c' => '/RegisterInfo/Info?url=', 'v' => '/RegisterVisasOfProection/Info?url='];

function planning_snapshot(): ?array {
    static $snapshot = false;
    if ($snapshot !== false) return $snapshot;
    $active = city_private_path('planning-active.json');
    if (!is_file($active)) return $snapshot = null;
    $pointer = bounded_registry_json($active, 1024);
    if (($pointer['version'] ?? null) !== 1 || !preg_match('/^[a-f0-9]{32}$/D', $pointer['snapshot_id'] ?? '') || !preg_match('/^[a-f0-9]{64}$/D', $pointer['manifest_sha256'] ?? '')) throw new RuntimeException('Planning pointer is invalid.');
    $directory = city_private_path('planning-snapshots/' . $pointer['snapshot_id']);
    $manifest = bounded_registry_json($directory . '/manifest.json', 512 * 1024, null, $pointer['manifest_sha256']);
    if (($manifest['version'] ?? null) !== 1 || ($manifest['snapshot_id'] ?? null) !== $pointer['snapshot_id'] || !is_array($manifest['files'] ?? null)) throw new RuntimeException('Planning manifest is invalid.');
    return $snapshot = $manifest + ['directory' => $directory];
}

function planning_text(array $snapshot, string $name): string {
    $evidence = $snapshot['files'][$name] ?? null; $path = $snapshot['directory'] . '/' . $name;
    if ($evidence === null || !is_file($path) || is_link($path) || filesize($path) !== $evidence['bytes'] || $evidence['bytes'] > PLANNING_MAX_BYTES) throw new RuntimeException('Planning file is unavailable.');
    $packed = file_get_contents($path);
    if ($packed === false || !hash_equals($evidence['sha256'], hash('sha256', $packed))) throw new RuntimeException('Planning file failed its check.');
    $text = gzdecode($packed, PLANNING_MAX_TEXT);
    if ($text === false) throw new RuntimeException('Planning file cannot be read.');
    return $text;
}

function planning_options(array $snapshot): array {
    $options = [];
    foreach ($snapshot['groups'] as $group) foreach ($group['options'] as $option) $options[$option['key']] = $option['bit'];
    return $options;
}

function planning_keys(string $param): array {
    $keys = array_values(array_unique(array_filter(explode(',', optional_filter_string($param, 400) ?? ''), 'strlen')));
    foreach ($keys as $key) if (!preg_match('/^[a-z]{2,20}-[a-z]{2,20}$/D', $key)) throw new InvalidArgumentException('Invalid planning filter.');
    return $keys;
}

function planning_since(): int {
    $since = optional_filter_string('planning_since', 4);
    if ($since !== null && !preg_match('/^(?:19|20)[0-9]{2}$/D', $since)) throw new InvalidArgumentException('Invalid planning year.');
    return (int)$since;
}

function planning_params(): array {
    return ['with' => planning_keys('planning'), 'without' => planning_keys('planning_without'), 'since' => planning_since()];
}

function planning_active(array $filter): bool {
    return ($filter['planning']['with'] ?? []) !== [] || ($filter['planning']['without'] ?? []) !== [];
}

/** Keep plots with any wanted record, and none of the unwanted ones. */
function planning_filter_ids(array $ids, array $filter): array {
    if (!planning_active($filter) || $ids === []) return $ids;
    $snapshot = planning_snapshot();
    if ($snapshot === null) throw new FilterUnavailableException('The planning registers are not published for this city.');
    $options = planning_options($snapshot); $masks = ['with' => 0, 'without' => 0];
    foreach ($masks as $side => $_) foreach ($filter['planning'][$side] as $key) {
        if (!isset($options[$key])) throw new InvalidArgumentException('Unknown planning filter.');
        $masks[$side] |= $options[$key];
    }
    $since = $filter['planning']['since']; $found = []; $line = strtok(planning_text($snapshot, 'index.txt.gz'), "\n");
    for (; $line !== false; $line = strtok("\n")) {
        [$id, $mask, $years] = explode("\t", $line);
        if (!isset($ids[$id])) continue;
        $mask = (int)$mask;
        if (($mask & $masks['without']) !== 0) { unset($ids[$id]); continue; }
        if (($mask & $masks['with']) === 0) continue;
        if ($since === 0) { $found[$id] = true; continue; }
        // Years follow the set bits, lowest first; 0 means no stated date.
        $years = explode(',', $years); $position = 0;
        for ($bit = 1; $bit <= $mask; $bit <<= 1) {
            if (($mask & $bit) === 0) continue;
            if (($masks['with'] & $bit) !== 0 && (int)$years[$position] >= $since) { $found[$id] = true; break; }
            $position++;
        }
    }
    return $masks['with'] === 0 ? $ids : array_intersect_key($ids, $found);
}

function planning_url(array $row): ?string {
    if (!isset($row['u'])) return null;
    if (city_is_default()) return PLANNING_HOST . PLANNING_PAGES[$row['r']] . rawurlencode($row['u']);
    return PLANNING_SITES[city_profile()['key']] . str_replace('%2F', '/', rawurlencode($row['u']));
}

function planning_record(array $row): array {
    $files = [];
    foreach ($row['f'] ?? [] as [$label, $path]) {
        $value = substr($path, 1);
        $files[] = ['label' => $label, 'url' => PLANNING_HOST . ($path[0] === 'v' ? '/SearchDevelopmentPlans/ViewAttachment?filename=' : '/ServerFiles/DownloadDocumentFile?url=') . rawurlencode($value)];
    }
    return ['register' => $row['r'], 'option' => $row['k'], 'type' => $row['t'], 'number' => $row['n'] ?? null, 'date' => $row['d'] ?? null, 'effective_at' => $row['e'] ?? null,
        'text' => $row['x'] ?? null, 'purpose' => $row['y'] ?? null, 'companies' => $row['b'] ?? null, 'issuer' => $row['i'] ?? null, 'district' => $row['s'] ?? null, 'place' => $row['p'] ?? null,
        'area_m2' => $row['a'] ?? null, 'contested' => $row['c'] ?? false, 'plot_count' => $row['m'] ?? 1, 'files' => $files,
        'url' => planning_url($row)];
}

/** Every planning record of one plot, and the official page of its documents. */
function planning_plot(string $id): array {
    $snapshot = planning_snapshot();
    if ($snapshot === null) return ['planning' => null, 'document_links' => new stdClass()];
    $name = sprintf('plots-%03d.json.gz', crc32($id) % 256);
    $entry = isset($snapshot['files'][$name]) ? (json_decode(planning_text($snapshot, $name), true, 16, JSON_THROW_ON_ERROR)[$id] ?? []) : [];
    $links = [];
    foreach ($entry['l'] ?? [] as $key => $address) $links[$key] = PLANNING_HOST . PLANNING_DOCUMENT_PAGES[$key[0]] . rawurlencode($address);
    return ['planning' => array_map('planning_record', $entry['r'] ?? []), 'document_links' => (object)$links];
}

function planning_metadata(): array {
    $snapshot = planning_snapshot();
    if ($snapshot === null) return ['available' => false, 'registers' => [], 'groups' => []];
    return ['available' => true, 'generated_at' => $snapshot['generated_at'], 'groups' => $snapshot['groups'],
        'registers' => array_map(static function (array $row): array { $row['listed'] = $row['lists'] !== []; unset($row['lists']); return $row; }, $snapshot['registers'])];
}

/** One register as a list, newest first, with the plots that are on the map. */
function planning_list(): array {
    $snapshot = planning_snapshot();
    if ($snapshot === null) throw new FilterUnavailableException('The planning registers are not published for this city.');
    $register = optional_filter_string('register', 20) ?? 'plans'; $lists = null;
    foreach ($snapshot['registers'] as $row) if ($row['code'] === $register && $row['lists'] !== []) $lists = $row['lists'];
    if ($lists === null) throw new InvalidArgumentException('Unknown planning register.');
    $wanted = planning_keys('planning'); $since = planning_since(); $district = optional_filter_string('district', 60);
    $terms = array_values(array_filter(explode(' ', cadastre_fold_text(optional_filter_string('q', 120) ?? '')), 'strlen'));
    $offset = (int)number_param_or('offset', 0, 0, 100000); $limit = (int)number_param_or('limit', 12, 1, 50);
    $total = 0; $items = []; $districts = []; $options = [];
    foreach ($lists as $name) {
        for ($line = strtok(planning_text($snapshot, $name), "\n"); $line !== false; $line = strtok("\n")) {
            $row = json_decode($line, true, 8, JSON_THROW_ON_ERROR);
            if ($since > 0 && (int)substr($row['d'] ?? '0', 0, 4) < $since) continue;
            if ($terms !== []) {
                $text = cadastre_fold_text(implode(' ', [$row['n'] ?? '', $row['t'], $row['x'] ?? '', $row['b'] ?? '', $row['p'] ?? '', $row['s'] ?? '', implode(' ', $row['ids'])]));
                foreach ($terms as $term) if (strpos($text, $term) === false) continue 2;
            }
            $area = $row['s'] ?? '';
            if ($wanted === [] || in_array($row['k'], $wanted, true)) $districts[$area] = ($districts[$area] ?? 0) + 1;
            if ($district !== null && $area !== $district) continue;
            $options[$row['k']] = ($options[$row['k']] ?? 0) + 1;
            if ($wanted !== [] && !in_array($row['k'], $wanted, true)) continue;
            if ($total >= $offset && count($items) < $limit) $items[] = $row;
            $total++;
        }
    }
    unset($districts['']); ksort($districts);
    require_once __DIR__ . '/boundary-data.php';
    $catalogue = load_parcel_catalogue_snapshot(); $points = [];
    foreach ($items as $row) foreach ($row['ids'] as $id) $points[$id] = null;
    if ($points !== [] && parcel_catalogue_available($catalogue)) foreach (parcel_catalogue_iterator($catalogue) as $entry) {
        if (array_key_exists($entry['cadastral_id'], $points) && $entry['lat'] !== null) $points[$entry['cadastral_id']] = ['lat' => $entry['lat'], 'lng' => $entry['lng']];
    }
    $registers = [];
    foreach ($snapshot['registers'] as $row) if ($row['lists'] !== []) $registers[] = ['code' => $row['code'], 'label_bg' => $row['label_bg'], 'label_en' => $row['label_en'], 'records' => $row['records']];
    return ['register' => $register, 'registers' => $registers, 'total' => $total, 'offset' => $offset, 'limit' => $limit, 'generated_at' => $snapshot['generated_at'],
        'options' => (object)$options, 'districts' => array_map(static function ($name, $count): array { return ['name' => (string)$name, 'count' => $count]; }, array_keys($districts), $districts),
        'items' => array_map(static function (array $row) use ($points): array {
            return planning_record($row) + ['plots' => array_map(static function (string $id) use ($points): array { return ['cadastral_id' => $id] + ($points[$id] ?? ['lat' => null, 'lng' => null]); }, $row['ids'])];
        }, $items)];
}

function number_param_or(string $key, float $default, float $min, float $max): float {
    return isset($_GET[$key]) ? number_param($key, $min, $max) : $default;
}
