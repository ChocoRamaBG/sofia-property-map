import React, { useState } from 'react';
import { ArrowUpRight, ChevronDown, FileText, Map as MapIcon, TriangleAlert } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { displayDate } from '@/lib/registerUi';
import { isLimit, planningOption } from '@/lib/planning';
import './PlanningRecords.css';

const FIRST = 3;

/** One entry of a planning register, the same in the plot panel and in the list. */
export function PlanningRecord({ record, children }) {
  const { lang, pick } = useI18n();
  const known = planningOption(record.option);
  const area = record.area_m2 ? `${Math.round(record.area_m2).toLocaleString(lang === 'bg' ? 'bg-BG' : 'en-GB')} ${pick('м²', 'm²')}` : null;
  const rows = [
    [pick('Номер', 'Number'), record.number], [pick('Площ за отчуждаване', 'Area to expropriate'), area], [pick('За какво', 'Purpose'), [record.purpose, record.register === 'expropriation' && record.text].filter(Boolean).join(' · ')],
    [pick('Влязло в сила', 'In force since'), record.effective_at && displayDate(record.effective_at, lang)], [pick('Фирма', 'Company'), record.companies], [pick('Издател', 'Issuer'), record.issuer],
    [pick('Място', 'Location'), [record.district, record.place].filter(Boolean).join(', ')], [pick('Обхваща', 'Covers'), record.plot_count > 1 && pick(`${record.plot_count} имота`, `${record.plot_count} plots`)],
  ].filter(([, value]) => value);
  return <article className="planning-record" data-group={known?.group.key}>
    <header><span>{known ? pick(known.option.bg, known.option.en) : record.type}</span>{record.date && <time dateTime={record.date}>{displayDate(record.date, lang)}</time>}{record.contested && <em>{pick('Оспорена', 'Contested')}</em>}</header>
    <p>{record.register !== 'expropriation' && record.text ? record.text : record.type}</p>
    {rows.length > 0 && <dl>{rows.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>}
    {children}
    {(record.url || record.files.length > 0) && <div className="planning-links">{record.url && <a href={record.url} target="_blank" rel="noreferrer">{pick('Официална страница', 'Official page')}<ArrowUpRight size={13} aria-hidden="true" /></a>}{record.files.map((file) => <a key={file.url} href={file.url} target="_blank" rel="noreferrer"><FileText size={13} aria-hidden="true" />{file.label}</a>)}</div>}
  </article>;
}

/** Restrictions come before everything else: they can change a decision. */
export function PlanningLimits({ records }) {
  const { pick } = useI18n();
  const limits = (records || []).filter((record) => isLimit(record.option));
  if (!limits.length) return null;
  const names = [...new Set(limits.map((record) => record.option))].map(planningOption);
  return <details className="planning-limits">
    <summary><TriangleAlert size={18} aria-hidden="true" /><span><strong>{pick('Провери преди решение', 'Check before you decide')}</strong><small>{names.map(({ option }) => pick(option.bg, option.en)).join(' · ')}</small></span><ChevronDown size={17} aria-hidden="true" /></summary>
    {limits.map((record, index) => <PlanningRecord key={index} record={record} />)}
    <p>{pick('Записът показва какво е публикувала общината. Отчуждаването е предвиждане по плана, а заповед може вече да е изпълнена, отменена или обжалвана.', 'This is what the municipality published. Expropriation is an intention of the plan, and an order may already be carried out, revoked or appealed.')}</p>
  </details>;
}

/** Plans, applications, orders and other decisions about the plot, newest first. */
export default function PlanningRecords({ records }) {
  const { pick } = useI18n();
  const [all, setAll] = useState(false);
  if (!records) return null;
  const rows = records.filter((record) => !isLimit(record.option));
  return <section className="planning-records" aria-labelledby="planning-records-title">
    <h3 id="planning-records-title"><MapIcon size={16} aria-hidden="true" />{pick('Планове, заявления и решения', 'Plans, applications and decisions')}{rows.length > 0 && <span>{rows.length}</span>}</h3>
    {rows.length ? (all ? rows : rows.slice(0, FIRST)).map((record, index) => <PlanningRecord key={index} record={record} />) : <p>{pick('Няма публикувани планове, заявления или заповеди за точния номер на имота.', 'No plans, applications or orders are published for this exact plot number.')}</p>}
    {rows.length > FIRST && <button type="button" aria-expanded={all} onClick={() => setAll(!all)}>{all ? pick('Покажи по-малко', 'Show fewer') : pick(`Покажи всички ${rows.length}`, `Show all ${rows.length}`)}<ChevronDown size={15} aria-hidden="true" /></button>}
  </section>;
}
