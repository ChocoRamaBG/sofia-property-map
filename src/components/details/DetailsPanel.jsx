import React, { useEffect, useRef, useState } from 'react';
import { ArrowDown, ArrowLeft, ArrowUpRight, Check, ChevronDown, Copy, FileText, Info, Link2, Loader2, MapPin, X, Star } from 'lucide-react';
import { CITY } from '@/lib/city';
import { useI18n } from '@/lib/i18n';
import { displayDate, fieldLabel, fieldValue, REGISTER_COLORS } from '@/lib/registerUi';
import { realEstateApi } from '@/api/realEstateApi';
import CadastralSummary from '@/components/details/CadastralSummary';
import '@/components/map/MyPlots.css';
import PlotSummary from './PlotSummary';
import DocumentCompanies from './DocumentCompanies';
import DocumentFacts from './DocumentFacts';
import PlanningRecords, { PlanningLimits } from './PlanningRecords';
import PlotAddress from './PlotAddress';
import { officialPage } from '@/lib/planning';
import { documentMatches, documentOrder, withoutRepeats } from '@/lib/documentFacts';
import DocumentTypeIcon from '@/components/DocumentTypeIcon';
import RegisteredBusinesses from './RegisteredBusinesses';
import ParcelCatalogueStatus from './ParcelCatalogueStatus';
import './DetailPanels.css';

const REGISTER_GROUPS = ['building_permits', 'projecting_visas', 'exploitation_certificates', 'exploitation_certificates_legacy'];
const SOURCE_ORDER = Object.fromEntries(REGISTER_GROUPS.map((code, index) => [code, index]));
const OVERVIEW_FIELDS = [
  { key: 'address', labels: ['адрес', 'address'] },
  { key: 'district', labels: ['район', 'district'] },
  { key: 'project', labels: ['обект', 'строеж', 'строеж / обект', 'строеж/обект', 'construction / project', 'project', 'object'] },
  { key: 'scope', labels: ['местоположение', 'обхват', 'обхват и идентификатори', 'scope and identifiers', 'scope', 'location'] },
];

function hasValue(value) {
  return value !== null && value !== undefined && String(value).trim() !== '';
}

function normalizeLabel(label) {
  return String(label).toLocaleLowerCase('bg-BG').replace(/\s+/g, ' ').trim();
}

function documentFieldValue(source, label, value, lang) {
  const normalized = normalizeLabel(fieldLabel(source.code, label, 'bg'));
  if (source.code === 'projecting_visas' && ['дата', 'влязъл в сила', 'влязло в сила на'].includes(normalized) && typeof value === 'number' && value > 20000 && value < 70000) {
    return displayDate(new Date(Date.UTC(1899, 11, 30) + value * 86400000).toISOString(), lang);
  }
  return fieldValue(source.code, label, value, lang);
}

function recordTitle(source, document, lang, t) {
  if (source.code === 'projecting_visas' && /^\d{5}$/.test(String(document.record_key || ''))) {
    const dateEntry = Object.entries(document.raw_fields || {}).find(([label, value]) => normalizeLabel(fieldLabel(source.code, label, 'bg')) === 'дата' && String(value) === String(document.record_key));
    if (dateEntry) return documentFieldValue(source, ...dateEntry, lang);
  }
  return document.record_key || t('panel.registerRecord');
}

function sourceLabel(source, lang) {
  return (lang === 'bg' ? source.label_bg : source.label_en) || source.label_bg || source.label_en || source.code;
}

function sourceShortLabel(source, lang, t) {
  const key = `panel.sourceShort.${source.code}`;
  const label = t(key);
  return label === key ? sourceLabel(source, lang) : label;
}

function sourceColor(code) {
  const baseCode = REGISTER_GROUPS.find((group) => code === group || code.startsWith(`${group}_`));
  return REGISTER_COLORS[code] || REGISTER_COLORS[baseCode] || '#64748b';
}

function collectOverview(sources, lang) {
  return OVERVIEW_FIELDS.map((field) => {
    const values = new Map();
    for (const source of sources) {
      for (const document of source.documents || []) {
        for (const [label, value] of Object.entries(document.raw_fields || {})) {
          if (!hasValue(value)) continue;
          const normalized = normalizeLabel(fieldLabel(source.code, label, 'bg'));
          let text = documentFieldValue(source, label, value, lang);
          if (!field.labels.includes(normalized)) {
            if (field.key !== 'address' || !OVERVIEW_FIELDS.find((item) => item.key === 'scope').labels.includes(normalized)) continue;
            const address = String(text).match(/(?:^|[,;\n])\s*(?:Адрес|Address)(?:\s*:\s*|\s+)([^\n]+)/iu);
            if (!address) continue;
            text = address[1].trim();
          }
          if (!values.has(text)) values.set(text, { value: text, sources: new Map() });
          values.get(text).sources.set(source.code, source);
        }
      }
    }
    return { ...field, values: [...values.values()] };
  }).filter((field) => field.values.length);
}

function RegisterDocument({ source, document, lang, t, hideHeading = false, matched = false, links }) {
  const page = officialPage(links, source.code, document.record_key);
  const entries = Object.entries(document.raw_fields || {});
  return <article className="register-document">
    {!hideHeading && <div className="document-heading"><DocumentTypeIcon type={source.code} size={15} /><strong>{recordTitle(source, document, lang, t)}</strong></div>}
    <div className="document-dates">
      {document.issued_at && <span>{t('panel.issueDate', { date: displayDate(document.issued_at, lang) })}</span>}
      {matched && <span className="document-matched"><Check size={12} aria-hidden="true" />{lang === 'bg' ? 'Отговаря на филтъра' : 'Matches your filter'}</span>}
      <span>{document.snapshot_date ? t('dataset.snapshot', { date: displayDate(document.snapshot_date, lang) }) : t('dataset.dateUnknown')}</span>
    </div>
    <DocumentFacts facts={document.facts} />
    {entries.length ? <details className="document-fields-disclosure"><summary>{lang === 'bg' ? 'Всички полета от регистъра' : 'All register fields'} <span>{entries.length}</span><ChevronDown size={14} aria-hidden="true" /></summary><dl>{entries.map(([label, value]) => <div className="register-field" key={label}><dt>{fieldLabel(source.code, label, lang)}</dt><dd className={!hasValue(value) ? 'register-field-empty' : undefined}>{hasValue(value) ? documentFieldValue(source, label, value, lang) : t('panel.fieldEmpty')}</dd></div>)}</dl></details> : <p className="document-fields-empty">{t('panel.noFields')}</p>}
    <a className="document-source-link" href={page || source.source_url} target="_blank" rel="noreferrer">{page ? (lang === 'bg' ? 'Отвори официалния документ' : 'Open the official document') : t('panel.verifyRecord')}<ArrowUpRight size={13} /></a>
  </article>;
}

function BoundaryDimensions({ parcel, currentKey, lang, t }) {
  if (parcel?.boundary_status !== 'matched' || parcel.cadastral_id !== currentKey) return null;
  const bg = lang === 'bg';
  const source = parcel.source || {};
  let sourceUrl = null;
  try { const url = new URL(source.url); if (url.protocol === 'https:' && !url.username && !url.password) sourceUrl = url.href; } catch { /* Missing source links remain plain text. */ }
  const sourceName = sourceLabel(source, lang) || (bg ? 'АГКК · КАИС, Отворени данни' : 'AGCC · KAIS Open Data');
  const dimension = (value, unit) => typeof value === 'number' && Number.isFinite(value) && value >= 0
    ? `${new Intl.NumberFormat(bg ? 'bg-BG' : 'en-GB', { maximumFractionDigits: 2 }).format(value)} ${unit}` : '—';
  return <details className="property-overview boundary-dimensions" aria-label={bg ? 'Размери от избраната кадастрална геометрия' : 'Dimensions from the selected cadastral geometry'}>
    <summary><span>{bg ? 'Размери от избраната граница' : 'Selected boundary dimensions'}</span><ChevronDown size={16} aria-hidden="true" /></summary>
    <p className="detail-secondary-note">{bg ? 'Публикувани геометрични стойности на този слой. Кадастралните атрибути имат отделна снимка и дата.' : 'Published geometry values from this layer. The cadastral attributes have their own snapshot and capture date.'}</p>
    <dl className="mt-3 grid grid-cols-2 gap-3 text-xs"><div><dt className="leading-relaxed text-slate-600">{bg ? 'Публикувана площ' : 'Published area'}</dt><dd className="mt-1 break-words text-sm font-semibold text-emerald-900">{dimension(parcel.area_m2, bg ? 'м²' : 'm²')}</dd></div><div><dt className="leading-relaxed text-slate-600">{bg ? 'Публикуван периметър' : 'Published perimeter'}</dt><dd className="mt-1 break-words text-sm font-semibold text-emerald-900">{dimension(parcel.published_perimeter_m, bg ? 'м' : 'm')}</dd></div></dl>
    <div className="mt-3 text-xs leading-relaxed text-slate-600">{sourceUrl ? <a className="inline-flex min-h-9 items-center gap-1 text-emerald-800 underline underline-offset-2" href={sourceUrl} target="_blank" rel="noreferrer">{sourceName}<ArrowUpRight size={13} aria-hidden="true" /></a> : <span>{sourceName}</span>}<p>{source.captured_at ? `${bg ? 'Извлечено:' : 'Captured:'} ${displayDate(source.captured_at, lang)}` : t('dataset.dateUnknown')}</p></div>
  </details>;
}

function CertificateStatus({ documents, sources, lang, t, onOpenSource }) {
  const found = documents.length > 0;
  const source = sources.find((item) => item.code.startsWith('exploitation_certificates') && item.documents?.length);
  return <section className={`certificate-status certificate-status-compact ${found ? 'certificate-found' : 'certificate-unknown'}`} aria-label={t('certificate.heading')}>
    <div className="certificate-status-top"><span className="certificate-icon"><DocumentTypeIcon type="exploitation_certificates" size={18} /></span><div><p>{t('certificate.heading')} · „{t('panel.act16')}“</p><h3>{found ? t('certificate.found') : t('certificate.notLinked')}</h3></div>{found && <button className="certificate-view-records" type="button" onClick={() => onOpenSource(source.code)} aria-label={lang === 'bg' ? 'Вижте свързаните удостоверения' : 'View linked certificates'}>{documents.length}<ArrowDown size={13} aria-hidden="true" /></button>}</div>
    <p className="certificate-explanation">{found ? t('certificate.foundHelp') : t('certificate.notLinkedHelp')}</p>
    <details className="certificate-term"><summary><Info size={13} aria-hidden="true" />{t('certificate.term')}<ChevronDown size={13} aria-hidden="true" /></summary><p>{t('certificate.termHelp')}</p></details>
  </section>;
}

export default function DetailsPanel({ parcel, onClose, onBackToSearch, onBackToActivity, closeOnEscape = false, filters, onFindCompany, inMyPlots = false, onToggleMyPlot }) {
  const { t, lang } = useI18n();
  const [state, setState] = useState({ key: null, loading: false, data: null, error: null });
  const [copied, setCopied] = useState(false);
  const sourceSections = useRef({});
  const scrollArea = useRef(null);
  const heading = useRef(null);
  const key = parcel?.cadastral_id || null;
  useEffect(() => {
    if (!key) { setState({ key: null, loading: false, data: null, error: null }); return undefined; }
    let active = true;
    setState({ key, loading: true, data: null, error: null }); setCopied(false);
    scrollArea.current?.scrollTo({ top: 0 });
    heading.current?.focus({ preventScroll: true });
    realEstateApi.plot(key).then((data) => { if (active) setState({ key, loading: false, data, error: null }); }).catch((error) => { if (active) setState({ key, loading: false, data: null, error: error.message }); });
    return () => { active = false; };
  }, [key]);
  // After signing in or out the same plot is read again, with or without names.
  async function refreshPlot() {
    const data = await realEstateApi.plot(key);
    setState((current) => (current.key === key ? { ...current, data } : current));
  }
  async function copyId() { try { await navigator.clipboard.writeText(key); setCopied(true); window.setTimeout(() => setCopied(false), 1600); } catch { /* Clipboard availability depends on the browser context. */ } }
  function goToSource(code) {
    const section = sourceSections.current[code];
    if (!section) return;
    section.open = true;
    section.scrollIntoView({ behavior: 'smooth', block: 'start' });
    section.querySelector('summary')?.focus({ preventScroll: true });
  }
  if (!parcel) return null;
  const currentData = state.key === key ? state.data : null;
  const plot = currentData?.plot || parcel;
  const sources = [...(currentData?.sources || [])].map((source) => ({
    ...source,
    documents: withoutRepeats(source.documents || []).sort((a, b) =>
      documentOrder(source.code, filters)(a, b)
      || String(b.snapshot_date || '').localeCompare(String(a.snapshot_date || ''))
      || String(a.record_key || '').localeCompare(String(b.record_key || ''), lang)),
  })).sort((a, b) => (SOURCE_ORDER[a.code] ?? 9) - (SOURCE_ORDER[b.code] ?? 9));
  const count = sources.reduce((total, source) => total + (source.documents?.length || 0), 0);
  const certificateDocuments = sources.filter((source) => source.code.startsWith('exploitation_certificates')).flatMap((source) => source.documents || []);
  const locationAvailable = plot.lat != null && plot.lng != null;
  const officialCoordinate = plot.coordinate_method === 'official_geometry_interior';
  const coordinateEvidence = officialCoordinate
    ? (lang === 'bg' ? 'Позицията е вътрешна точка на официалния кадастрален полигон от зареденото извлечение на АГКК, преобразувана до WGS84 за картата. Точката не обозначава вход, измерени на терен граници или сертифицирана кадастрална скица.' : 'The position is an interior point of the official cadastral polygon in the loaded AGCC extract, transformed to WGS84 for the map. It marks neither an entrance, surveyed boundaries nor a certified cadastral sketch.')
    : t('panel.coordinateEvidence');
  const overview = collectOverview(sources, lang);
  const mainOverview = overview.filter((field) => ['address', 'district'].includes(field.key));
  const additionalOverview = overview.filter((field) => !['address', 'district'].includes(field.key));
  function overviewFields(fields) {
    return <dl className="property-overview-fields">{fields.map((field) => <div className="property-overview-field" key={field.key}><dt>{t(`panel.overview.${field.key}`)}</dt><dd>{field.values.map((entry) => <div className="property-overview-value" key={entry.value}><p>{entry.value}</p><div className="overview-value-sources">{[...entry.sources.values()].map((source) => <button type="button" key={source.code} onClick={() => goToSource(source.code)} title={sourceLabel(source, lang)}>{sourceShortLabel(source, lang, t)}<ArrowDown size={10} aria-hidden="true" /></button>)}</div></div>)}</dd></div>)}</dl>;
  }
  const myPlotButton = onToggleMyPlot && <button type="button" className="my-plot-add" aria-pressed={inMyPlots} onClick={() => onToggleMyPlot(key)}><Star size={16} fill={inMyPlots ? 'currentColor' : 'none'} aria-hidden="true" />{inMyPlots ? (lang === 'bg' ? 'В Моите имоти · премахни' : 'In My plots · remove') : (lang === 'bg' ? 'Добави в Моите имоти' : 'Add to My plots')}</button>;
  return (
    <div className="details-panel detail-panels" onKeyDown={(event) => { if (closeOnEscape && event.key === 'Escape' && !event.defaultPrevented) { event.stopPropagation(); onClose?.(); } }}>
      {onBackToActivity && <button className="details-back-search" type="button" onClick={onBackToActivity}><ArrowLeft size={17} aria-hidden="true" /><span>{lang === 'bg' ? 'Обратно към списъка с документи' : 'Back to the document list'}</span></button>}
      {onBackToSearch && <button className="details-back-search" type="button" onClick={onBackToSearch}><ArrowLeft size={17} aria-hidden="true" /><span>{t('panel.backToSearch')}</span></button>}
      <div className="details-header">
        <div><p className="eyebrow">{t('panel.title')}</p><h2 ref={heading} tabIndex={-1}>{plot.cadastral_id}</h2></div>
        <div className="details-header-actions"><button type="button" onClick={copyId} aria-label={copied ? t('panel.copied') : t('panel.copyId')} title={copied ? t('panel.copied') : t('panel.copyId')}>{copied ? <Check size={17} className="text-emerald-700" /> : <Copy size={17} />}</button>{onClose && <button type="button" onClick={onClose} aria-label={t('panel.close')}><X size={19} /></button>}</div>
      </div>
      <div className="details-scroll" ref={scrollArea}>
        {(state.loading || state.key !== key || state.error) && <BoundaryDimensions parcel={parcel} currentKey={key} lang={lang} t={t} />}
        {state.loading || state.key !== key ? <div className="details-loading"><Loader2 size={24} className="animate-spin" /><span>{t('panel.loading')}</span></div> : state.error ? <div className="details-error" role="alert">{t('panel.loadError')}<p>{state.error}</p></div> : <>
          {plot.catalogue_status === 'not_in_latest_snapshot' && <ParcelCatalogueStatus status={plot.catalogue_status} source={plot.catalogue_source} lang={lang} />}
          <PlotAddress cadastre={currentData?.cadastre} sources={sources} plot={plot} />
          <PlanningLimits records={currentData?.planning} />
          <PlotSummary cadastre={currentData?.cadastre} sources={sources} planning={currentData?.planning} onOpenSource={goToSource} />
          {sources.length > 0 && <DocumentCompanies sources={sources} links={currentData?.document_links} access={currentData?.people_access} onAccessChange={refreshPlot} onFindCompany={onFindCompany} onOpenSource={goToSource} />}
          {myPlotButton}
          <PlanningRecords key={key} records={currentData?.planning} />
          <div className="record-summary"><h3>{t('panel.allAvailableRecords')}</h3><span>{t('panel.recordsCount', { n: count })}</span></div>
          {count > 0 && <p className="record-versions-note">{t('panel.recordVersions')}</p>}
          {sources.length === 0 && <div className="no-records"><FileText size={25} /><p>{t('panel.noRecords')}</p><a href={CITY.registerUrl} target="_blank" rel="noreferrer">{t('panel.openSource')}<ArrowUpRight size={14} /></a></div>}
          <div className="source-cards">{sources.map((source) => <details className="source-card source-card-disclosure" key={source.code} open={source.documents.some((document) => documentMatches(source.code, document, filters)) || undefined} ref={(element) => { sourceSections.current[source.code] = element; }} style={{ '--source-color': sourceColor(source.code) }}>
            <summary className="source-disclosure-heading"><span><strong>{sourceShortLabel(source, lang, t)}</strong><small>{t('panel.recordsCount', { n: source.documents?.length || 0 })}</small></span><ChevronDown size={17} aria-hidden="true" /></summary>
            <div className="source-card-header"><div className="source-card-kind-row"><span className="source-kind">{t(`source.${source.code}`) === `source.${source.code}` ? sourceLabel(source, lang) : t(`source.${source.code}`)}</span><span className="source-record-count">{t('panel.recordsCount', { n: source.documents?.length || 0 })}</span></div><h4>{sourceLabel(source, lang)}</h4><p>{source.snapshot_date ? t('dataset.snapshot', { date: displayDate(source.snapshot_date, lang) }) : t('dataset.dateUnknown')}</p><a href={source.source_url} target="_blank" rel="noreferrer">{t('panel.openSource')}<ArrowUpRight size={15} /></a></div>
            {source.documents?.[0] && <RegisterDocument source={source} document={source.documents[0]} lang={lang} t={t} matched={documentMatches(source.code, source.documents[0], filters)} links={currentData?.document_links} />}
            {source.documents.length > 1 && <details className="source-additional-records"><summary>{lang === 'bg' ? 'Още записи от този регистър' : 'More records from this register'}<span>{source.documents.length - 1}</span><ChevronDown size={15} aria-hidden="true" /></summary>{source.documents.slice(1).map((document) => <details className="register-record-disclosure" key={document.id}><summary><DocumentTypeIcon type={source.code} size={15} /><span><strong>{recordTitle(source, document, lang, t)}</strong><small>{document.issued_at ? displayDate(document.issued_at, lang) : t('dataset.dateUnknown')}</small></span><ChevronDown size={15} aria-hidden="true" /></summary><RegisterDocument source={source} document={document} lang={lang} t={t} hideHeading matched={documentMatches(source.code, document, filters)} links={currentData?.document_links} /></details>)}</details>}
          </details>)}</div>
          {CITY.companyAddresses && <RegisteredBusinesses cadastralId={key} lang={lang} />}
          {count > 0 && <details className="details-more"><summary>{lang === 'bg' ? 'Адрес и описание на строежите' : 'Address and project descriptions'}<ChevronDown size={17} aria-hidden="true" /></summary>
          <section className="property-overview">
            <div className="property-overview-heading"><div><h3>{t('panel.overview')}</h3><p>{t('panel.overviewHelp')}</p></div><span className="property-record-total">{t('panel.recordsCount', { n: count })}</span></div>
            {overviewFields(mainOverview)}
            {additionalOverview.length > 0 && <details className="detail-section-disclosure"><summary>{lang === 'bg' ? 'Описание и обхват на строежите' : 'Construction descriptions and scope'}<span>{additionalOverview.reduce((total, field) => total + field.values.length, 0)}</span><ChevronDown size={15} aria-hidden="true" /></summary>{overviewFields(additionalOverview)}</details>}
          </section>
          </details>}
          <details className="details-more" open={currentData?.cadastre?.status === 'ambiguous' || undefined}><summary>{lang === 'bg' ? 'Кадастрални данни' : 'Cadastral data'}<ChevronDown size={17} aria-hidden="true" /></summary>
          <CadastralSummary cadastre={currentData?.cadastre} status={currentData?.cadastre_status} />
          <BoundaryDimensions parcel={parcel} currentKey={key} lang={lang} t={t} />
          </details>
          <details className="details-more"><summary>{lang === 'bg' ? 'За данните' : 'About the data'}<ChevronDown size={17} aria-hidden="true" /></summary>
          {plot.catalogue_status !== 'not_in_latest_snapshot' && <ParcelCatalogueStatus status={plot.catalogue_status} source={plot.catalogue_source} lang={lang} />}
          <CertificateStatus documents={certificateDocuments} sources={sources} lang={lang} t={t} onOpenSource={goToSource} />
          <details className="evidence-details"><summary><Link2 size={15} />{t('panel.matchMethod')}</summary><p>{t('panel.matchHelp')}</p></details>
          <details className="evidence-details"><summary><MapPin size={15} aria-hidden="true" />{t('panel.coordinateSource')}<ChevronDown size={14} aria-hidden="true" /></summary>{locationAvailable && <p className="detail-coordinate-value">{Number(plot.lat).toFixed(6)}, {Number(plot.lng).toFixed(6)}</p>}<p>{locationAvailable ? coordinateEvidence : t('panel.noCoordinateHelp')}</p></details>
          <p className="details-disclaimer">{t('panel.disclaimer')}</p>
          </details>
        </>}
      </div>
    </div>
  );
}
