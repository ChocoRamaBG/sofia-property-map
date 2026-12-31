<?php
declare(strict_types=1);

// Names of private clients. The public site gets the number of persons only.
// Their names are returned for one plot at a time, after a password, and no
// search ever reads them, with or without the password.

const PEOPLE_COOKIE = 'sp_people';
const PEOPLE_SESSION_SECONDS = 7 * 24 * 3600;
const PEOPLE_WINDOW_SECONDS = 15 * 60;
const PEOPLE_MAX_FAILURES = 5;
const PEOPLE_MAX_FAILURES_ALL = 30;
const PEOPLE_CLIENT_FIELDS = ['възложител', 'инвеститор', 'contracting authority', 'investor'];
const PEOPLE_ORGANIZATION = '/["„“«»]|(?<!\p{L})(?:ЕООД|ООД|ЕАД|АД|АДСИЦ|КД|КДА|СД|ДЗЗД|СО|ДП|LTD|OOD|EOOD|AD|EAD|GMBH|общин\p{L}*|район\p{L}*|министерств\p{L}*|агенци\p{L}*|дирекци\p{L}*|фонд\p{L}*|етажна собственост|сдружение|читалище|университет|институт|училище|гимназия|болница|посолство|църк\p{L}*|храм|епархия|митрополия|енория|банка|кооперация|съюз|дружество|предприятие|столична|държавн\p{L}*|националн\p{L}*)(?!\p{L})/iu';

/** Splits a client field into organizations and everybody else. Only what is
 * recognised as an organization counts as one; an unclear entry stays private. */
function people_split(string $text): array {
    $organizations = []; $people = [];
    foreach (preg_split('/[,;\n]+/u', $text) as $segment) {
        $segment = trim(preg_replace('/^\s*[0-9]{1,2}\s*[.)]\s*/u', '', $segment));
        if ($segment === '') continue;
        // Representatives and sole traders are persons, also beside a company.
        if (preg_match('/^(.*?)[\s(-]*(?<!\p{L})((?:чрез|представляван\p{L}*|управител\p{L}*|пълномощник\p{L}*|собственик\p{L}*)(?!\p{L}).*)$/iu', $segment, $match)) {
            if ($match[1] === '') { $people[] = $segment; continue; }
            $people[] = $match[2];
            $segment = $match[1];
        }
        if (preg_match('/(?<!\p{L})ЕТ(?!\p{L})/u', $segment) || !preg_match(PEOPLE_ORGANIZATION, $segment)) { $people[] = $segment; continue; }
        if (preg_match('/^((?:\p{Lu}[\p{L}\'’-]*\.?\s+){2,4})[иИ]\s+(.+)$/u', $segment, $match) && !preg_match(PEOPLE_ORGANIZATION, $match[1])) { $people[] = trim($match[1]); $segment = $match[2]; }
        elseif (preg_match('/^(.+?(?:ЕООД|ООД|ЕАД|АД|КД|СД))\s+[иИ]\s+(.+)$/u', $segment, $match) && !preg_match(PEOPLE_ORGANIZATION, $match[2])) { $people[] = $match[2]; $segment = $match[1]; }
        $organizations[] = $segment;
    }
    // Two full names joined with "и" are two persons.
    $names = [];
    foreach ($people as $person) {
        if (preg_match('/^((?:\p{Lu}[\p{L}\'’-]*\.?\s+){2,4})[иИ]\s+((?:\p{Lu}[\p{L}\'’-]*\.?\s*){2,4})$/ui', $person, $match)) array_push($names, trim($match[1]), trim($match[2]));
        else $names[] = trim($person);
    }
    return [$organizations, array_values(array_unique($names))];
}

function people_is_client_field($field): bool {
    return in_array(mb_strtolower(trim((string)$field), 'UTF-8'), PEOPLE_CLIENT_FIELDS, true);
}

/** The value of a client field without names. */
function people_public_value($value) {
    if (!is_string($value) || trim($value) === '') return $value;
    [$organizations, $people] = people_split($value);
    // Some published texts already say "private person" instead of a name.
    foreach ($people as $person) if (mb_stripos($person, 'физическо лице') === 0 && count($people) === 1 && $organizations === []) return 'Физическо лице — името не се показва';
    if ($people === []) return $value;
    $count = count($people);
    return implode(', ', array_merge($organizations, [$count === 1 ? '1 частно лице' : $count . ' частни лица']));
}

function people_public_fields(array $fields): array {
    foreach ($fields as $field => $value) if (people_is_client_field($field)) $fields[$field] = people_public_value($value);
    return $fields;
}

function people_names(array $fields): array {
    $names = [];
    foreach ($fields as $field => $value) if (people_is_client_field($field) && is_string($value)) foreach (people_split($value)[1] as $name) {
        // A text that already hides the name is not a name.
        if (mb_stripos($name, 'физическо лице') === false && mb_stripos($name, '[скрит') === false) $names[$name] = true;
    }
    return array_slice(array_map('strval', array_keys($names)), 0, 200);
}

/** Names that the owner keeps on the hosting for registers whose published copy
 * already withholds them, for one document. The file is optional. */
function people_stored(string $document): array {
    static $stored = null;
    if ($stored === null) {
        $file = city_is_default() ? '' : city_private_path('people-names.json.gz');
        $payload = $file !== '' && is_file($file) && !is_link($file) && filesize($file) < 1024 * 1024 ? gzdecode((string)file_get_contents($file), 8 * 1024 * 1024) : false;
        $stored = $payload === false ? [] : (json_decode($payload, true, 4) ?? []);
    }
    return array_values(array_filter($stored[$document] ?? [], 'is_string'));
}

/** The stored password hash, or null while no password is set. */
function people_hash(): ?string {
    $file = __DIR__ . '/private/people-access.php';
    $config = is_file($file) ? require $file : null;
    $hash = is_array($config) ? ($config['password_hash'] ?? null) : null;
    return is_string($hash) && password_get_info($hash)['algoName'] !== 'unknown' ? $hash : null;
}

function people_token(int $expires, string $hash): string {
    return $expires . '.' . hash_hmac('sha256', 'people:' . $expires, $hash);
}

/** open: names may be shown; locked: a password is needed; off: none is set. */
function people_state(): string {
    $hash = people_hash();
    if ($hash === null) return 'off';
    $cookie = $_COOKIE[PEOPLE_COOKIE] ?? '';
    if (!is_string($cookie) || !preg_match('/^([0-9]{10})\.[a-f0-9]{64}$/', $cookie, $match)) return 'locked';
    $expires = (int)$match[1];
    return $expires > time() && $expires <= time() + PEOPLE_SESSION_SECONDS && hash_equals(people_token($expires, $hash), $cookie) ? 'open' : 'locked';
}

function people_cookie(string $value, int $expires): void {
    setcookie(PEOPLE_COOKIE, $value, ['expires' => $expires, 'path' => '/', 'secure' => true, 'httponly' => true, 'samesite' => 'Strict']);
}

/** Answers a sign-in or sign-out as [body, status]. */
function people_session(): array {
    if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') return [['error' => 'Use POST.'], 405];
    if (stripos($_SERVER['CONTENT_TYPE'] ?? '', 'application/json') !== 0) return [['error' => 'Use JSON.'], 415];
    $body = json_decode((string)file_get_contents('php://input', false, null, 0, 2000), true);
    if (($body['sign_out'] ?? false) === true) { people_cookie('', 1); return [['people_access' => 'locked'], 200]; }
    $password = $body['password'] ?? null;
    if (!is_string($password) || $password === '' || strlen($password) > 200) return [['error' => 'A password is required.'], 400];
    $hash = people_hash();
    if ($hash === null) return [['error' => 'No password is set.'], 503];
    // Without a working counter nobody can sign in: guessing must stay limited.
    $file = @fopen(__DIR__ . '/private/people-attempts.json', 'c+');
    if ($file === false || !flock($file, LOCK_EX)) return [['error' => 'Signing in is unavailable.'], 503];
    $now = time();
    $visitor = substr(hash_hmac('sha256', (string)($_SERVER['REMOTE_ADDR'] ?? ''), $hash), 0, 16);
    $failures = json_decode((string)stream_get_contents($file, 200000), true);
    $failures = array_values(array_filter(is_array($failures) ? $failures : [], static fn($row) => is_array($row) && is_int($row[0] ?? null) && $row[0] > $now - PEOPLE_WINDOW_SECONDS && $row[0] <= $now));
    $own = count(array_filter($failures, static fn($row) => ($row[1] ?? '') === $visitor));
    $blocked = $own >= PEOPLE_MAX_FAILURES || count($failures) >= PEOPLE_MAX_FAILURES_ALL;
    $valid = !$blocked && password_verify($password, $hash);
    if (!$blocked && !$valid) $failures[] = [$now, $visitor];
    if ($valid) $failures = array_values(array_filter($failures, static fn($row) => ($row[1] ?? '') !== $visitor));
    $payload = json_encode($failures);
    $saved = ftruncate($file, 0) && rewind($file) && fwrite($file, $payload) === strlen($payload) && fflush($file);
    flock($file, LOCK_UN); fclose($file);
    if (!$saved) return [['error' => 'Signing in is unavailable.'], 503];
    if ($blocked) return [['error' => 'Too many attempts.'], 429];
    if (!$valid) return [['error' => 'Wrong password.'], 403];
    $expires = $now + PEOPLE_SESSION_SECONDS;
    people_cookie(people_token($expires, $hash), $expires);
    return [['people_access' => 'open'], 200];
}
