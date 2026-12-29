import { documentMatches, documentOrder, factOption, withoutRepeats } from './documentFacts';
import { REGISTER_COLORS } from './registerUi';

const ORDER = ['building_permits', 'exploitation_certificates', 'projecting_visas'];
const NAMES = { building_permits: ['Разрешение за строеж', 'Building permit'], exploitation_certificates: ['Акт 16', 'Act 16'], projecting_visas: ['Виза за проектиране', 'Design visa'] };
export const documentType = (code) => ORDER.find((type) => code.startsWith(type)) || code;

/** What a document is about, in the words of the filters. */
function subject(document) {
  const keys = document.facts?.keys || [];
  const work = keys.find((key) => key.startsWith('work-'));
  const building = keys.find((key) => key.startsWith('building-') && key !== 'building-parking') || keys.find((key) => key.startsWith('building-'));
  const icon = work === 'work-network' ? 'network' : work === 'work-new' || work === 'work-extension' || (!work && building) ? 'building' : work ? 'works' : null;
  const named = factOption(work === 'work-new' && building ? building : work || building)?.option;
  return { icon, name: named ? [named.bg, named.en] : null };
}

/** Every document of a plot as one flat list, whole buildings first. */
export function plotDocuments(sources, filters) {
  const list = (sources || []).flatMap((source) => {
    const type = documentType(source.code);
    return withoutRepeats(source.documents || []).map((document, position) => {
      const about = subject(document);
      return { id: `${source.code}:${document.id || position}`, source, document, type, register: NAMES[type] || [source.label_bg, source.label_en], name: about.name || NAMES[type] || [source.label_bg, source.label_en],
        icon: type === 'exploitation_certificates' ? 'done' : type === 'projecting_visas' ? 'visa' : about.icon || 'building', color: REGISTER_COLORS[type] || '#64748b', date: document.issued_at || '', matched: documentMatches(source.code, document, filters) };
    });
  });
  return list.sort((a, b) => documentOrder('', null)(a.document, b.document) || ORDER.indexOf(a.type) - ORDER.indexOf(b.type));
}

/** With a filter only the documents that answer it; without one, all of them. */
export function answeringDocuments(list) {
  const matched = list.filter((item) => item.matched);
  return matched.length ? matched : list;
}
