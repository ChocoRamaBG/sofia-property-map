import React from 'react';
import { HardHat, List } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { CITY } from '@/lib/city';
import { displayDate } from '@/lib/registerUi';

const MONTHS = [1, 3, 6, 12];

/** Count back from the newest published permit, not from today: the registers
 * are published with a delay and a recent calendar period can still be empty. */
function monthsBefore(value, months) {
  const [year, month, day] = value.split('-').map(Number);
  const target = new Date(Date.UTC(year, month - 1 - months, 1));
  const lastDay = new Date(Date.UTC(target.getUTCFullYear(), target.getUTCMonth() + 1, 0)).getUTCDate();
  target.setUTCDate(Math.min(day, lastDay));
  return target.toISOString().slice(0, 10);
}

export default function RecentPermits({ filters, options, disabled, onChange, onOpenList }) {
  const { lang, pick } = useI18n();
  const latest = options?.document_date_ranges?.building_permits?.date_max;
  const known = /^\d{4}-\d{2}-\d{2}$/.test(latest || '');
  const range = filters.documentDates.building_permits;
  const hasPermit = filters.recordTypes.length === 1 && filters.recordTypes[0] === 'building_permits';
  const active = !hasPermit || range.to ? undefined : range.from ? (known ? MONTHS.find((months) => monthsBefore(latest, months) === range.from) : undefined) : 'all';
  const housing = filters.descriptionTag === 'housing';
  const excluded = filters.excludeTypes;
  const dates = (from) => ({ ...Object.fromEntries(Object.keys(filters.documentDates).map((type) => [type, { from: '', to: '' }])), building_permits: { from, to: '' } });
  const select = (period) => onChange(active === period
    ? { recordTypes: [], excludeTypes: [], descriptionTag: '', documentDates: dates('') }
    : { recordTypes: ['building_permits'], excludeTypes: excluded.filter((type) => type !== 'building_permits'), match: 'any', dateFrom: '', dateTo: '', documentDates: dates(period === 'all' ? '' : monthsBefore(latest, period)) });
  const toggle = (type) => onChange({ excludeTypes: excluded.includes(type) ? excluded.filter((item) => item !== type) : [...excluded, type] });
  const noAct = excluded.includes('exploitation_certificates');
  const noVisa = excluded.includes('projecting_visas');
  const summary = active === undefined ? '' : [
    active === 'all' ? pick('Имоти с разрешение за строеж (без значение кога)', 'Plots with a building permit (any date)') : pick(`Имоти с разрешение за строеж от ${displayDate(range.from, lang)} насам`, `Plots with a building permit since ${displayDate(range.from, lang)}`),
    ...(housing ? [pick('жилищен строеж', 'housing project')] : []),
    ...(noAct ? [pick('без Акт 16', 'no Act 16')] : []),
    ...(noVisa ? [pick('без виза за проектиране', 'no design visa')] : []),
  ].join(' · ');
  return <section className="recent-permits" aria-labelledby="recent-permits-title">
    <div className="recent-permits-heading"><HardHat size={17} aria-hidden="true" /><h2 id="recent-permits-title">{pick('Къде предстои строеж', 'Where construction is coming')}</h2></div>
    <p id="recent-permits-step">{pick('1. Има разрешение за строеж от последните:', '1. Has a building permit from the last:')}</p>
    <div className="recent-permits-options" role="group" aria-labelledby="recent-permits-step">
      {MONTHS.map((months) => <button key={months} type="button" disabled={disabled || !known} aria-pressed={active === months} onClick={() => select(months)}>{months === 1 ? pick('1 месец', '1 month') : pick(`${months} месеца`, `${months} months`)}</button>)}
      <button type="button" disabled={disabled} aria-pressed={active === 'all'} onClick={() => select('all')}>{pick('Всички години', 'All years')}</button>
    </div>
    {active !== undefined && <fieldset className="recent-permits-conditions">
      <legend>{pick('2. И отговаря на условията:', '2. And meets these conditions:')}</legend>
      <label><input type="checkbox" checked={noAct} onChange={() => toggle('exploitation_certificates')} /><span>{pick('Няма Акт 16', 'Has no Act 16')}<small>{pick('За имота няма свързано удостоверение за въвеждане в експлоатация.', 'No linked certificate for putting a building into use.')}</small></span></label>
      {CITY.registers.includes('projecting_visas') && <label><input type="checkbox" checked={noVisa} onChange={() => toggle('projecting_visas')} /><span>{pick('Няма виза за проектиране', 'Has no design visa')}<small>{pick('Визата обикновено се издава преди разрешението, затова това изключва и много нови строежи.', 'A visa usually comes before the permit, so this also leaves out many new projects.')}</small></span></label>}
      <label><input type="checkbox" checked={housing} onChange={() => onChange({ descriptionTag: housing ? '' : 'housing' })} /><span>{pick('Само жилищни строежи', 'Housing projects only')}<small>{pick('По думи в описанието; без кабели, огради и други дребни обекти.', 'By words in the description; leaves out cables, fences and other minor works.')}</small></span></label>
    </fieldset>}
    {summary && <p className="recent-permits-summary" role="status"><strong>{pick('Показани са:', 'Showing:')}</strong> {summary}.</p>}
    {noAct && active !== undefined && <p className="recent-permits-source">{pick('Вероятно още не е построено, но не е сигурно: част от удостоверенията не посочват точен имот или не са в този регистър.', 'Probably not built yet, but not certain: some certificates do not state an exact plot or are not in this register.')}</p>}
    <p className="recent-permits-source">{known ? pick(`Най-ново налично разрешение: ${displayDate(latest, lang)}. Периодът се брои от тази дата.`, `Newest available permit: ${displayDate(latest, lang)}. The period counts back from this date.`) : options ? pick('Датите на разрешенията временно не са достъпни.', 'Permit dates are temporarily unavailable.') : pick('Зареждане на датите…', 'Loading dates…')}</p>
    {active !== undefined && active !== 'all' && onOpenList && <button type="button" className="recent-permits-list" onClick={() => onOpenList({ from: range.from })}><List size={15} aria-hidden="true" />{pick('Всички разрешения за периода като списък', 'All permits in this period as a list')}</button>}
  </section>;
}
