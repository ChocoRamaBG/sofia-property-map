import React from 'react';
import { ChevronDown } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { displayCount } from '@/lib/registerUi';
import './FactFilters.css';

// The two questions people ask first stay open; the rest wait in one list.
const FIRST = ['work', 'building', 'basis'];

/** Filters made from the published registers themselves: a city shows only the
 * facts its own documents state, with the number of documents that state them. */
export default function FactFilters({ groups, registers = [], selected, types, onChange }) {
  const { lang, pick } = useI18n();
  const toggle = (key) => onChange(selected.includes(key) ? selected.filter((item) => item !== key) : [...selected, key]);
  const shown = groups.map((group) => ({ ...group, options: group.options.filter((option) => option.document_count > 0 || selected.includes(option.key)) })).filter((group) => group.options.length);
  const label = (item) => lang === 'bg' ? item.label_bg : item.label_en;
  const chips = (group) => <div className="fact-options">{group.options.map((option) => <label key={option.key}>
    <input type="checkbox" checked={selected.includes(option.key)} onChange={() => toggle(option.key)} /><span>{label(option)}<small>{displayCount(option.document_count, lang)}</small></span>
  </label>)}</div>;
  const rest = shown.filter((group) => !FIRST.includes(group.key));
  const active = rest.reduce((total, group) => total + group.options.filter((option) => selected.includes(option.key)).length, 0);
  const total = registers.filter((row) => (types.length ? types : ['building_permits', 'exploitation_certificates']).some((type) => row.code.startsWith(type))).reduce((sum, row) => sum + row.documents, 0);
  return <div className="fact-filters">
    {shown.filter((group) => FIRST.includes(group.key)).map((group) => <fieldset key={group.key} className="property-filters-group"><legend>{label(group)}</legend>{chips(group)}</fieldset>)}
    {rest.length > 0 && <details className="property-filters-more" open={active > 0 || undefined}>
      <summary><span>{pick('Още от документите', 'More from the documents')}</span>{active > 0 && <b>{active}</b>}<ChevronDown size={17} aria-hidden="true" /></summary>
      {rest.map((group) => <fieldset key={group.key} className="fact-group"><legend>{label(group)}</legend>{chips(group)}</fieldset>)}
      <p className="property-filters-note">{pick(`Числото показва в колко документа е посочено, от общо ${displayCount(total, lang)}. Документ, в който липсва, не се показва при избор.`, `The number shows how many documents state it, out of ${displayCount(total, lang)}. A document that does not state it is left out when you choose.`)}</p>
    </details>}
  </div>;
}
