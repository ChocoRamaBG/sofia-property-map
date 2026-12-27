<?php
declare(strict_types=1);

// Fixed city identities. Requests select a known key; they never supply a path.
// Sofia keeps the original private layout. Every other city reads only its own
// snapshots and never falls back to the Sofia registers or MySQL rows.
const CITY_PROFILES = [
    'sofia' => ['key' => 'sofia', 'ekatte' => '68134', 'source_count' => 24, 'source_prefix' => 'sofia-district',
        'directory' => '/private', 'caption' => '/^гр\. София \(68134\) - (.+)$/u', 'register_host' => 'nag.sofia.bg',
        'registers' => ['building_permits', 'exploitation_certificates', 'projecting_visas']],
    'burgas' => ['key' => 'burgas', 'ekatte' => '07079', 'source_count' => 1, 'source_prefix' => 'burgas-district',
        'directory' => '/private/cities/burgas', 'caption' => '/^(гр\. Бургас) \(07079\)$/u', 'register_host' => 'data.egov.bg',
        'registers' => ['building_permits', 'exploitation_certificates']],
    'pleven' => ['key' => 'pleven', 'ekatte' => '56722', 'source_count' => 1, 'source_prefix' => 'pleven-district',
        'directory' => '/private/cities/pleven', 'caption' => '/^(гр\. Плевен) \(56722\)$/u', 'register_host' => 'pleven.bg',
        'registers' => ['building_permits', 'exploitation_certificates']],
];

function city_profile(): array {
    $key = $_GET['city'] ?? 'sofia';
    if (!is_string($key) || !isset(CITY_PROFILES[$key])) throw new InvalidArgumentException('Unknown city.');
    return CITY_PROFILES[$key];
}

function city_is_default(): bool { return city_profile()['key'] === 'sofia'; }

function city_private_path(string $name): string { return __DIR__ . city_profile()['directory'] . '/' . $name; }

function city_parcel_id_valid($value): bool {
    // Called for every index row, so the pattern is built once per request.
    static $pattern = null;
    $pattern = $pattern ?? '/^' . city_profile()['ekatte'] . '\.[0-9]{1,6}\.[0-9]{1,6}$/D';
    return is_string($value) && preg_match($pattern, $value) === 1;
}

function city_source_key(int $position): string { return sprintf('%s-%02d', city_profile()['source_prefix'], $position); }

function city_source_position_valid(string $value): bool {
    static $count = null;
    $count = $count ?? city_profile()['source_count'];
    return preg_match('/^(?:0|[1-9][0-9]?)$/D', $value) === 1 && (int)$value < $count;
}

function city_source_label(string $caption): ?string {
    return preg_match(city_profile()['caption'], $caption, $match) === 1 ? $match[1] : null;
}
