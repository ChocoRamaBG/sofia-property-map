import React, { useEffect, useState } from 'react';
import { ArrowRight, ExternalLink, Loader2 } from 'lucide-react';
import { realEstateApi } from '@/api/realEstateApi';
import { CITY } from '@/lib/city';
import { useI18n } from '@/lib/i18n';
import { displayCount, displayDate, REGISTER_COLORS } from '@/lib/registerUi';
import './RegistersOverview.css';

const NAMES = {
  building_permits: ['Разрешения за строеж', 'Building permits', 'Какво е разрешено да се строи и кога разрешението е влязло в сила.', 'What may be built, and when the permit entered into force.'],
  projecting_visas: ['Визи за проектиране', 'Design visas', 'Най-ранният етап: имоти, за които се подготвя проект.', 'The earliest stage: plots for which a project is being prepared.'],
  exploitation_certificates: ['Акт 16 (удостоверения)', 'Act 16 (certificates)', 'Завършени строежи, въведени в експлоатация от общината.', 'Finished projects put into use by the municipality.'],
  exploitation_certificates_legacy: ['Акт 16 — архив', 'Act 16 — archive', 'Стар регистър на въведените в експлоатация строежи.', 'An older register of projects put into use.'],
};
const ORDER = Object.keys(NAMES);
const PLANS = {
  plans: ['Най-ранните знаци: поискани визи, искания за нов план (ПУП) и планове в процедура.', 'The earliest signs: requested visas, requests for a new plan and plans in procedure.'],
  orders: ['Заповеди, с които се разрешава, одобрява, изменя или отказва план.', 'Orders that allow, approve, amend or refuse a plan.'],
  change: ['Например ателие в жилище или магазин в офис.', 'For example a studio into a home or a shop into an office.'],
  reports: ['Проекти, които се внасят за решение от общинския съвет.', 'Projects submitted for a decision by the municipal council.'],
  control: ['Заповеди за премахване, спиране или обезопасяване на строежи. Глобите не се показват.', 'Orders to remove, stop or secure structures. Fines are not shown.'],
  'burgas-plans': ['Обявени проекти за ПУП и издадени визи за проектиране.', 'Announced plan projects and issued design visas.'],
  'burgas-orders': ['Заповеди и решения, с които се разрешава, одобрява, изменя или отказва план.', 'Orders and decisions that allow, approve, amend or refuse a plan.'],
  'burgas-control': ['Обявени заповеди за премахване и проверки на опасни строежи.', 'Announced removal orders and inspections of dangerous buildings.'],
  'pleven-plans': ['Решения, с които общината разрешава да се изработи нов план или изменение.', 'Decisions that allow a new or amended plan to be drafted.'],
  'pleven-orders': ['Заповеди, с които е одобрен план или изменение.', 'Orders that approve a plan or an amendment.'],
  passports: ['Паспорти на построени сгради и съоръжения.', 'Passports of completed buildings and structures.'],
  kiosks: ['Разрешени павилиони, автомати и други преместваеми обекти.', 'Permitted kiosks, vending machines and other movable objects.'],
  expropriation: ['Имоти, които планът предвижда за улици, паркове, училища и други общински нужди.', 'Plots that the plan intends for streets, parks, schools and other public needs.'],
};

/** What each published register contains, how complete it is and how to open it. */
export default function RegistersOverview({ onShow, onShowPlans }) {
  const { lang, pick } = useI18n();
  const [state, setState] = useState({ meta: null, error: false });
  useEffect(() => {
    let active = true;
    realEstateApi.meta().then((meta) => { if (active) setState({ meta, error: false }); }).catch(() => { if (active) setState({ meta: null, error: true }); });
    return () => { active = false; };
  }, []);
  if (state.error) return <p className="registers-message" role="alert">{pick('Данните за регистрите не се заредиха. Опитайте отново след малко.', 'The register details could not load. Please try again shortly.')}</p>;
  if (!state.meta) return <p className="registers-message" role="status"><Loader2 size={20} className="animate-spin" aria-hidden="true" />{pick('Зареждане на регистрите…', 'Loading the registers…')}</p>;
  const rows = [...(state.meta.filter_options?.registers || [])].sort((a, b) => ORDER.indexOf(a.code) - ORDER.indexOf(b.code));
  const missing = ['projecting_visas'].filter((code) => !CITY.registers.includes(code));
  const share = (value, total) => { const percent = total ? value / total * 100 : 0; return percent > 0 && percent < 1 ? '<1%' : percent < 100 && percent > 99 ? '99%' : `${Math.round(percent)}%`; };
  return <div className="registers">
    <p className="registers-intro">{pick(`Всички регистри за ${CITY.bg}, които сайтът чете, и какво посочват документите в тях.`, `Every register for ${CITY.en} that this site reads, and what its documents state.`)}</p>
    {!rows.length && <p className="registers-message">{pick('Подробностите за регистрите още не са публикувани.', 'The register details have not been published yet.')}</p>}
    <div className="registers-grid">{rows.map((row) => {
      const names = NAMES[row.code] || [row.code, row.code, '', ''];
      const source = (state.meta.imports || []).find((item) => item.source_code === row.code && item.source_url);
      return <article key={row.code} style={{ '--register-color': REGISTER_COLORS[row.code] || '#477564' }}>
        <h2>{pick(names[0], names[1])}</h2>
        <p>{pick(names[2], names[3])}</p>
        <dl className="registers-numbers">
          <div><dt>{pick('Записи', 'Records')}</dt><dd>{displayCount(row.documents, lang)}</dd></div>
          <div><dt>{pick('С точен имот', 'With an exact plot')}</dt><dd>{share(row.linked, row.documents)}</dd></div>
          <div><dt>{pick('Период', 'Period')}</dt><dd>{row.date_max ? `${row.date_min.slice(0, 4)} – ${displayDate(row.date_max, lang)}` : pick('Не е посочен', 'Not stated')}</dd></div>
        </dl>
        <h3>{pick('Какво посочват документите', 'What the documents state')}</h3>
        <ul>{row.fields.map((field) => <li key={field.label_bg}><span>{lang === 'bg' ? field.label_bg : field.label_en}</span><i aria-hidden="true"><b style={{ width: `${field.document_count / row.documents * 100}%` }} /></i><em>{share(field.document_count, row.documents)}</em></li>)}</ul>
        <div className="registers-actions"><button type="button" onClick={() => onShow(row.code)}>{pick('Виж документите', 'See the documents')}<ArrowRight size={15} aria-hidden="true" /></button>{source && <a href={source.source_url} target="_blank" rel="noreferrer">{pick('Официален регистър', 'Official register')}<ExternalLink size={13} aria-hidden="true" /></a>}</div>
      </article>;
    })}</div>
    {state.meta.planning?.available && <>
      <h2 className="registers-subtitle">{pick('Планове, решения и ограничения', 'Plans, decisions and restrictions')}</h2>
      <div className="registers-grid">{state.meta.planning.registers.filter((row) => row.records > 0).map((row) => <article key={row.code} style={{ '--register-color': '#5a6fb0' }}>
        <h2>{pick(row.label_bg, row.label_en)}</h2>
        <p>{pick(...(PLANS[row.code === 'plans' || row.code === 'orders' || row.code === 'control' ? `${CITY.key}-${row.code}` : row.code] || PLANS[row.code] || ['', '']))}</p>
        <dl className="registers-numbers">
          <div><dt>{pick('Записи', 'Records')}</dt><dd>{displayCount(row.records, lang)}</dd></div>
          <div><dt>{pick('Имоти', 'Plots')}</dt><dd>{displayCount(row.plots, lang)}</dd></div>
          <div><dt>{pick('Период', 'Period')}</dt><dd>{row.date_max ? `${row.date_min.slice(0, 4)} – ${displayDate(row.date_max, lang)}` : pick('Не е посочен', 'Not stated')}</dd></div>
        </dl>
        <div className="registers-actions">{row.listed && <button type="button" onClick={() => onShowPlans(row.code)}>{pick('Виж записите', 'See the records')}<ArrowRight size={15} aria-hidden="true" /></button>}<a href={row.source_url} target="_blank" rel="noreferrer">{pick('Официален регистър', 'Official register')}<ExternalLink size={13} aria-hidden="true" /></a></div>
      </article>)}</div>
    </>}
    {missing.map((code) => <p className="registers-message" key={code}>{code === 'projecting_visas' && CITY.key === 'burgas' ? pick('Визи за проектиране: Бургас няма отделен регистър. Обявените визи са в „Проекти, визи и процедури“.', 'Design visas: Burgas has no separate register. The announced visas are under “Projects, visas and procedures”.') : pick(`${NAMES[code][0]}: ${CITY.bg} не публикува такъв регистър.`, `${NAMES[code][1]}: ${CITY.en} does not publish this register.`)}</p>)}
  </div>;
}
