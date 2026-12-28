import facts from './documentFacts.json';

// Generated from scripts/document_facts.py, like the server's own rules.
export const FACT_GROUPS = facts.groups;
export const FACT_NUMBERS = facts.numbers;
const OPTIONS = new Map(FACT_GROUPS.flatMap((group) => group.options.map((option) => [option.key, { group, option }])));

export const factOption = (key) => OPTIONS.get(key);

export function knownFacts(value) {
  const wanted = Array.isArray(value) ? value : String(value || '').split(',');
  return [...OPTIONS.keys()].filter((key) => wanted.includes(key));
}

/** A narrower project size must not silently hide what the person just chose. */
export function scaleForFacts(selected, scale) {
  if (selected.some((key) => key === 'work-network' || key === 'work-other')) return '';
  return scale === 'large' && selected.includes('building-house') ? 'whole' : scale;
}

const text = (value) => String(value ?? '').toLocaleLowerCase('bg-BG').replace(/[\s"'„“”]+/g, ' ').trim();

/** An older export repeated some documents without their number and date. Leave
 * out such a copy when the numbered original with the same texts is present. */
export function withoutRepeats(documents) {
  const same = (document) => {
    const fields = Object.entries(document.raw_fields || {}).map(([label, value]) => [text(label), text(value)]);
    const find = (...names) => fields.find(([label, value]) => value && names.includes(label))?.[1] || '';
    return [find('обект', 'строеж/обект'), find('местоположение', 'обхват'), find('влязло в сила на', 'влязъл в сила на')].join('|');
  };
  const dated = new Set(documents.filter((document) => document.issued_at && same(document) !== '||').map(same));
  return documents.filter((document) => document.issued_at || document.record_key || !dated.has(same(document)));
}

/** Published groups that this city's registers really state, without empty options. */
export function statedGroups(groups = [], selected = []) {
  return groups.map((group) => ({ ...group, options: group.options.filter((option) => option.document_count > 0 || selected.includes(option.key)) }))
    .filter((group) => group.options.reduce((total, option) => total + option.document_count, 0) >= 10 || group.options.some((option) => selected.includes(option.key)));
}
