import React from 'react';
import { Building2, Search } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { displayDate } from '@/lib/registerUi';
import './DocumentCompanies.css';

const ROLES = { 'Възложител': 'Client', 'Инвеститор': 'Investor', 'Строителен надзор': 'Construction supervision' };
const comparable = (value) => value.toLocaleLowerCase('bg').replace(/[„“"'\s]+/g, ' ').trim();
/** The register search compares plain text, so it needs the bare name. */
const searchable = (value) => (value.match(/„(.+?)“/)?.[1] || value).trim();

/** Companies stated in this plot's documents, one row per company and role. */
export default function DocumentCompanies({ sources, onFindCompany }) {
  const { lang, pick } = useI18n();
  const companies = new Map();
  for (const source of sources) for (const document of source.documents || []) for (const company of document.companies || []) {
    const key = `${company.label}|${comparable(company.value)}`;
    const known = companies.get(key);
    if (!known) companies.set(key, { ...company, date: document.issued_at || '' });
    else if ((document.issued_at || '') > known.date) known.date = document.issued_at;
  }
  const rows = [...companies.values()].sort((a, b) => Object.keys(ROLES).indexOf(a.label) - Object.keys(ROLES).indexOf(b.label) || b.date.localeCompare(a.date));
  return <section className="document-companies" aria-labelledby="document-companies-title">
    <h3 id="document-companies-title"><Building2 size={16} aria-hidden="true" />{pick('Фирми по документите', 'Companies in the documents')}</h3>
    {rows.length > 0 ? <ul>{rows.map((company) => <li key={company.label + company.value}>
      <div><small>{lang === 'bg' ? company.label : ROLES[company.label] || company.label}{company.date && ` · ${displayDate(company.date, lang)}`}</small><strong>{company.value}</strong></div>
      {onFindCompany && <button type="button" onClick={() => onFindCompany(searchable(company.value))} aria-label={pick(`Покажи всички имоти с ${company.value}`, `Show all plots with ${company.value}`)}><Search size={14} aria-hidden="true" />{pick('Всички имоти', 'All plots')}</button>}
    </li>)}</ul> : <p>{pick('В свързаните документи няма посочена фирма.', 'The linked documents do not name a company.')}</p>}
    {rows.length > 0 && <p>{pick('Възложителят идва от разрешението, а надзорът — от Акт 16. Фирмата строител не се публикува в тези регистри.', 'The client comes from the permit and the supervisor from Act 16. These registers do not publish the building contractor.')}</p>}
  </section>;
}
