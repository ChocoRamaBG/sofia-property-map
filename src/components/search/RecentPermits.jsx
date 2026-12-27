import React from 'react';
import { HardHat, List } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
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
  const active = known && filters.recordTypes.includes('building_permits') && !range.to ? MONTHS.find((months) => monthsBefore(latest, months) === range.from) : undefined;
  const housing = filters.descriptionTag === 'housing';
  const select = (months) => onChange({
    recordTypes: months ? ['building_permits'] : [], match: 'any', dateFrom: '', dateTo: '',
    descriptionTag: months ? filters.descriptionTag : '',
    documentDates: { ...Object.fromEntries(Object.keys(filters.documentDates).map((type) => [type, { from: '', to: '' }])), building_permits: { from: months ? monthsBefore(latest, months) : '', to: '' } },
  });
  return <section className="recent-permits" aria-labelledby="recent-permits-title">
    <div className="recent-permits-heading"><HardHat size={17} aria-hidden="true" /><h2 id="recent-permits-title">{pick('Нови разрешения за строеж', 'New building permits')}</h2></div>
    <p>{pick('Покажи само имотите, получили разрешение през последните:', 'Show only plots that received a permit in the last:')}</p>
    <div className="recent-permits-options" role="group" aria-labelledby="recent-permits-title">
      {MONTHS.map((months) => <button key={months} type="button" disabled={disabled || !known} aria-pressed={active === months} onClick={() => select(active === months ? 0 : months)}>{months === 1 ? pick('1 месец', '1 month') : pick(`${months} месеца`, `${months} months`)}</button>)}
    </div>
    {active !== undefined && <label className="recent-permits-housing"><input type="checkbox" checked={housing} onChange={() => onChange({ descriptionTag: housing ? '' : 'housing' })} /><span>{pick('Само жилищни строежи', 'Housing projects only')}<small>{pick('По думи в описанието; без кабели, огради и други дребни обекти.', 'By words in the description; leaves out cables, fences and other minor works.')}</small></span></label>}
    <p className="recent-permits-source">{known ? pick(`Най-ново налично разрешение: ${displayDate(latest, lang)}. Периодът се брои от тази дата.`, `Newest available permit: ${displayDate(latest, lang)}. The period counts back from this date.`) : options ? pick('Датите на разрешенията временно не са достъпни.', 'Permit dates are temporarily unavailable.') : pick('Зареждане на датите…', 'Loading dates…')}</p>
    {active !== undefined && onOpenList && <button type="button" className="recent-permits-list" onClick={() => onOpenList({ from: range.from })}><List size={15} aria-hidden="true" />{pick('Всички разрешения за периода като списък', 'All permits in this period as a list')}</button>}
  </section>;
}
