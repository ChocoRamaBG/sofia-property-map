<?php
declare(strict_types=1);
// Reads documents as JSON lines, writes the clients the site itself treats as
// companies or public bodies. One rule set: a person's name is never returned.
ini_set('memory_limit', '1G');
// The site's own version lives in api.php, which answers a request when loaded.
function cadastre_fold_text(string $text): string { return mb_strtolower($text, 'UTF-8'); }
require __DIR__ . '/../public/city.php';
require __DIR__ . '/../public/development-data.php';
require_once __DIR__ . '/../public/document-facts.php';
while (($line = fgets(STDIN)) !== false) {
    $document = json_decode($line, true, 32, JSON_THROW_ON_ERROR);
    $names = array_values(array_unique(array_column(development_investors(development_fields($document)), 'value')));
    $keys = $names === [] ? [] : document_facts($document['source_code'], $document['raw_fields'])['keys'];
    // A cable or pipe says nothing about who builds here; a new building most.
    if (in_array('work-network', $keys, true)) $names = [];
    echo json_encode([$names, in_array('work-new', $keys, true)], JSON_UNESCAPED_UNICODE | JSON_THROW_ON_ERROR), "\n";
}
