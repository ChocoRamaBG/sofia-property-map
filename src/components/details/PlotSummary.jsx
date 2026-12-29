import React from 'react';
import { ChevronRight } from 'lucide-react';
import { CITY } from '@/lib/city';
import { useI18n } from '@/lib/i18n';
import { displayDate, REGISTER_COLORS } from '@/lib/registerUi';
import { factOption } from '@/lib/documentFacts';
import './PlotSummary.css';

const DOCUMENTS = [
  ['building_permits', 'Разрешение за строеж', 'Building permit'],
  ['exploitation_certificates', 'Акт 16', 'Act 16'],
  ['projecting_visas', 'Виза за проектиране', 'Design visa'],
];

/** The answer first: size, purpose and which documents exist, before any detail. */
export default function PlotSummary({ cadastre, sources, planning, onOpenSource }) {
  const { lang, pick } = useI18n();
  const area = cadastre?.status !== 'ambiguous' && typeof cadastre?.area_m2 === 'number' ? `${Math.round(cadastre.area_m2).toLocaleString(lang === 'bg' ? 'bg-BG' : 'en-GB')} ${pick('м²', 'm²')}` : null;
  const facts = [[pick('Площ на терена', 'Land area'), area], [pick('Предназначение', 'Purpose'), cadastre?.purpose], [pick('Ползване', 'Use'), cadastre?.use], [pick('Собственост', 'Ownership'), cadastre?.property_type]].filter(([, value]) => value);
  const rows = DOCUMENTS.map(([type, bg, en]) => {
    const linked = sources.filter((source) => source.code.startsWith(type) && source.documents?.length);
    const documents = linked.flatMap((source) => source.documents);
    // Say what the main document is about: a permit for a cable is no building.
    const work = factOption(documents[0]?.facts?.keys?.find((key) => key.startsWith('work-')))?.option;
    return { type, about: work && pick(work.bg, work.en), date: documents[0]?.issued_at, label: pick(bg, en), code: linked[0]?.code, count: documents.length, published: CITY.registers.includes(type) };
  });
  // Burgas announces visas as notices, not in a register of their own.
  const announced = (planning || []).find((record) => record.option === 'visa-issued');
  const showPlans = () => document.getElementById('planning-records-title')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  return <section className="plot-summary" aria-label={pick('Накратко за имота', 'Plot at a glance')}>
    {facts.length > 0 && <dl>{facts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>}
    <ul>{rows.map((row) => <li key={row.type}>
      {row.count ? <button type="button" onClick={() => onOpenSource(row.code)} style={{ '--document-color': REGISTER_COLORS[row.type] }}><i aria-hidden="true" /><span><strong>{row.label}</strong><small>{row.about && `${row.about} · `}{row.date ? displayDate(row.date, lang) : pick('Без посочена дата', 'No date stated')}{row.count > 1 && pick(` · ${row.count} документа`, ` · ${row.count} documents`)}</small></span><ChevronRight size={17} aria-hidden="true" /></button>
        : row.type === 'projecting_visas' && announced ? <button type="button" onClick={showPlans} style={{ '--document-color': REGISTER_COLORS[row.type] }}><i aria-hidden="true" /><span><strong>{row.label}</strong><small>{pick('По обява на общината', 'From a municipal notice')}{announced.date && ` · ${displayDate(announced.date, lang)}`}</small></span><ChevronRight size={17} aria-hidden="true" /></button>
        : <div><i aria-hidden="true" /><span>{row.label}</span><em>{row.published ? pick('Не е намерен', 'Not found') : pick(`Няма данни за ${CITY.bg}`, `No data for ${CITY.en}`)}</em></div>}
    </li>)}</ul>
    {!rows[1].count && <p>{pick('Липсата на Акт 16 тук не доказва, че няма построена сграда.', 'A missing Act 16 here does not prove that nothing is built.')}</p>}
  </section>;
}
