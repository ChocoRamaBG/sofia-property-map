import React, { useEffect, useId, useRef, useState } from 'react';
import { ArrowRight, ChevronDown, HardHat, RotateCcw, X } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { REGISTER_COLORS, displayCount, displayDate } from '@/lib/registerUi';
import { activeFilterCount, invalidFilterArea } from '@/lib/propertyFilters';
import { CITY } from '@/lib/city';
import { factOption, scaleForFacts } from '@/lib/documentFacts';
import FactFilters from './FactFilters';
import PlanningFilters from './PlanningFilters';
import './RegisterFilters.css';

// Every city shows the same rows in the same order. A register that a city does
// not publish stays visible and says so, instead of changing the layout.
const DOCUMENTS = [
  ['building_permits', 'Разрешение за строеж', 'Building permit'],
  ['exploitation_certificates', 'Акт 16', 'Act 16'],
  ['projecting_visas', 'Виза за проектиране', 'Design visa'],
];
const AVAILABLE = DOCUMENTS.map(([type]) => type).filter((type) => CITY.registers.includes(type));
// Quick choices count back from the newest document of the register.
const QUICK_MONTHS = [6, 12, 36, 60];
// Stages before Act 16. They hold for every year and every new publication.
const STAGES = [
  ['permit', 'С разрешение', 'With a permit', { recordTypes: ['building_permits'], excludeTypes: ['exploitation_certificates'] }],
  ['visa', 'Само с виза', 'Only a visa', { recordTypes: ['projecting_visas'], excludeTypes: ['exploitation_certificates', 'building_permits'] }],
  ['both', 'И двете', 'Either one', { recordTypes: ['building_permits', 'projecting_visas'], excludeTypes: ['exploitation_certificates'], match: 'any' }],
];
const SCALES = [
  ['large', 'Големи сгради', 'Large buildings', 'Блокове, офиси, хотели, складове, надстройки и обновяване на цяла сграда.', 'Apartment blocks, offices, hotels, warehouses, added floors and whole-building renovation.'],
  ['whole', 'И къщи', 'And houses', 'Всички цели сгради, включително еднофамилни къщи и вили.', 'All complete buildings, including single-family houses and villas.'],
  ['', 'Всичко', 'Everything', 'Включва и кабели, фотоволтаици, огради, гаражи и ремонти на апартаменти.', 'Also includes cables, solar panels, fences, garages and apartment refits.'],
];
const KINDS = { housing: ['Жилища', 'Housing'], business: ['Търговия, офиси, хотели', 'Shops, offices, hotels'], infrastructure: ['Инфраструктура', 'Infrastructure'], public: ['Обществени сгради', 'Public buildings'], parking: ['С гаражи или паркинг', 'With garages or parking'] };
const NO_DATES = { from: '', to: '' };
const CADASTRAL_FACETS = [
  // A city without cadastral districts has one source, so the choice would do nothing.
  ...(CITY.key === 'sofia' ? [{ field: 'cadastreDistricts', options: 'districts', bg: 'Район', en: 'District' }] : []),
  { field: 'cadastrePurposes', options: 'purposes', bg: 'Предназначение', en: 'Purpose' },
  { field: 'cadastreUses', options: 'uses', bg: 'Начин на ползване', en: 'Land use' },
  { field: 'cadastrePropertyTypes', options: 'property_types', bg: 'Собственост', en: 'Ownership' },
];

/** Count back from the newest published document, not from today: the registers
 * are published with a delay and a recent calendar period can still be empty. */
function monthsBefore(value, months) {
  const [year, month, day] = value.split('-').map(Number);
  const target = new Date(Date.UTC(year, month - 1 - months, 1));
  const lastDay = new Date(Date.UTC(target.getUTCFullYear(), target.getUTCMonth() + 1, 0)).getUTCDate();
  target.setUTCDate(Math.min(day, lastDay));
  return target.toISOString().slice(0, 10);
}
const registerDate = (options, type, edge) => {
  const value = options?.document_date_ranges?.[type]?.[edge];
  return /^\d{4}-\d{2}-\d{2}$/.test(value || '') ? value : '';
};

function useActiveDisclosure(activeKey) {
  const ref = useRef(null);
  useEffect(() => { if (activeKey && ref.current) ref.current.open = true; }, [activeKey]);
  return ref;
}

function cadastralOptionLabel(option) {
  return String(option?.label_bg || option?.label || option?.key || '');
}


function CadastralFacetSelect({ id, label, selected, options, available, onChange, t, lang }) {
  const [search, setSearch] = useState('');
  const disclosure = useActiveDisclosure(selected.join('|'));
  const query = search.trim().toLocaleLowerCase('bg-BG');
  const visible = [...options].sort((left, right) => cadastralOptionLabel(left).localeCompare(cadastralOptionLabel(right), 'bg-BG', { numeric: true })
    || String(left.code ?? '').localeCompare(String(right.code ?? ''), 'bg-BG', { numeric: true })
    || String(left.key).localeCompare(String(right.key), 'bg-BG', { numeric: true }))
    .filter((option) => !query || `${cadastralOptionLabel(option)} ${option.code ?? ''} ${option.key}`.toLocaleLowerCase('bg-BG').includes(query));
  const limitReached = selected.length >= 100;
  const toggle = (key) => onChange(selected.includes(key) ? selected.filter((item) => item !== key) : limitReached ? selected : [...selected, key]);
  return <details ref={disclosure} className={'cadastre-filter-select ' + (selected.length ? 'is-active ' : '') + (!available ? 'is-unavailable' : '')} onToggle={(event) => { if (!event.currentTarget.open) setSearch(''); }}>
    <summary id={id + '-heading'} className="cadastre-filter-summary" aria-disabled={!available || undefined} onClick={(event) => { if (!available) event.preventDefault(); }}><span>{label}</span><small>{selected.length ? t('filter.cadastreSelected', { n: selected.length }) : t('filter.cadastreAny')}</small><ChevronDown size={15} aria-hidden="true" /></summary>
    <div className="cadastre-filter-panel">
      <label className="cadastre-filter-search" htmlFor={id + '-search'}><span className="sr-only">{t('filter.cadastreSearch', { field: label })}</span><input id={id + '-search'} type="search" autoComplete="off" placeholder={t('filter.cadastreSearchPlaceholder')} value={search} disabled={!available} onChange={(event) => setSearch(event.target.value)} /></label>
      {selected.length > 0 && <button type="button" className="cadastre-filter-clear" onClick={() => onChange([])} aria-label={t('filter.cadastreClearField', { field: label })}>{t('filter.cadastreClearSelection')}</button>}
      {limitReached && <p className="filter-field-help">{t('filter.cadastreSelectionLimit')}</p>}
      <div className="cadastre-filter-options" role="group" aria-labelledby={id + '-heading'}>{visible.map((option) => <label className={'cadastre-filter-option ' + (selected.includes(String(option.key)) ? 'is-active' : '')} key={option.key}>
        <input type="checkbox" checked={selected.includes(String(option.key))} disabled={!available || (limitReached && !selected.includes(String(option.key)))} onChange={() => toggle(String(option.key))} />
        <span className="cadastre-filter-option-label"><span>{cadastralOptionLabel(option)}</span>{option.code !== null && option.code !== undefined && String(option.code) !== '' && <small>{t('filter.cadastreCode', { code: option.code })}</small>}</span>
        {option.count != null && <span className="filter-count" title={t('filter.cadastreCountHint')}>{displayCount(option.count, lang)}</span>}
      </label>)}</div>
      {visible.length === 0 && <p className="cadastre-filter-empty">{t('filter.cadastreNoOptions')}</p>}
    </div>
  </details>;
}

/** From and to are both chosen by the person. Years come from the register
 * itself, and exact dates start inside it, so nothing defaults to today. */
function DocumentPeriod({ id, label, range, earliest, latest, onChange }) {
  const { lang, pick } = useI18n();
  const wholeYears = (!range.from || range.from.endsWith('-01-01')) && (!range.to || range.to.endsWith('-12-31'));
  const [exact, setExact] = useState(false);
  const showExact = exact || !wholeYears || !latest;
  const invalid = Boolean(range.from && range.to && range.from > range.to);
  const newest = Number(latest.slice(0, 4)) || 0;
  const oldest = Math.max(1950, Math.min(newest, Number((earliest || latest).slice(0, 4)) || newest));
  const years = newest ? Array.from({ length: newest - oldest + 1 }, (_, index) => String(newest - index)) : [];
  // A year from an older link stays selectable although the register lacks it.
  const withYear = (year) => !year || years.includes(year) ? years : [...years, year].sort().reverse();
  const from = range.from.slice(0, 4), to = range.to.slice(0, 4);
  const setYears = (nextFrom, nextTo, changed) => {
    // Choosing a start after the end moves the other end along.
    if (nextFrom && nextTo && nextFrom > nextTo) { if (changed === 'from') nextTo = nextFrom; else nextFrom = nextTo; }
    onChange({ from: nextFrom && `${nextFrom}-01-01`, to: nextTo && `${nextTo}-12-31` });
  };
  const quick = latest ? QUICK_MONTHS.map((months) => ({ months, range: { from: monthsBefore(latest, months), to: latest } })) : [];
  return <div className="document-choice-period" role="group" aria-label={`${label} — ${pick('издадено през периода', 'issued in the period')}`}>
    <div className="document-period-heading"><span>{pick('Издадено', 'Issued')}</span>
      {latest && <button type="button" onClick={() => {
        if (showExact) { setExact(false); if (!wholeYears) setYears(from, to, 'from'); return; }
        setExact(true);
        if (!range.from && !range.to) onChange({ from: monthsBefore(latest, 12), to: latest });
      }}>{showExact ? pick('Избери по години', 'Choose by year') : pick('Точни дати', 'Exact dates')}</button>}</div>
    {showExact ? <div className="document-choice-dates">
      <label><span>{pick('От', 'From')}</span><input type="date" value={range.from} aria-label={`${label} — ${pick('от дата', 'from date')}`} aria-invalid={invalid || undefined} onChange={(event) => onChange({ ...range, from: event.target.value })} /></label>
      <label><span>{pick('До', 'To')}</span><input type="date" value={range.to} aria-label={`${label} — ${pick('до дата', 'to date')}`} aria-invalid={invalid || undefined} onChange={(event) => onChange({ ...range, to: event.target.value })} /></label>
    </div> : <div className="document-choice-dates">
      <label><span>{pick('От', 'From')}</span><select id={`${id}-from`} value={from} aria-label={`${label} — ${pick('от година', 'from year')}`} onChange={(event) => setYears(event.target.value, to, 'from')}>
        <option value="">{pick('началото', 'the start')}</option>{withYear(from).map((year) => <option key={year} value={year}>{year}</option>)}</select></label>
      <label><span>{pick('До', 'To')}</span><select id={`${id}-to`} value={to} aria-label={`${label} — ${pick('до година', 'to year')}`} onChange={(event) => setYears(from, event.target.value, 'to')}>
        <option value="">{pick('най-новото', 'the newest')}</option>{withYear(to).map((year) => <option key={year} value={year}>{year}</option>)}</select></label>
    </div>}
    {quick.length > 0 && <div className="document-period-quick">
      <button type="button" aria-pressed={!range.from && !range.to} onClick={() => { setExact(false); onChange(NO_DATES); }}>{pick('Всички', 'All')}</button>
      {quick.map(({ months, range: next }) => <button type="button" key={months} aria-pressed={range.from === next.from && (!range.to || range.to === next.to)} onClick={() => { setExact(false); onChange(next); }}>{months < 12 ? pick(`${months} месеца`, `${months} months`) : months === 12 ? pick('1 година', '1 year') : pick(`${months / 12} години`, `${months / 12} years`)}</button>)}
    </div>}
    {invalid && <p className="property-filters-error" role="alert">{pick('Началната дата трябва да е преди крайната.', 'The start date must be before the end date.')}</p>}
    {latest && <small>{pick(`Най-новото в регистъра: ${displayDate(latest, lang)}`, `Newest in the register: ${displayDate(latest, lang)}`)}</small>}
  </div>;
}

export default function RegisterFilters({ value: filters, onChange, options, planning, onOpenPermitList }) {
  const { t, lang, pick } = useI18n();
  const id = useId();
  const noRecords = filters.recordTypes.includes('no_records');
  const stateOf = (type) => noRecords || filters.excludeTypes.includes(type) ? 'without' : filters.recordTypes.includes(type) ? 'with' : 'any';
  const cadastralCount = CADASTRAL_FACETS.filter(({ field }) => filters[field].length > 0).length;
  const moreDisclosure = useActiveDisclosure(cadastralCount ? JSON.stringify(CADASTRAL_FACETS.map(({ field }) => filters[field])) : '');
  const activeCount = activeFilterCount(filters);
  const cadastralOptions = options?.cadastre;
  const cadastralAvailable = cadastralOptions?.available === true;
  const documentsAvailable = options?.available === true;
  const scaleAvailable = options?.project_scales?.length > 0;
  const areaAvailable = options?.parcel_area?.available === true;
  const areaError = invalidFilterArea(filters);
  const measurable = (type) => type === 'building_permits' || type === 'exploitation_certificates';
  const sizeMatters = scaleAvailable && filters.recordTypes.some(measurable);
  const update = (patch) => onChange({ ...filters, ...patch });

  /** Rows combine with "and": each one narrows the same plot. */
  const setDocuments = (states, dates = {}) => {
    const next = Object.fromEntries(AVAILABLE.map((type) => [type, states[type] ?? stateOf(type)]));
    const required = AVAILABLE.filter((type) => next[type] === 'with');
    // Asking for a document means asking for real buildings, until the person
    // widens it. A design visa states no description, so it has no size.
    const scale = !scaleAvailable || !required.some(measurable) ? '' : filters.recordTypes.some(measurable) ? filters.scale : 'large';
    const sameDocuments = AVAILABLE.every((type) => next[type] === stateOf(type));
    const facts = filters.facts.filter((key) => !required.length || factOption(key).group.sources.some((source) => required.includes(source)));
    update({ scale, facts,
      recordTypes: required, excludeTypes: AVAILABLE.filter((type) => next[type] === 'without'), match: sameDocuments ? filters.match : 'all',
      documentDates: Object.fromEntries(Object.keys(filters.documentDates).map((type) => [type, required.includes(type) ? dates[type] ?? filters.documentDates[type] : NO_DATES])),
      dateFrom: '', dateTo: '',
    });
  };

  const sameTypes = (left, right) => left.length === right.length && left.every((type) => right.includes(type));
  const stage = STAGES.find(([, , , documents]) => sameTypes(filters.recordTypes, documents.recordTypes) && sameTypes(filters.excludeTypes, documents.excludeTypes)
    && (documents.recordTypes.length === 1 || filters.match === 'any'))?.[0];
  const setStage = (key) => {
    const documents = STAGES.find(([name]) => name === key)[3];
    update({ match: 'all', ...documents, facts: filters.facts.filter((key) => factOption(key).group.sources.some((source) => documents.recordTypes.includes(source))), dateFrom: '', dateTo: '',
      scale: !scaleAvailable || !documents.recordTypes.some(measurable) ? '' : stage && sizeMatters ? filters.scale : 'large',
      documentDates: Object.fromEntries(Object.keys(filters.documentDates).map((type) => [type, stage && documents.recordTypes.includes(type) ? filters.documentDates[type] : NO_DATES])) });
  };
  const toggleUpcoming = () => stage ? setDocuments(Object.fromEntries(AVAILABLE.map((type) => [type, 'any']))) : setStage('permit');
  const visasAvailable = AVAILABLE.includes('projecting_visas');

  const factGroups = (options?.fact_groups || []).filter((group) => !filters.recordTypes.length || group.sources.some((source) => filters.recordTypes.includes(source)));
  /** "New building" asks about something still to be built. Without a chosen
   * document it would also find finished buildings through their Act 16, so the
   * first choice switches on a stage; it stays visible and can be changed. */
  const setFacts = (facts) => {
    const unasked = facts.length > filters.facts.length && !filters.recordTypes.length && !filters.excludeTypes.length;
    if (!unasked) { update({ facts, scale: scaleForFacts(facts, filters.scale) }); return; }
    const documents = STAGES.find(([key]) => key === (factOption(facts.at(-1)).group.sources.includes('building_permits') ? 'permit' : 'visa'))[3];
    update({ ...documents, facts, scale: documents.recordTypes.some(measurable) ? scaleForFacts(facts, scaleAvailable ? 'large' : '') : '' });
  };
  const descriptions = (options?.description_tags || []).map((item) => ({ key: item.key, label: KINDS[item.key]?.[lang === 'bg' ? 0 : 1] || item.key }));
  // Conditions that arrive with an older link or from the document list have no
  // control of their own here, so they stay visible and removable.
  const carried = [
    ...(filters.district ? [{ key: 'district', label: t('filter.districtChip', { district: (options?.districts || []).find((item) => (item.key ?? item) === filters.district)?.label || filters.district }), remove: () => update({ district: '' }) }] : []),
    ...(filters.dateFrom || filters.dateTo ? [{ key: 'dates', label: `${pick('Документи', 'Documents')}: ${filters.dateFrom ? displayDate(filters.dateFrom, lang) : '…'} – ${filters.dateTo ? displayDate(filters.dateTo, lang) : '…'}`, remove: () => update({ dateFrom: '', dateTo: '' }) }] : []),
    ...(filters.hasAddress ? [{ key: 'address', label: t('filter.addressChip'), remove: () => update({ hasAddress: false }) }] : []),
  ];
  const withoutAct = stateOf('exploitation_certificates') === 'without';

  return <section className="property-filters" aria-labelledby={id + '-heading'}>
    <div className="property-filters-heading">
      <h2 id={id + '-heading'}>{pick('Филтри', 'Filters')}</h2>
      {activeCount > 0 && <button type="button" onClick={() => onChange({})}><RotateCcw size={13} aria-hidden="true" />{pick('Изчисти', 'Clear')}</button>}
    </div>

    <div className={`upcoming${stage ? ' is-on' : ''}`}>
      <button type="button" className="upcoming-shortcut" aria-pressed={Boolean(stage)} disabled={!documentsAvailable} onClick={toggleUpcoming}>
        <HardHat size={20} aria-hidden="true" />
        <span><strong>{pick('Предстоящи строежи', 'Upcoming construction')}</strong><small>{pick('Всички години, без Акт 16', 'All years, no Act 16')}</small></span>
        <i aria-hidden="true" />
      </button>
      {stage && visasAvailable && <div className="document-choice-states upcoming-stages" role="radiogroup" aria-label={pick('Етап на строежа', 'Stage of the project')}>{STAGES.map(([key, bg, en]) => <label key={key} data-state="scale"><input type="radio" name={id + '-stage'} checked={stage === key} onChange={() => setStage(key)} /><span>{pick(bg, en)}</span></label>)}</div>}
      {stage && stage !== 'permit' && <p className="property-filters-note">{stage === 'both' && pick('Имоти с разрешение или с виза. ', 'Plots with either a permit or a visa. ')}{pick('Визата е ранен етап: проектът още се подготвя. Регистърът не посочва какво ще се строи, затова визите се показват без оглед на мащаба.', 'A visa is an early stage: the project is still being prepared. The register does not say what will be built, so visas are shown whatever their size.')}</p>}
    </div>

    {carried.length > 0 && <div className="carried-conditions">{carried.map((chip) => <button type="button" key={chip.key} onClick={chip.remove} aria-label={t('filter.remove', { filter: chip.label })}>{chip.label}<X size={13} aria-hidden="true" /></button>)}</div>}

    <div className="property-filters-group" role="group" aria-labelledby={id + '-documents'}>
      <h3 id={id + '-documents'}>{pick('Документи на имота', 'Documents of the plot')}</h3>
      {DOCUMENTS.map(([type, bg, en]) => {
        const label = pick(bg, en);
        const published = AVAILABLE.includes(type);
        const state = published ? stateOf(type) : 'any';
        return <div key={type} className={`document-choice${published ? '' : ' is-unpublished'}`} style={{ '--document-color': REGISTER_COLORS[type] }}>
          <div className="document-choice-row">
            <span className="document-choice-label" id={`${id}-${type}`}>{label}</span>
            {published ? <div className="document-choice-states" role="radiogroup" aria-labelledby={`${id}-${type}`}>
              {[['any', pick('Всички', 'Any')], ['with', pick('Има', 'Has')], ['without', pick('Няма', 'Lacks')]].map(([option, text]) => <label key={option} data-state={option}>
                <input type="radio" name={`${id}-${type}`} checked={state === option} disabled={!documentsAvailable} onChange={() => setDocuments({ [type]: option })} /><span>{text}</span>
              </label>)}
            </div> : <span className="document-choice-missing">{pick(`Няма данни за ${CITY.bg}`, `No data for ${CITY.en}`)}</span>}
          </div>
          {state === 'with' && <DocumentPeriod id={`${id}-${type}-period`} label={label} range={filters.documentDates[type]} earliest={registerDate(options, type, 'date_min')} latest={registerDate(options, type, 'date_max')} onChange={(range) => setDocuments({}, { [type]: range })} />}
        </div>;
      })}
      {withoutAct && <p className="property-filters-note">{pick('Акт 16 за кабел, ограда или по-стара сграда не скрива имота. Без Акт 16 не означава сигурно, че не е построено, особено при стари разрешения. Най-големите сгради се въвеждат с разрешение от ДНСК, което не е в общинския регистър. За по-сигурни резултати изберете последните 3 години.', 'An Act 16 for a cable, a fence or an older building does not hide the plot. No Act 16 does not prove that nothing is built, especially for old permits. The largest buildings are approved by the state inspectorate (DNSK), outside the municipal register. For more certain results choose the last 3 years.')}</p>}
      {stateOf('building_permits') === 'with' && onOpenPermitList && <button type="button" className="permit-list-link" onClick={() => onOpenPermitList({ from: filters.documentDates.building_permits.from, to: filters.documentDates.building_permits.to, scale: filters.scale, facts: filters.facts.filter((key) => factOption(key).group.sources.includes('building_permits')) })}>{pick('Виж разрешенията като списък', 'See the permits as a list')}<ArrowRight size={14} aria-hidden="true" /></button>}
    </div>

    {sizeMatters && <div className="property-filters-group">
      <h3 id={id + '-scale'}>{pick('Мащаб на строежа', 'Project size')}</h3>
      <div className="document-choice-states project-scale" role="radiogroup" aria-labelledby={id + '-scale'}>{SCALES.map(([value, bg, en]) => <label key={value} data-state="scale"><input type="radio" name={id + '-scale'} checked={filters.scale === value} onChange={() => update({ scale: value })} /><span>{pick(bg, en)}</span></label>)}</div>
      <p className="property-filters-note">{pick(...SCALES.find(([value]) => value === filters.scale).slice(3))}</p>
    </div>}

    {factGroups.length > 0 && !noRecords && <FactFilters groups={factGroups} selected={filters.facts} onChange={setFacts} />}
    {planning?.available && <PlanningFilters groups={planning.groups} filters={filters} onChange={update} />}
    {(!options?.fact_groups?.length || filters.descriptionTag) && <div className="property-filters-group">
      <h3><label htmlFor={id + '-kind'}>{pick('Вид строеж', 'Kind of project')}</label></h3>
      <select id={id + '-kind'} value={filters.descriptionTag} disabled={!documentsAvailable || (noRecords && !filters.descriptionTag)} onChange={(event) => update({ descriptionTag: event.target.value })}><option value="">{pick('Всички', 'Any')}</option>{descriptions.map((item) => <option key={item.key} value={item.key}>{item.label}</option>)}</select>
    </div>}

    <div className="property-filters-group" role="group" aria-labelledby={id + '-area'}>
      <h3 id={id + '-area'}>{pick('Площ на терена, м²', 'Land area, m²')}</h3>
      <div className="property-filters-pair">
        <input type="number" min="0" max="1000000000" step="any" inputMode="decimal" placeholder={pick('От', 'From')} aria-label={t('filter.areaMin')} disabled={!areaAvailable} value={filters.areaMin} aria-invalid={areaError || undefined} onChange={(event) => update({ areaMin: event.target.value })} />
        <input type="number" min="0" max="1000000000" step="any" inputMode="decimal" placeholder={pick('До', 'To')} aria-label={t('filter.areaMax')} disabled={!areaAvailable} value={filters.areaMax} aria-invalid={areaError || undefined} onChange={(event) => update({ areaMax: event.target.value })} />
      </div>
      {areaError && <p className="property-filters-error" role="alert">{t('filter.areaRangeError')}</p>}
    </div>

    <details className="property-filters-more" ref={moreDisclosure}>
      <summary><span>{pick('Още за терена', 'More about the land')}</span>{cadastralCount > 0 && <b>{cadastralCount}</b>}<ChevronDown size={17} aria-hidden="true" /></summary>
      {options && !cadastralAvailable && <p className="property-filters-note">{t('filter.cadastreUnavailable')}</p>}
      <div className="cadastre-filter-controls">{CADASTRAL_FACETS.map((facet) => <CadastralFacetSelect key={facet.field} id={id + '-' + facet.field} label={pick(facet.bg, facet.en)} selected={filters[facet.field]} options={Array.isArray(cadastralOptions?.[facet.options]) ? cadastralOptions[facet.options] : []} available={cadastralAvailable} onChange={(selected) => update({ [facet.field]: selected })} t={t} lang={lang} />)}</div>
    </details>

    <details className="property-filters-help">
      <summary>{pick('Откъде са данните и какво значат?', 'Where does the data come from?')}<ChevronDown size={14} aria-hidden="true" /></summary>
      <p>{pick('Документите са от публичните общински регистри, а имотите и площите — от кадастъра (АГКК). Показваме документ към имот само при точен кадастрален номер. Затова „Няма“ означава, че не е намерен свързан документ, а не че със сигурност не съществува.', 'Documents come from public municipal registers; plots and areas come from the cadastre (AGCC). A document is shown for a plot only with an exact cadastral number, so “Lacks” means no linked document was found, not that none exists.')}</p>
      <p>{pick('Видът и мащабът на строежа се определят по описанието в документа. Регистрите рядко посочват размер, затова „Жилищна сграда“ без уточнение се брои за голяма. Площта е на терена, не на сградата.', 'The kind and size of a project are read from its description. Registers rarely state a size, so “Residential building” without more detail counts as large. The area is of the land, not of the building.')}</p>
    </details>
  </section>;
}
