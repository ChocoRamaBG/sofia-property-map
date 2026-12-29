<?php
declare(strict_types=1);

// "What's new": what the latest updates added, for one city. Read-only. The
// files are written by the publishers after a verified publication.
require_once __DIR__ . '/city.php';

const NEWS_KINDS = ['registry', 'planning', 'companies'];
const NEWS_MAX_BYTES = 524288;

function news_file(string $kind): ?array {
    $path = city_private_path('news-' . $kind . '.json');
    if (!file_exists($path)) return null;
    if (is_link($path) || !is_file($path) || filesize($path) > NEWS_MAX_BYTES) throw new RuntimeException('News file is unavailable.');
    $data = json_decode((string)file_get_contents($path), true, 12, JSON_THROW_ON_ERROR);
    if (($data['version'] ?? null) !== 1 || !is_string($data['checked_at'] ?? null) || !is_array($data['updates'] ?? null)) throw new RuntimeException('News file is invalid.');
    return $data;
}

function news_reply(): array {
    if (!in_array($_SERVER['REQUEST_METHOD'] ?? 'GET', ['GET', 'HEAD'], true)) throw new InvalidArgumentException('Read-only endpoint.');
    $checked = []; $updates = [];
    foreach (NEWS_KINDS as $kind) {
        $data = news_file($kind);
        if ($data === null) continue;
        $checked[$kind] = $data['checked_at'];
        foreach ($data['updates'] as $update) $updates[] = ['kind' => $kind] + $update;
    }
    usort($updates, static function (array $a, array $b): int { return strcmp($b['at'], $a['at']); });
    $updates = array_slice($updates, 0, 24);
    foreach ($updates as &$update) $update['counts'] = (object)$update['counts'];
    return ['city' => city_profile()['key'], 'checked' => (object)$checked, 'updates' => $updates];
}

header('Content-Type: application/json; charset=utf-8');
header('X-Content-Type-Options: nosniff');
try {
    $reply = news_reply();
    header('Cache-Control: public, max-age=300');
} catch (InvalidArgumentException $error) {
    http_response_code(400); $reply = ['error' => $error->getMessage()];
} catch (Throwable $error) {
    http_response_code(503); $reply = ['error' => 'The news list is temporarily unavailable.'];
}
echo json_encode($reply, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
