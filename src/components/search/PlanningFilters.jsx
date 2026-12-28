import React, { useId } from 'react';
import { ChevronDown } from 'lucide-react';
import { CITY, isDefaultCity } from '@/lib/city';
import { useI18n } from '@/lib/i18n';
import { displayCount } from '@/lib/registerUi';
import './FactFilters.css';
import './PlanningFilters.css';

const YEARS = [1, 3, 5, 10];
const AVOID = [['limit-expropriation', 'Без предвидено отчуждаване', 'No planned expropriation'], ['limit-removal', 'Без заповед за премахване', 'No removal order'], ['limit-stop', 'Без спрян или опасен строеж', 'No stopped or dangerous building']];

/** What is planned for the plot, and which risky plots to leave out. */
export default function PlanningFilters({ groups, filters, onChange }) {
  const { lang, pick } = useI18n();
  const id = useId();
  const year = new Date().getFullYear();
  const toggle = (field, key) => {
    const next = filters[field].includes(key) ? filters[field].filter((item) => item !== key) : [...filters[field], key];
    onChange({ [field]: next, ...(field === 'planning' ? { planningSince: next.length ? filters.planning.length ? filters.planningSince : String(year - 3) : '' } : {}) });
  };
  const shown = groups.filter((group) => group.key !== 'limits').flatMap((group) => group.options).filter((option) => option.plot_count > 0 && option.key !== 'order-other');
  const limits = groups.find((group) => group.key === 'limits')?.options || [];
  const active = filters.planning.length + filters.planningWithout.length;
  return <details className="property-filters-more planning-filters" open={active > 0 || undefined}>
    <summary><span>{pick('Планове и рискове', 'Plans and risks')}</span>{active > 0 && <b>{active}</b>}<ChevronDown size={17} aria-hidden="true" /></summary>
    <fieldset className="fact-group"><legend>{pick('За имота има', 'The plot has')}</legend>
      <div className="fact-options">{shown.map((option) => <label key={option.key}><input type="checkbox" checked={filters.planning.includes(option.key)} onChange={() => toggle('planning', option.key)} /><span>{lang === 'bg' ? option.label_bg : option.label_en}<small>{displayCount(option.plot_count, lang)}</small></span></label>)}</div>
      {filters.planning.length > 0 && <div className="planning-since"><label htmlFor={id + '-since'}>{pick('От кога', 'Since')}</label><select id={id + '-since'} value={filters.planningSince} onChange={(event) => onChange({ planningSince: event.target.value })}>
        <option value="">{pick('Всички години', 'All years')}</option>{YEARS.map((count) => <option key={count} value={String(year - count)}>{pick(`От ${year - count} г. насам`, `Since ${year - count}`)}</option>)}
        {filters.planningSince && !YEARS.some((count) => String(year - count) === filters.planningSince) && <option value={filters.planningSince}>{pick(`От ${filters.planningSince} г. насам`, `Since ${filters.planningSince}`)}</option>}
      </select></div>}
    </fieldset>
    <fieldset className="fact-group"><legend>{pick('Скрий рисковите имоти', 'Hide risky plots')}</legend>
      <div className="planning-avoid">{AVOID.filter(([key]) => limits.some((option) => option.key === key && option.plot_count > 0)).map(([key, bg, en]) => <label key={key}><input type="checkbox" checked={filters.planningWithout.includes(key)} onChange={() => toggle('planningWithout', key)} /><span>{pick(bg, en)}</span></label>)}</div>
    </fieldset>
    <p className="property-filters-note">{pick(`Числото показва колко имота имат такъв запис. Записите са от публичните регистри и обяви на ${isDefaultCity ? 'Столична община' : `Община ${CITY.bg}`}.`, `The number shows how many plots have such a record. The records come from the public registers and notices of ${CITY.en} Municipality.`)}</p>
  </details>;
}
