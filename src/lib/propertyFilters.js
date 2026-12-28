import { CITY } from './city';
import { knownFacts } from './documentFacts';
import { knownPlanning } from './planning';

export const DOCUMENT_FILTERS = ['exploitation_certificates', 'building_permits', 'projecting_visas', 'no_records'].filter((type) => type === 'no_records' || CITY.registers.includes(type));
export const SEARCH_TERM_LIMIT = 8;
export const SEARCH_TERM_LENGTH_LIMIT = 120;
export const DOCUMENT_DATE_FILTERS = {
  building_permits: 'permits',
  projecting_visas: 'visas',
  exploitation_certificates: 'certificates',
};
export const CADASTRE_FILTERS = {
  cadastreDistricts: 'cadastre_districts',
  cadastrePurposes: 'cadastre_purposes',
  cadastreUses: 'cadastre_uses',
  cadastrePropertyTypes: 'cadastre_property_types',
};
const CADASTRE_KEY_PATTERNS = {
  cadastreDistricts: new RegExp(`^${CITY.key}-district-\\d{2}$`),
  cadastrePurposes: /^purpose-[a-f0-9]{16}$/,
  cadastreUses: /^use-[a-f0-9]{16}$/,
  cadastrePropertyTypes: /^property-[a-f0-9]{16}$/,
};
// 'whole' is any complete building; 'large' leaves out single-family houses and villas.
export const PROJECT_SCALES = ['large', 'whole'];
const DESCRIPTION_TAGS = ['housing', 'business', 'infrastructure', 'public', 'parking'];
const FILTER_QUERY_KEYS = ['record_type', 'record_types', 'exclude_types', 'match', 'district', 'date_from', 'date_to', 'has_address', 'description_tag', 'scale', 'facts', 'planning', 'planning_without', 'planning_since', 'area_min_m2', 'area_max_m2', 'search_terms', 'search_match',
  ...Object.values(CADASTRE_FILTERS),
  ...Object.values(DOCUMENT_DATE_FILTERS).flatMap((prefix) => [prefix + '_date_from', prefix + '_date_to'])];

function validDate(input) {
  if (typeof input !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(input) || input.slice(0, 4) === '0000') return '';
  const parsed = new Date(input + 'T00:00:00Z');
  return Number.isFinite(parsed.getTime()) && parsed.toISOString().slice(0, 10) === input ? input : '';
}

export function normalizeSearchTerms(value) {
  const seen = new Set();
  return (Array.isArray(value) ? value : []).filter((term) => {
    if (typeof term !== 'string' || !term.trim()) return false;
    const key = term.trim().toLowerCase();
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  }).map((term) => term.trim());
}

export function normalizePropertyFilters(value = {}) {
  if (typeof value === 'string') value = { recordTypes: value === 'all' ? [] : [value] };
  const recordTypes = DOCUMENT_FILTERS.filter((type) => value.recordTypes?.includes(type));
  const noRecords = recordTypes.includes('no_records');
  const documentDates = Object.fromEntries(Object.keys(DOCUMENT_DATE_FILTERS).map((type) => [type, {
    from: noRecords || !DOCUMENT_FILTERS.includes(type) ? '' : validDate(value.documentDates?.[type]?.from),
    to: noRecords || !DOCUMENT_FILTERS.includes(type) ? '' : validDate(value.documentDates?.[type]?.to),
  }]));
  // A period always requires a document of its named type.
  const requiredTypes = Object.keys(documentDates).filter((type) => documentDates[type].from || documentDates[type].to);
  return {
    searchTerms: normalizeSearchTerms(value.searchTerms),
    searchMatch: value.searchMatch === 'any' ? 'any' : 'all',
    recordTypes: noRecords ? ['no_records'] : DOCUMENT_FILTERS.filter((type) => recordTypes.includes(type) || requiredTypes.includes(type)),
    // A plot cannot be required to have and to lack the same document type.
    excludeTypes: noRecords ? [] : DOCUMENT_FILTERS.filter((type) => type !== 'no_records' && value.excludeTypes?.includes(type) && !recordTypes.includes(type) && !requiredTypes.includes(type)),
    match: value.match === 'all' ? 'all' : 'any',
    district: noRecords ? '' : String(value.district || '').trim(),
    dateFrom: noRecords ? '' : validDate(value.dateFrom),
    dateTo: noRecords ? '' : validDate(value.dateTo),
    documentDates,
    areaMin: String(value.areaMin ?? '').trim().slice(0, 40),
    areaMax: String(value.areaMax ?? '').trim().slice(0, 40),
    ...Object.fromEntries(Object.keys(CADASTRE_FILTERS).map((field) => [field,
      [...new Set((Array.isArray(value[field]) ? value[field] : []).filter((key) => typeof key === 'string' && CADASTRE_KEY_PATTERNS[field].test(key)))].sort().slice(0, 100),
    ])),
    hasAddress: !noRecords && Boolean(value.hasAddress),
    descriptionTag: !noRecords && DESCRIPTION_TAGS.includes(value.descriptionTag) ? value.descriptionTag : '',
    scale: !noRecords && PROJECT_SCALES.includes(value.scale) ? value.scale : '',
    // Facts stated by the documents: any option of a group, in every group.
    facts: noRecords ? [] : knownFacts(value.facts),
    // Plans, orders and restrictions of the plot itself, apart from its documents.
    planning: CITY.planning ? knownPlanning(value.planning) : [],
    planningWithout: CITY.planning ? knownPlanning(value.planningWithout).filter((key) => !knownPlanning(value.planning).includes(key)) : [],
    planningSince: CITY.planning && /^(?:19|20)\d{2}$/.test(value.planningSince || '') ? String(value.planningSince) : '',
  };
}

export function propertyFilterParams(value) {
  const filters = normalizePropertyFilters(value);
  return {
    ...(filters.searchTerms.length ? { search_terms: JSON.stringify(filters.searchTerms) } : {}),
    ...(filters.searchMatch === 'any' && filters.searchTerms.length > 1 ? { search_match: 'any' } : {}),
    ...(filters.recordTypes.length ? { record_types: filters.recordTypes.join(',') } : {}),
    ...(filters.excludeTypes.length ? { exclude_types: filters.excludeTypes.join(',') } : {}),
    ...(filters.match === 'all' && filters.recordTypes.length > 1 ? { match: 'all' } : {}),
    ...(filters.district ? { district: filters.district } : {}),
    ...(filters.dateFrom ? { date_from: filters.dateFrom } : {}),
    ...(filters.dateTo ? { date_to: filters.dateTo } : {}),
    ...Object.fromEntries(Object.entries(DOCUMENT_DATE_FILTERS).flatMap(([type, prefix]) => {
      const range = filters.documentDates[type];
      return [...(range.from ? [[prefix + '_date_from', range.from]] : []), ...(range.to ? [[prefix + '_date_to', range.to]] : [])];
    })),
    ...(filters.hasAddress ? { has_address: '1' } : {}),
    ...(filters.descriptionTag ? { description_tag: filters.descriptionTag } : {}),
    ...(filters.scale ? { scale: filters.scale } : {}),
    ...(filters.facts.length ? { facts: filters.facts.join(',') } : {}),
    ...(filters.planning.length ? { planning: filters.planning.join(','), ...(filters.planningSince ? { planning_since: filters.planningSince } : {}) } : {}),
    ...(filters.planningWithout.length ? { planning_without: filters.planningWithout.join(',') } : {}),
    ...(filters.areaMin !== '' ? { area_min_m2: filters.areaMin } : {}),
    ...(filters.areaMax !== '' ? { area_max_m2: filters.areaMax } : {}),
    ...Object.fromEntries(Object.entries(CADASTRE_FILTERS).filter(([field]) => filters[field].length).map(([field, param]) => [param, filters[field].join(',')])),
  };
}

export function activeFilterCount(value) {
  const filters = normalizePropertyFilters(value);
  return filters.recordTypes.length + filters.excludeTypes.length + Number(Boolean(filters.district)) + Number(Boolean(filters.dateFrom || filters.dateTo)) + Number(filters.hasAddress) + Number(Boolean(filters.descriptionTag)) + Number(Boolean(filters.scale)) + filters.facts.length + filters.planning.length + filters.planningWithout.length
    + Object.values(filters.documentDates).filter((range) => range.from || range.to).length
    + Number(filters.areaMin !== '' || filters.areaMax !== '')
    + Object.keys(CADASTRE_FILTERS).filter((field) => filters[field].length).length
    + filters.searchTerms.length;
}

export function invalidFilterSearch(value) {
  const terms = normalizeSearchTerms(value?.searchTerms);
  return terms.length > SEARCH_TERM_LIMIT || terms.some((term) => Array.from(term).length > SEARCH_TERM_LENGTH_LIMIT);
}

export function invalidFilterDates(value) {
  const filters = normalizePropertyFilters(value);
  return Boolean(filters.dateFrom && filters.dateTo && filters.dateFrom > filters.dateTo)
    || Object.values(filters.documentDates).some((range) => range.from && range.to && range.from > range.to);
}

export function invalidFilterArea(value) {
  const filters = normalizePropertyFilters(value);
  const validArea = (input) => /^(?:\d+(?:\.\d*)?|\.\d+)$/.test(input) && Number.isFinite(Number(input)) && Number(input) >= 0 && Number(input) <= 1_000_000_000;
  return (filters.areaMin !== '' && !validArea(filters.areaMin)) || (filters.areaMax !== '' && !validArea(filters.areaMax))
    || (filters.areaMin !== '' && filters.areaMax !== '' && Number(filters.areaMin) > Number(filters.areaMax));
}

export function readPropertyFilters() {
  const params = new URLSearchParams(window.location.search);
  const types = params.get('record_types') || params.get('record_type') || '';
  let searchTerms = [];
  try { searchTerms = JSON.parse(params.get('search_terms') || '[]'); } catch { /* Malformed URL data is not a submitted phrase. */ }
  return normalizePropertyFilters({
    searchTerms, searchMatch: params.get('search_match'),
    recordTypes: types.split(','), excludeTypes: (params.get('exclude_types') || '').split(','), match: params.get('match'), district: params.get('district'),
    dateFrom: params.get('date_from'), dateTo: params.get('date_to'),
    documentDates: Object.fromEntries(Object.entries(DOCUMENT_DATE_FILTERS).map(([type, prefix]) => [type, {
      from: params.get(prefix + '_date_from'), to: params.get(prefix + '_date_to'),
    }])),
    hasAddress: params.get('has_address') === '1', descriptionTag: params.get('description_tag'), scale: params.get('scale'), facts: params.get('facts'),
    planning: params.get('planning'), planningWithout: params.get('planning_without'), planningSince: params.get('planning_since'),
    areaMin: params.get('area_min_m2'), areaMax: params.get('area_max_m2'),
    ...Object.fromEntries(Object.entries(CADASTRE_FILTERS).map(([field, param]) => [field, (params.get(param) || '').split(',')])),
  });
}

export function writePropertyFilters(value) {
  const url = new URL(window.location.href);
  FILTER_QUERY_KEYS.forEach((key) => url.searchParams.delete(key));
  Object.entries(propertyFilterParams(value)).forEach(([key, param]) => url.searchParams.set(key, param));
  window.history.replaceState(window.history.state, '', url);
}
