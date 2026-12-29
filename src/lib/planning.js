import groups from './planningOptions.json';

// Written by scripts/planning_registers.py --labels.
export const PLANNING_GROUPS = groups;
const OPTIONS = new Map(groups.flatMap((group) => group.options.map((option) => [option.key, { group, option }])));

export const planningOption = (key) => OPTIONS.get(key);

export function knownPlanning(value) {
  const wanted = Array.isArray(value) ? value : String(value || '').split(',');
  return [...OPTIONS.keys()].filter((key) => wanted.includes(key));
}

export const isLimit = (key) => OPTIONS.get(key)?.group.key === 'limits';

const KINDS = { building_permits: 'b', projecting_visas: 'v', exploitation_certificates: 'c', exploitation_certificates_legacy: 'c' };

/** The document's own page in the official register, when its number is there. */
export function officialPage(links, source, number) {
  // The newest rows state the type and the status below the number.
  const key = String(number || '').split('\n')[0].replace(/[\s№]+/g, '').toLocaleLowerCase('bg-BG');
  return (KINDS[source] && key && links?.[`${KINDS[source]}:${key}`]) || null;
}
