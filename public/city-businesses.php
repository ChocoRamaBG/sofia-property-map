<?php
declare(strict_types=1);

// Companies registered at the address of a plot, for the cities other than
// Sofia. The replies have the shape of business-data.php, which includes this file.
require_once __DIR__ . '/city.php';

const CITY_BUSINESS_MAX_BYTES = 2 * 1024 * 1024;

function city_business_file(string $path, int $limit, ?array $evidence = null): string {
    if (is_link($path) || !is_file($path) || filesize($path) > $limit) throw new RuntimeException('Company file is unavailable.');
    $payload = file_get_contents($path);
    if ($payload === false || ($evidence !== null && (strlen($payload) !== $evidence['bytes'] || !hash_equals($evidence['sha256'], hash('sha256', $payload))))) throw new RuntimeException('Company file failed its check.');
    return $payload;
}

function city_business_snapshot(array $profile): array {
    $pointer = json_decode(city_business_file(city_private_path('addresses-active.json'), 1024), true, 4, JSON_THROW_ON_ERROR);
    if (($pointer['version'] ?? null) !== 1 || !preg_match('/^[a-f0-9]{32}$/D', $pointer['snapshot_id'] ?? '')) throw new RuntimeException('Company pointer is invalid.');
    $directory = city_private_path('addresses-snapshots/' . $pointer['snapshot_id']);
    $raw = city_business_file($directory . '/manifest.json', 256 * 1024);
    if (!hash_equals((string)($pointer['manifest_sha256'] ?? ''), hash('sha256', $raw))) throw new RuntimeException('Company manifest failed its check.');
    $manifest = json_decode($raw, true, 8, JSON_THROW_ON_ERROR);
    if ($manifest['city'] !== $profile['key'] || $manifest['snapshot_id'] !== $pointer['snapshot_id']) throw new RuntimeException('Company manifest is invalid.');
    return [$directory, $manifest];
}

/** The company layer of the map and its search by name or number. */
function city_business_map(array $profile, string $action): array {
    $view = $action === 'viewport' ? business_view() : null;
    $query = business_query($action === 'viewport');
    [$directory, $manifest] = city_business_snapshot($profile);
    if (!isset($manifest['files']['map.json.gz'])) throw new RuntimeException('The company map has not been published.');
    $places = json_decode((string)gzdecode(city_business_file($directory . '/map.json.gz', CITY_BUSINESS_MAX_BYTES, $manifest['files']['map.json.gz']), 16 * 1024 * 1024), true, 6, JSON_THROW_ON_ERROR);
    $folded = business_fold($query); $locations = []; $counts = []; $names = []; $results = []; $total = 0;
    foreach ($places as $id => $place) {
        $locations[$id] = ['lat' => $place['lat'], 'lng' => $place['lng'], 'address_only' => false];
        foreach ($place['companies'] as [$uic, $name]) {
            if ($query !== '' && strpos(business_fold($name), $folded) === false && strpos($uic, $folded) === false) continue;
            $counts[$id] = ($counts[$id] ?? 0) + 1; $names[$id] ??= $name; $total++;
            if ($action === 'search' && count($results) < 40) $results[] = ['uic' => $uic, 'name' => $name, 'registered_address' => $place['address'], 'cadastral_id' => $id, 'lat' => $place['lat'], 'lng' => $place['lng']];
        }
    }
    $reply = ['available' => true, 'status' => 'available', 'snapshot_id' => $manifest['snapshot_id'], 'generated_at' => $manifest['generated_at'],
        'coverage' => ['generated_at' => $manifest['generated_at'], 'counts' => ['city_candidates' => $manifest['counts']['companies in the city'], 'located_companies' => $manifest['counts']['linked companies']]]];
    return $reply + ($action === 'search' ? ['results' => $results, 'total' => $total, 'truncated' => $total > count($results), 'limit' => 40]
        : business_places($locations, $counts, $names, $view, BUSINESS_LOCATION_METHOD));
}

function city_business_reply(): array {
    if (!in_array($_SERVER['REQUEST_METHOD'] ?? 'GET', ['GET', 'HEAD'], true)) throw new InvalidArgumentException('Read-only endpoint.');
    $profile = city_profile();
    $action = $_GET['action'] ?? null;
    if (in_array($action, ['viewport', 'search'], true)) return city_business_map($profile, $action);
    if ($action !== 'plot') throw new InvalidArgumentException('Unknown business action.');
    $id = $_GET['id'] ?? null;
    if (!city_parcel_id_valid($id)) throw new InvalidArgumentException('Invalid cadastral identifier.');
    $page = [];
    foreach (['offset' => [0, 0, 100000], 'limit' => [20, 1, 50]] as $name => [$default, $minimum, $maximum]) {
        $value = $_GET[$name] ?? (string)$default;
        if (!is_string($value) || !preg_match('/^[0-9]{1,6}$/D', $value) || (int)$value < $minimum || (int)$value > $maximum) throw new InvalidArgumentException('Invalid pagination.');
        $page[$name] = (int)$value;
    }
    [$directory, $manifest] = city_business_snapshot($profile);
    // The number of plot files is part of the published layout.
    $shards = count(array_filter(array_keys($manifest['files']), static fn($name) => strncmp((string)$name, 'plots-', 6) === 0));
    $name = sprintf('plots-%03d.json.gz', ord(hash('sha256', $id, true)[0]) % $shards);
    $rows = json_decode((string)gzdecode(city_business_file($directory . '/' . $name, CITY_BUSINESS_MAX_BYTES, $manifest['files'][$name]), 16 * 1024 * 1024), true, 6, JSON_THROW_ON_ERROR)[$id] ?? [];
    $companies = array_map(static fn($row) => $row + ['status' => 'not_verified', 'match_method' => 'cadastre_address', 'source_url' => 'https://portal.registryagency.bg/CR/Reports/ActiveConditionTabResult?uic=' . $row['uic']], array_slice($rows, $page['offset'], $page['limit']));
    return ['available' => true, 'status' => 'available', 'snapshot_id' => $manifest['snapshot_id'], 'cadastral_id' => $id, 'companies' => $companies, 'total' => count($rows)] + $page
        + ['has_more' => $page['offset'] + $page['limit'] < count($rows), 'coverage' => ['generated_at' => $manifest['generated_at'], 'source' => ['commit' => $manifest['commit']]]];
}

function city_business_respond(): void {
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store, max-age=0');
    header('X-Content-Type-Options: nosniff');
    try { $reply = city_business_reply(); }
    catch (InvalidArgumentException $error) { http_response_code(400); $reply = ['available' => false, 'status' => 'invalid_request', 'error' => $error->getMessage()]; }
    catch (Throwable $error) { error_log('City companies unavailable: ' . $error->getMessage()); http_response_code(503); $reply = ['available' => false, 'status' => 'unavailable', 'error' => 'Business address data is temporarily unavailable.']; }
    if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'HEAD') echo json_encode($reply, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR);
}
