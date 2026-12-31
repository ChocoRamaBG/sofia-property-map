import React from 'react';
import { ArrowUpRight, Building2, HardHat, Search, ShieldCheck } from 'lucide-react';
import { CITY } from '@/lib/city';
import { useI18n } from '@/lib/i18n';
import { officialPage } from '@/lib/planning';
import { displayDate, privateClients } from '@/lib/registerUi';
import PeopleAccess from './PeopleAccess';
import './DocumentCompanies.css';

const comparable = (value) => value.toLocaleLowerCase('bg').replace(/[„“"'\s]+/g, ' ').trim();
/** The register search compares plain text, so it needs the bare name. */
const searchable = (value) => (value.match(/„(.+?)“/)?.[1] || value).trim();
/** The company's own page when its UIC is certain, else the official search by name. */
function registerPage(register) {
  if (!register) return null;
  if (register.uic) return `https://portal.registryagency.bg/CR/Reports/ActiveConditionTabResult?uic=${register.uic}`;
  return `https://portal.registryagency.bg/CR/Reports/VerificationPersonOrg?${new URLSearchParams({ name: register.name, includeHistory: 'false', selectedSearchFilter: '1', type: '2', count: '0', page: '1', pageSize: '25' })}`;
}
const isSupervisor = (company) => company.label === 'Строителен надзор';

/** One row per company, with the date of the newest document that names it. */
function collect(sources, wanted) {
  const companies = new Map();
  for (const source of sources) for (const document of source.documents || []) for (const company of document.companies || []) {
    if (!wanted(company)) continue;
    const key = comparable(company.value);
    const known = companies.get(key);
    if (!known) companies.set(key, { ...company, date: document.issued_at || '' });
    else if ((document.issued_at || '') > known.date) known.date = document.issued_at;
  }
  return [...companies.values()].sort((a, b) => b.date.localeCompare(a.date));
}

/** Who builds and who supervises. Both roles are always listed, also when unknown. */
export default function DocumentCompanies({ sources, links, access, onAccessChange, onFindCompany, onOpenSource }) {
  const { lang, pick } = useI18n();
  const clients = collect(sources, (company) => !isSupervisor(company));
  const supervisors = collect(sources, isSupervisor);
  const permits = sources.filter((source) => source.code.startsWith('building_permits'));
  const hasCertificate = sources.some((source) => source.code.startsWith('exploitation_certificates') && source.documents?.length);
  // The permit with the most named persons: adding permits up would count people twice.
  const people = permits.flatMap((source) => (source.documents || []).map((document) => ({ code: source.code, page: officialPage(links, source.code, document.record_key), ...document.private_clients })))
    .sort((a, b) => (b.count || 0) - (a.count || 0) || Number(Boolean(b.stored)) - Number(Boolean(a.stored)) || Number(Boolean(b.withheld)) - Number(Boolean(a.withheld)))[0];
  const persons = privateClients(people, lang);
  // Each person once, with the newest document that names them.
  const names = new Map();
  for (const source of permits) for (const document of source.documents || []) for (const name of document.private_clients?.names || []) {
    const known = names.get(comparable(name));
    if (!known || (document.issued_at || '') > known.date) names.set(comparable(name), { name, date: document.issued_at || '', code: source.code, page: officialPage(links, source.code, document.record_key) });
  }
  const documentButton = (item, label) => (item.page ? <a href={item.page} target="_blank" rel="noreferrer" aria-label={label}>{pick('Към документа', 'See document')}<ArrowUpRight size={14} aria-hidden="true" /></a>
    : onOpenSource && <button type="button" onClick={() => onOpenSource(item.code)} aria-label={label}>{pick('Към документа', 'See document')}</button>);
  const noSupervisor = CITY.supervisors === false
    ? pick(`Община ${CITY.bg} не публикува тези данни.`, `${CITY.en} Municipality does not publish this.`)
    : hasCertificate ? pick('Не е посочен в Акт 16.', 'Not named in Act 16.')
      : pick('Още не е известен. Общината го публикува чак с Акт 16.', 'Not known yet. The municipality publishes it only with Act 16.');
  const row = (company) => <li key={company.value}>
    <div><strong>{company.value}</strong>
      {company.register?.uic && <small>{pick('ЕИК', 'UIC')} {company.register.uic}{company.register.seat && ` · ${company.register.seat}`}</small>}
      {company.date && <small>{pick('По документ от', 'In a document of')} {displayDate(company.date, lang)}</small>}
      {company.register && <a className="company-register-link" href={registerPage(company.register)} target="_blank" rel="noreferrer">{pick('Търговски регистър', 'Commercial Register')}<ArrowUpRight size={12} aria-hidden="true" /></a>}</div>
    {onFindCompany && <button type="button" onClick={() => onFindCompany(searchable(company.value))} aria-label={pick(`Покажи всички имоти с ${company.value}`, `Show all plots with ${company.value}`)}><Search size={14} aria-hidden="true" />{pick('Всички имоти', 'All plots')}</button>}
  </li>;
  return <section className="document-companies" aria-labelledby="document-companies-title">
    <h3 id="document-companies-title"><HardHat size={16} aria-hidden="true" />{pick('Кой строи и кой контролира', 'Who builds and who supervises')}</h3>
    <h4><Building2 size={14} aria-hidden="true" />{pick('Възложител', 'Client')}</h4>
    {clients.length > 0 || persons ? <ul>{clients.map(row)}{[...names.values()].map((person) => <li key={person.name}>
      <div><strong>{person.name}</strong><small>{pick('Частно лице', 'Private person')}</small>{person.date && <small>{pick('По документ от', 'In a document of')} {displayDate(person.date, lang)}</small>}</div>
      {documentButton(person, pick(`Отвори документа, в който е посочено лицето ${person.name}`, `Open the document that names ${person.name}`))}
    </li>)}{persons && names.size === 0 && <li>
      <div><strong>{clients.length > 0 ? pick(`и ${persons.toLocaleLowerCase('bg')}`, `and ${persons.toLowerCase()}`) : persons}</strong><small>{people.count || people.stored ? pick('Имената са в официалния документ', 'The names are in the official document') : pick(`Сайтът не пази имена за ${CITY.bg}. Паролата не ги показва.`, `The site keeps no names for ${CITY.en}. The password does not show them.`)}</small></div>
      {documentButton(people)}
    </li>}</ul> : <p>{pick('Не е посочен в наличните документи.', 'Not named in the available documents.')}</p>}
    {(people?.count > 0 || people?.stored) && onAccessChange && <PeopleAccess access={access} onChange={onAccessChange} />}
    <h4><ShieldCheck size={14} aria-hidden="true" />{pick('Строителен надзор', 'Construction supervision')}</h4>
    {supervisors.length > 0 ? <ul>{supervisors.map(row)}</ul> : <p>{noSupervisor}</p>}
    <p className="document-companies-note">{pick('Фирмата, която изпълнява строежа, не се публикува в тези регистри.', 'These registers do not publish the company that carries out the works.')}</p>
  </section>;
}
