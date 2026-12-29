<?php
declare(strict_types=1);

// Finds a company of a document in the Commercial Register extract by its name.
// Company names are unique in the register; without exactly one match nothing
// is claimed and the interface links to the official search instead.

const COMPANY_MAX_BYTES = 2 * 1024 * 1024;

/** The same as name_key() in scripts/company_register.py. */
function company_key(string $name): string {
    return preg_replace('/[^0-9a-zа-я]/u', '', mb_strtolower($name, 'UTF-8'));
}

function company_snapshot(): ?array {
    static $snapshot = false;
    if ($snapshot !== false) return $snapshot;
    // One extract serves every city.
    $active = __DIR__ . '/private/company-active.json';
    if (!is_file($active)) return $snapshot = null;
    $pointer = bounded_registry_json($active, 1024);
    if (($pointer['version'] ?? null) !== 1 || !preg_match('/^[a-f0-9]{32}$/D', $pointer['snapshot_id'] ?? '') || !preg_match('/^[a-f0-9]{64}$/D', $pointer['manifest_sha256'] ?? '')) throw new RuntimeException('Company pointer is invalid.');
    $directory = __DIR__ . '/private/company-snapshots/' . $pointer['snapshot_id'];
    $manifest = bounded_registry_json($directory . '/manifest.json', 512 * 1024, null, $pointer['manifest_sha256']);
    if (($manifest['snapshot_id'] ?? null) !== $pointer['snapshot_id'] || !is_array($manifest['files'] ?? null)) throw new RuntimeException('Company manifest is invalid.');
    return $snapshot = $manifest + ['directory' => $directory];
}

function company_shard(array $snapshot, int $number): array {
    static $shards = [];
    if (isset($shards[$number])) return $shards[$number];
    $name = sprintf('names-%03d.json.gz', $number);
    $evidence = $snapshot['files'][$name] ?? null; $path = $snapshot['directory'] . '/' . $name;
    if ($evidence === null || !is_file($path) || is_link($path) || filesize($path) !== $evidence['bytes'] || $evidence['bytes'] > COMPANY_MAX_BYTES) throw new RuntimeException('Company file is unavailable.');
    $packed = file_get_contents($path);
    if ($packed === false || !hash_equals($evidence['sha256'], hash('sha256', $packed))) throw new RuntimeException('Company file failed its check.');
    $text = gzdecode($packed, 8 * 1024 * 1024);
    if (count($shards) >= 8) $shards = [];
    return $shards[$number] = json_decode((string)$text, true, 5, JSON_THROW_ON_ERROR);
}

/** "„ПРИМЕР“ ЕООД" as ["ПРИМЕР", "ЕООД"], or null for anything but a company. */
function company_parts(string $value): ?array {
    if (!preg_match('/^(.+?)[\s"„“”«»]+(ЕООД|ООД|ЕАД|АД|КДА|КД|СД)$/iu', trim($value), $match)) return null;
    $name = trim($match[1], " \t\"");
    $name = trim(preg_replace('/^[„“”«»"\s]+|[„“”«»"\s]+$/u', '', $name));
    return $name === '' ? null : [$name, mb_strtoupper($match[2], 'UTF-8')];
}

/** Adds the register name and, when certain, the UIC and seat to each company. */
function company_register(array $companies): array {
    try { $snapshot = company_snapshot(); } catch (Throwable $error) { error_log('Company register: ' . $error->getMessage()); $snapshot = null; }
    foreach ($companies as &$company) {
        $parts = company_parts($company['value']);
        if ($parts === null) continue;
        $company['register'] = ['name' => $parts[0], 'uic' => null, 'seat' => null, 'as_of' => null];
        if ($snapshot === null) continue;
        $key = company_key($parts[0]);
        try { $found = company_shard($snapshot, ord(hash('sha256', $key, true)[0]))[$key] ?? []; } catch (Throwable $error) { error_log('Company register: ' . $error->getMessage()); $snapshot = null; continue; }
        // A company may have changed its form since the document was issued.
        if (count($found) > 1) $found = array_values(array_filter($found, static fn($row) => $row[1] === $parts[1]));
        if (count($found) === 1) $company['register'] = ['name' => $parts[0], 'uic' => $found[0][0], 'seat' => $found[0][2] ?: null, 'as_of' => $found[0][3] ?: null];
    }
    unset($company);
    return $companies;
}
