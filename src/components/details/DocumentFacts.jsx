import React from 'react';
import { useI18n } from '@/lib/i18n';
import { FACT_NUMBERS, factOption } from '@/lib/documentFacts';
import './DocumentFacts.css';

// These options only repeat a number or date that is already shown in full.
const REPEATED = ['gross', 'floors', 'force'];

/** What one register document states, as short facts instead of raw text. */
export default function DocumentFacts({ facts, extra = [] }) {
  const { lang, pick } = useI18n();
  const labels = (facts?.keys || []).map(factOption).filter((item) => item && !REPEATED.includes(item.group.key));
  const numbers = FACT_NUMBERS.filter(({ key }) => typeof facts?.numbers?.[key] === 'number').map(({ key, bg, en, unit }) => [
    pick(bg, en), `${new Intl.NumberFormat(lang === 'bg' ? 'bg-BG' : 'en-GB', { maximumFractionDigits: 2 }).format(facts.numbers[key])}${unit ? ` ${lang === 'en' ? unit.replace('м', 'm') : unit}` : ''}`]);
  const rows = [...numbers, ...extra.filter(([, value]) => value)];
  if (!labels.length && !rows.length) return null;
  return <div className="document-facts">
    {labels.length > 0 && <ul aria-label={pick('Какво посочва документът', 'What the document states')}>{labels.map(({ group, option }) => <li key={option.key} title={pick(group.bg, group.en)}>{group.key === 'client' ? `${pick(group.bg, group.en)}: ${pick(option.bg, option.en).toLocaleLowerCase()}` : pick(option.bg, option.en)}</li>)}</ul>}
    {rows.length > 0 && <dl>{rows.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>}
  </div>;
}
