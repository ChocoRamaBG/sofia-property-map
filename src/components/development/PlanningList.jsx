import React, { useEffect, useId, useState } from 'react';
import { ArrowUpRight, Loader2, MapPin, Search } from 'lucide-react';
import { planningList } from '@/api/planningApi';
import { PlanningRecord } from '@/components/details/PlanningRecords';
import { useI18n } from '@/lib/i18n';
import { isDefaultCity } from '@/lib/city';
import { PLANNING_GROUPS } from '@/lib/planning';
import { displayCount } from '@/lib/registerUi';
import './PlanningList.css';

const PAGE = 12;
// Short names of Sofia's registers; other cities name their own.
const SHORT = { plans: ['Планове и заявления', 'Plans and applications'], orders: ['Заповеди за плана', 'Planning orders'], change: ['Промяна на предназначение', 'Change of use'], reports: ['Доклади до съвета', 'Council reports'], control: ['Строителен контрол', 'Construction control'] };
const shortName = (row) => (isDefaultCity && SHORT[row.code]) || [row.label_bg, row.label_en];

/** The planning registers as a list, newest first; every plot opens on the map. */
export default function PlanningList({ register, onRegister, onOpenPlot, onOpenMap }) {
  const { lang, pick } = useI18n();
  const id = useId();
  const year = new Date().getFullYear();
  const [query, setQuery] = useState('');
  const [filters, setFilters] = useState({ planning: '', planning_since: '', district: '', q: '' });
  const [offset, setOffset] = useState(0);
  const [registers, setRegisters] = useState([]);
  const [state, setState] = useState({ data: null, loading: true, error: false });
  const request = JSON.stringify({ register, ...filters, offset, limit: PAGE });
  useEffect(() => {
    const controller = new AbortController();
    setState((old) => ({ ...old, loading: true, error: false }));
    planningList(JSON.parse(request), controller.signal).then((data) => { setState({ data, loading: false, error: false }); setRegisters(data.registers); }).catch((error) => { if (error.name !== 'AbortError') setState({ data: null, loading: false, error: true }); });
    return () => controller.abort();
  }, [request]);
  const change = (patch) => { setFilters((old) => ({ ...old, ...patch })); setOffset(0); };
  const { data } = state;
  const options = PLANNING_GROUPS.flatMap((group) => group.options).filter((option) => data?.options[option.key] || option.key === filters.planning);
  const districts = data?.districts || [];
  return <div className="planning-list">
    <div className="planning-list-registers" role="group" aria-label={pick('Регистър', 'Register')}>{registers.map((row) => <button key={row.code} type="button" aria-pressed={register === row.code} onClick={() => onRegister(row.code)}>{pick(...shortName(row))}</button>)}</div>
    <form onSubmit={(event) => { event.preventDefault(); change({ q: query.trim() }); }}>
      <label className="planning-list-search" htmlFor={id + '-q'}><span>{pick('Търси', 'Search')}</span><span><Search size={16} aria-hidden="true" /><input id={id + '-q'} type="search" maxLength={120} value={query} onChange={(event) => { setQuery(event.target.value); if (!event.target.value) change({ q: '' }); }} placeholder={pick('Номер, имот, местност или текст…', 'Number, plot, area or text…')} /></span></label>
      {(options.length > 1 || filters.planning) && <label><span>{pick('Вид', 'Type')}</span><select value={filters.planning} onChange={(event) => change({ planning: event.target.value })}><option value="">{pick('Всички', 'Any')}</option>{options.map((option) => <option key={option.key} value={option.key}>{pick(option.bg, option.en)}{data?.options[option.key] ? ` · ${displayCount(data.options[option.key], lang)}` : ''}</option>)}</select></label>}
      <label><span>{pick('Период', 'Period')}</span><select value={filters.planning_since} onChange={(event) => change({ planning_since: event.target.value })}><option value="">{pick('Всички години', 'All years')}</option>{[0, 1, 3, 5, 10].map((count) => <option key={count} value={year - count}>{pick(`От ${year - count} г. насам`, `Since ${year - count}`)}</option>)}</select></label>
      {(districts.length > 1 || filters.district) && <label><span>{pick('Район', 'District')}</span><select value={filters.district} onChange={(event) => change({ district: event.target.value })}><option value="">{pick('Всички райони', 'All districts')}</option>{filters.district && !districts.some((item) => item.name === filters.district) && <option value={filters.district}>{filters.district}</option>}{districts.map((item) => <option key={item.name} value={item.name}>{item.name} · {displayCount(item.count, lang)}</option>)}</select></label>}
      <button type="submit">{pick('Покажи', 'Show')}</button>
    </form>
    <div className="planning-list-heading" role="status"><h2>{state.loading ? <><Loader2 size={18} className="animate-spin" aria-hidden="true" />{pick('Зареждане…', 'Loading…')}</> : data ? pick(`${displayCount(data.total, lang)} записа`, `${displayCount(data.total, lang)} records`) : ''}</h2>
      {filters.planning && onOpenMap && <button type="button" onClick={() => onOpenMap([filters.planning], filters.planning_since)}><MapPin size={15} aria-hidden="true" />{pick('На картата', 'Show on map')}</button>}</div>
    {state.error && <p role="alert">{pick('Записите не се заредиха. Опитайте отново след малко.', 'The records could not load. Please try again shortly.')}</p>}
    {data && !state.loading && data.total === 0 && <p>{pick('Няма записи по тези условия.', 'No records match these conditions.')}</p>}
    {data && <div className="planning-list-grid" aria-busy={state.loading}>{data.items.map((record, index) => <PlanningRecord key={`${record.url}-${index}`} record={record}>
      {record.plots.length > 0 ? <div className="planning-list-plots">{record.plots.slice(0, 6).map((plot) => plot.lat != null ? <button key={plot.cadastral_id} type="button" onClick={() => onOpenPlot(plot)}><MapPin size={12} aria-hidden="true" />{plot.cadastral_id}<ArrowUpRight size={12} aria-hidden="true" /></button> : <span key={plot.cadastral_id}>{plot.cadastral_id}</span>)}{record.plot_count > 6 && <small>{pick(`и още ${record.plot_count - 6}`, `and ${record.plot_count - 6} more`)}</small>}</div>
        : <small className="planning-list-unlinked">{pick('Без точен номер на имот', 'No exact plot number')}</small>}
    </PlanningRecord>)}</div>}
    {data && data.total > PAGE && <nav aria-label={pick('Страници', 'Pages')}><button type="button" disabled={state.loading || offset === 0} onClick={() => setOffset(offset - PAGE)}>{pick('Назад', 'Back')}</button><span>{offset + 1}–{Math.min(offset + PAGE, data.total)} {pick('от', 'of')} {displayCount(data.total, lang)}</span><button type="button" disabled={state.loading || offset + PAGE >= data.total} onClick={() => setOffset(offset + PAGE)}>{pick('Напред', 'Next')}</button></nav>}
  </div>;
}
