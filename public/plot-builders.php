<?php
declare(strict_types=1);

// Who builds on the plots of up to twelve cadastral regions: companies and
// public bodies only. Made by scripts/plot_builders.py for the map labels.
require_once __DIR__ . '/city.php';

function builders_file(string $path, int $limit, ?array $evidence = null): string {
    if (is_link($path) || !is_file($path) || filesize($path) > $limit) throw new RuntimeException('Builder file is unavailable.');
    $payload = file_get_contents($path);
    if ($payload === false || ($evidence !== null && (strlen($payload) !== $evidence['bytes'] || !hash_equals($evidence['sha256'], hash('sha256', $payload))))) throw new RuntimeException('Builder file failed its check.');
    return $payload;
}

function builders_reply(): array {
    if (!in_array($_SERVER['REQUEST_METHOD'] ?? 'GET', ['GET', 'HEAD'], true)) throw new InvalidArgumentException('Read-only endpoint.');
    $profile = city_profile();
    $regions = is_string($_GET['regions'] ?? null) ? array_unique(explode(',', $_GET['regions'])) : [];
    if ($regions === [] || count($regions) > 12) throw new InvalidArgumentException('Give one to twelve regions.');
    foreach ($regions as $region) if (!city_parcel_id_valid($region . '.1')) throw new InvalidArgumentException('Invalid region.');
    $pointer = json_decode(builders_file(city_private_path('builders-active.json'), 1024), true, 4, JSON_THROW_ON_ERROR);
    if (($pointer['version'] ?? null) !== 1 || !preg_match('/^[a-f0-9]{32}$/D', $pointer['snapshot_id'] ?? '')) throw new RuntimeException('Builder pointer is invalid.');
    $directory = city_private_path('builders-snapshots/' . $pointer['snapshot_id']);
    $raw = builders_file($directory . '/manifest.json', 65536);
    if (!hash_equals((string)($pointer['manifest_sha256'] ?? ''), hash('sha256', $raw))) throw new RuntimeException('Builder manifest failed its check.');
    $manifest = json_decode($raw, true, 8, JSON_THROW_ON_ERROR);
    if ($manifest['city'] !== $profile['key']) throw new RuntimeException('Builder manifest is invalid.');
    $shards = []; $plots = [];
    foreach ($regions as $region) {
        $name = sprintf('names-%03d.json.gz', ord(hash('sha256', $region, true)[0]) % count($manifest['files']));
        $shards[$name] ??= json_decode((string)gzdecode(builders_file($directory . '/' . $name, 2 * 1024 * 1024, $manifest['files'][$name]), 16 * 1024 * 1024), true, 6, JSON_THROW_ON_ERROR);
        $plots += $shards[$name][$region] ?? [];
    }
    return ['status' => 'available', 'generated_at' => $manifest['generated_at'], 'plots' => (object)$plots];
}

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store, max-age=0');
header('X-Content-Type-Options: nosniff');
try { $reply = builders_reply(); }
catch (InvalidArgumentException $error) { http_response_code(400); $reply = ['status' => 'invalid_request', 'error' => $error->getMessage()]; }
catch (Throwable $error) { error_log('Plot builders unavailable: ' . $error->getMessage()); http_response_code(503); $reply = ['status' => 'unavailable']; }
if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'HEAD') echo json_encode($reply, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR);
