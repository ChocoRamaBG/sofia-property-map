import React, { lazy, Suspense, useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import { ArrowDownRight, ArrowRight, ArrowUpRight, BarChart3, Bell, BellOff, CalendarDays, Check, ChevronDown, ChevronLeft, ChevronRight, CircleHelp, Clock3, ExternalLink, Filter, Info, Layers3, List, Loader2, Map as MapIcon, MapPin, RefreshCw, Search, ShieldCheck, TrendingDown, X } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { marketApi } from '@/api/marketApi';
import ListingAttributes, { featureLabel, FEATURE_LABELS } from './ListingAttributes';
import PurchaseCosts, { PurchaseCostProvider } from './PurchaseCosts';
import './MarketDashboard.css';
import './Offers.css';

const OffersMap = lazy(() => import('./OffersMap'));

const TEXT = {
  eyebrow: ['SOFIAPERMITS · ПАЗАРНИ ДАННИ', 'SOFIAPERMITS · MARKET DATA'],
  title: ['Пазарът в София, в числа.', 'Sofia’s market, in numbers.'],
  intro: ['Сравнете офертни цени по квартал и открийте обяви под цените на сходни апартаменти.', 'Compare asking prices by neighborhood and find listings priced below similar apartments.'],
  map: ['Към кадастралната карта', 'Back to the cadastral map'],
  refresh: ['Обнови изгледа', 'Refresh view'],
  backgroundError: ['Изгледът не можа да се обнови. Показана е последната заредена снимка.', 'The view could not refresh. The last loaded snapshot is still shown.'],
  loading: ['Зареждане на пазарните данни…', 'Loading market data…'],
  loadError: ['Пазарните данни временно не са достъпни.', 'Market data is temporarily unavailable.'],
  retry: ['Опитай отново', 'Try again'],
  archive: ['Архивна база', 'Historical baseline'],
  archiveHelp: ['Това са обяви от {period}. Наличността им сега не е проверена. Новите дневни снимки ще се показват отделно от тази отправна база.', 'These listings were captured in {period}. Their current availability has not been verified. New daily snapshots will be shown separately from this baseline.'],
  captured: ['Снимка към {date}', 'Snapshot captured {date}'],
  stale: ['По-стара снимка · известията са временно спрени', 'Older snapshot · alerts are temporarily paused'],
  baseline: ['Първа дневна снимка · отправна база за бъдещи промени', 'First daily snapshot · baseline for future changes'],
  methodBaseline: ['Обновен метод на сравнение · нова отправна база за известия; историята е запазена', 'Updated comparison method · a new alert baseline; price history is preserved'],
  scope: ['Обхват на наличните обяви', 'Coverage of available listings'],
  constructionScope: ['Заявена година на строеж: от {year} г.', 'Advertised construction year: {year} onwards'],
  ads: ['Обяви в набора', 'Listings in the dataset'],
  adHint: ['Уникални ID на обяви; не уникални имоти', 'Unique listing IDs, not unique properties'],
  neighborhoods: ['Квартали и населени места', 'Neighborhoods & settlements'],
  pricedHint: ['{n} обяви с известна цена и валута', '{n} listings with a known price and currency'],
  median: ['Медиана €/м²', 'Median €/m²'],
  medianHint: ['{n} обяви · {vat}', '{n} listings · {vat}'],
  opportunities: ['Под сравнимата медиана', 'Below the comparable median'],
  opportunityHint: ['Поне 20% под медианата · поне 8 сходни обяви', 'At least 20% below the median · at least 8 peers'],
  topTitle: ['По-ниска цена. По-ясно сравнение.', 'A lower price. A clearer comparison.'],
  topHelp: ['Оферти с поне 20% разлика спрямо медианата на сходни обяви в същия квартал. Това е повод за проверка, а не потвърдена изгодна сделка.', 'Listings at least 20% below similar asking prices in the same neighborhood. A reason to investigate, rather than a verified bargain.'],
  viewAll: ['Виж всички', 'View all'],
  noTop: ['Няма обяви с достатъчна извадка и избрания праг.', 'No listings meet the threshold with enough comparable peers.'],
  historicalOffer: ['Архивна обява', 'Historical listing'],
  newOffer: ['Нова обява', 'New listing'],
  priceDrop: ['Намаление', 'Price reduced'],
  newlyEligible: ['Ново съвпадение', 'New match'],
  below: ['{n}% под медианата', '{n}% below median'],
  above: ['{n}% над медианата', '{n}% above median'],
  nearMedian: ['Близо до медианата', 'Near the median'],
  peers: ['Медиана на {n} сходни обяви', 'Median of {n} similar listings'],
  noComparison: ['Недостатъчно сходни обяви за сравнение', 'Not enough similar listings for comparison'],
  comparisonVatUnknown: ['Сравнение по заявена цена · ДДС е неизвестен', 'Quoted-price comparison · VAT is unknown'],
  review: ['Необичайна разлика · нужна проверка', 'Unusual difference · review needed'],
  source: ['Оригиналната обява в imot.bg', 'Original listing on imot.bg'],
  area: ['Площ', 'Area'],
  floor: ['Етаж', 'Floor'],
  year: ['Заявено строителство', 'Advertised construction'],
  unknown: ['Не е посочено', 'Not stated'],
  unit: ['€/м²', '€/m²'],
  derivedTotal: ['Обща цена, изчислена от €/м²', 'Total calculated from the €/m² quote'],
  sqm: ['м²', 'm²'],
  vatIncluded: ['Включен ДДС / не се начислява', 'VAT included / not charged'],
  vatExcluded: ['Без ДДС', 'VAT excluded'],
  vatUnknown: ['ДДС не е посочен', 'VAT not stated'],
  updated: ['Промяна в обявата: {date}', 'Listing updated: {date}'],
  observed: ['Наблюдавана: {date}', 'Observed: {date}'],
  tableTitle: ['Цените по квартали', 'Prices by neighborhood'],
  tableHelp: ['Използваме офертни цени с включен или неначисляван ДДС. При липса на такива обозначаваме отделна извадка с непосочен ДДС. Типовете апартаменти са смесени; картите сравняват отделни групи.', 'Figures use asking prices with VAT included or not charged. Where none exist, a separate sample with unstated VAT is labeled. Apartment types are combined here; listing cards compare separate groups.'],
  searchNeighborhood: ['Търси квартал…', 'Search neighborhoods…'],
  order: ['Подреди', 'Sort'],
  orderCount: ['По брой обяви', 'Most listings'],
  orderMedian: ['По най-ниска медиана', 'Lowest median'],
  orderMean: ['По най-ниска средна цена', 'Lowest mean price'],
  orderName: ['По име', 'By name'],
  neighborhood: ['Квартал', 'Neighborhood'],
  count: ['Обяви', 'Listings'],
  sample: ['Извадка с цена', 'Price sample'],
  mean: ['Средна €/м²', 'Mean €/m²'],
  medianColumn: ['Медиана €/м²', 'Median €/m²'],
  medianPrice: ['Медиана на цена', 'Median asking price'],
  viewNeighborhood: ['Виж обявите в {name}', 'View listings in {name}'],
  emptyNeighborhoods: ['Няма квартал с това име.', 'No neighborhoods match that name.'],
  tableRange: ['{from}–{to} от {total} квартала', '{from}–{to} of {total} neighborhoods'],
  smallSample: ['Малка извадка', 'Small sample'],
  alertTitle: ['Следете това, което ви интересува.', 'Follow what matters to you.'],
  alertHelp: ['Известия вътре в сайта за нови обяви и промени след завършена дневна снимка. Предпочитанията се пазят само в този браузър.', 'In-site alerts for new listings and changes after a completed daily snapshot. Preferences are stored only in this browser.'],
  alertEnabled: ['Следенето е включено', 'Watching is enabled'],
  alertDisabled: ['Следенето е изключено', 'Watching is off'],
  alertSave: ['Запази и включи следенето', 'Save and enable watching'],
  alertUpdate: ['Запази предпочитанията', 'Save preferences'],
  alertStop: ['Спри следенето', 'Stop watching'],
  alertSaved: ['Запазено. Следенето започва от следващата завършена снимка.', 'Saved. Watching starts with the next completed snapshot.'],
  alertMin: ['Под сходните обяви с поне', 'Below similar listings by at least'],
  alertHistorical: ['Архивните обяви не генерират нови известия. Можете да запазите предпочитанията си за бъдещи дневни снимки.', 'Historical listings do not generate new alerts. You can save preferences for future daily snapshots.'],
  alertBaseline: ['Първата дневна снимка или нов метод установяват отправна база. Известията започват при следващи нови обяви или промени.', 'The first daily snapshot or a new method sets a baseline. Alerts start with later new listings or changes.'],
  alertStale: ['Последната снимка е по-стара от 48 часа. Ще покажем нови известия след актуално завършено обновяване.', 'The latest snapshot is over 48 hours old. New alerts will appear after a fresh completed update.'],
  alertVatHelp: ['Известията включват само обяви с известна основа за ДДС и достатъчно сходни обяви.', 'Alerts include only listings with a known VAT basis and enough comparable peers.'],
  alertUnknownVatOption: ['Следи и офертни цени с непосочен ДДС', 'Also track asking prices with unreported VAT'],
  alertUnknownVatHelp: ['Сравняват се само с други обяви с непосочен ДДС. Крайният размер на ДДС остава неизвестен.', 'These are compared only with other unreported-VAT listings. The final VAT amount remains unknown.'],
  alertVatHelpOpted: ['Следенето включва и обяви с непосочен ДДС. Сравненията остават отделни за всяка ДДС група.', 'Watching also includes listings with unreported VAT. Comparisons remain separate for each VAT group.'],
  alertEmpty: ['Няма нови непрегледани съвпадения с предпочитанията ви.', 'No unseen new matches for your preferences.'],
  alertLoading: ['Проверяваме всички дневни съвпадения с предпочитанията ви…', 'Checking all daily matches for your preferences…'],
  alertError: ['Дневните съвпадения не се заредиха изцяло. Последният потвърден брой остава до успешно обновяване.', 'Daily matches could not load completely. The last confirmed count remains until a successful refresh.'],
  alertNewCount: ['{n} нови съвпадения', '{n} new matches'],
  alertSee: ['Покажи съвпаденията', 'Show matches'],
  alertMarkSeen: ['Отбележи като прегледани', 'Mark as seen'],
  alertStorage: ['Браузърът не позволи запазване. Следенето ще важи само докато страницата е отворена.', 'Your browser did not allow saving. Watching will last only while this page is open.'],
  listingsTitle: ['Разгледайте обявите', 'Explore the listings'],
  listingsHelp: ['Комбинирайте квартал, тип, цена и разлика спрямо сравнимите обяви.', 'Combine neighborhood, apartment type, price and difference from comparable listings.'],
  anyNeighborhood: ['Всички квартали', 'All neighborhoods'],
  type: ['Тип апартамент', 'Apartment type'],
  anyType: ['Всички типове', 'All types'],
  vat: ['ДДС в цената', 'VAT basis'],
  anyVat: ['Всички стойности', 'All values'],
  seller: ['Продавач', 'Seller'],
  anySeller: ['Всички продавачи', 'All sellers'],
  sellerAgency: ['Брокер / агенция', 'Broker / agency'],
  sellerPrivate: ['Частен продавач (по заявление)', 'Private seller (self-declared)'],
  sellerUnknown: ['Продавачът не е установен', 'Seller not established'],
  sellerAgencyEvidence: ['Профил на агенция в източника', 'Agency profile on the source website'],
  sellerPrivateEvidence: ['Изрично заявление в обявата; собствеността не е проверена', 'Explicit statement in the listing; ownership is not verified'],
  sellerConflicting: ['Противоречиви сигнали за продавача', 'Conflicting seller information'],
  precision: ['Местоположение в картата', 'Map location'],
  anyPrecision: ['Всички, включително без ориентир', 'All, including no reference'],
  precisionStreet: ['Ориентир по улица', 'Street reference'],
  precisionNeighborhood: ['Ориентир по квартал', 'Neighborhood reference'],
  precisionAddress: ['Адресен ориентир', 'Address reference'],
  precisionUnknown: ['Без достатъчно местоположение', 'Insufficient location information'],
  locatedCoverage: ['{n} обяви с приблизителен ориентир', '{n} listings with an approximate reference'],
  sellerCoverage: ['{n} обяви с установен тип продавач', '{n} listings with a classified seller type'],
  analysisCoverage: ['Анализирани описания: {n} от {total}', 'Descriptions analyzed: {n} of {total}'],
  analysisCoverageHelp: ['Обработката на описанията е постепенна при дневните обновявания. При останалите обяви се използват наличните полета; липсващото не се предполага.', 'Description analysis progresses with daily updates. Other listings use available source fields; missing information is not inferred.'],
  listView: ['Списък', 'List'],
  offersMap: ['Карта на обявите', 'Listings map'],
  showAreaOnMap: ['Виж зоната на картата', 'Show reference area on map'],
  viewMode: ['Изглед на обявите', 'Listings view'],
  referenceFilter: ['Референтна зона: {name}', 'Reference area: {name}'],
  clearReference: ['Премахни ограничението по зона', 'Remove reference-area filter'],
  askingEstimate: ['Ориентир по офертни цени', 'Asking-price benchmark'],
  askingRange: ['Средни 50% от сходните офертни цени', 'Middle 50% of comparable asking prices'],
  askingSample: ['{n} сходни обяви · медиана {price} €', '{n} comparable listings · median {price} €'],
  askingHelp: ['Диапазонът е изчислен от квартилите €/м² × заявената площ. Не е оценка по реални сделки; състоянието и площта са заявени от рекламодателя.', 'Range calculated from €/m² quartiles × stated area. It is not a transaction-based valuation; condition and area are advertiser statements.'],
  askingStreet: ['Сравнение по същата референтна улица', 'Comparison within the same street reference'],
  askingNeighborhood: ['Сравнение по квартал', 'Neighborhood comparison'],
  askingInsufficient: ['Недостатъчно сходни обяви за ценови ориентир', 'Not enough comparable listings for a price benchmark'],
  askingReview: ['Нужна е проверка преди ценово сравнение', 'Review needed before comparing prices'],
  askingInvalid: ['Недостатъчно надеждни цена или площ за изчисление', 'Insufficient price or area inputs for a calculation'],
  analysisTitle: ['Сведения от обявата', 'Listing statements'],
  analysisPartial: ['Описанието още не е анализирано; показани са наличните полета.', 'Description has not yet been analyzed; available source fields are shown.'],
  analysisChecked: ['Текстът е анализиран на {date}. Това са твърдения в обявата.', 'Text analyzed {date}. These are statements in the listing.'],
  completion: ['Етап', 'Completion'],
  completionPlanned: ['В строеж / планирано завършване', 'Under construction / planned completion'],
  completionCompleted: ['Заявено като завършено', 'Advertised as completed'],
  condition: ['Състояние', 'Condition'],
  conditionRenovated: ['Заявено като ремонтирано', 'Advertised as renovated'],
  conditionNeedsRenovation: ['Нужда от ремонт', 'Needs renovation'],
  areaBasis: ['Заявена основа на площта', 'Stated area basis'],
  areaNet: ['Чиста / застроена площ', 'Net / built area'],
  areaGross: ['С общи части', 'Including common areas'],
  areaTerrace: ['Включени тераси', 'Includes terraces'],
  riskShare: ['Дял / идеални части', 'Share / partial ownership sale'],
  riskAuction: ['Търг / публична продан', 'Auction / public sale'],
  riskTenanted: ['С наемател', 'Tenanted'],
  riskNonresidential: ['Нежилищен статут', 'Non-residential status'],
  riskExtra: ['Задължителен допълнителен разход', 'Mandatory additional cost'],
  minDiscount: ['Минимум под медианата · %', 'Minimum below median · %'],
  discountNone: ['Без праг', 'No threshold'],
  onlyDeals: ['Само обяви с поне 20% под медианата', 'Only listings at least 20% below median'],
  moreFilters: ['Площ, цена и промени', 'Area, price and changes'],
  minArea: ['Площ от · м²', 'Area from · m²'],
  maxArea: ['Площ до · м²', 'Area to · m²'],
  minPrice: ['Цена от · €', 'Price from · €'],
  maxPrice: ['Цена до · €', 'Price to · €'],
  change: ['Промяна между снимките', 'Change between snapshots'],
  anyChange: ['Всички', 'Any'],
  sortDiscount: ['Най-много под медианата', 'Largest difference below median'],
  sortUnit: ['Най-ниска цена на м²', 'Lowest price per m²'],
  sortPrice: ['Най-ниска обща цена', 'Lowest total price'],
  sortNewest: ['Най-скоро наблюдавани', 'Most recently observed'],
  apply: ['Покажи обявите', 'Show listings'],
  reset: ['Изчисти филтрите', 'Clear filters'],
  rangeError: ['Проверете диапазоните: минимумът трябва да е по-малък или равен на максимума.', 'Check the ranges: minimum must be no greater than maximum.'],
  resultCount: ['{n} обяви с тези условия', '{n} listings match these conditions'],
  emptyListings: ['Няма обяви с тези условия. Променете или изчистете филтрите.', 'No listings match these conditions. Change or clear the filters.'],
  listingsLoading: ['Зареждане на обявите…', 'Loading listings…'],
  listingsError: ['Обявите не се заредиха. Опитайте отново.', 'Listings could not load. Try again.'],
  page: ['Страница {page} от {pages}', 'Page {page} of {pages}'],
  previous: ['Предишна страница', 'Previous page'],
  next: ['Следваща страница', 'Next page'],
  methodology: ['Как се получават тези числа', 'How these numbers are calculated'],
  methodologyIntro: ['Прозрачно сравнение, с ясни ограничения.', 'Transparent comparisons with clear limits.'],
  methodologyPrice: ['Офертни, не продажни цени', 'Asking prices, not sale prices'],
  methodologyPriceHelp: ['Цените са заявени в обявите. Те не установяват стойността, наличността или състоянието на имота. Не смесваме неизвестна валута с евро; левовите цени се преобразуват по 1,95583 лв./€.', 'Prices are stated in listings. They do not establish a property’s value, availability or condition. Unknown currencies are not treated as euros; BGN prices use 1.95583 BGN/€.'],
  methodologyPeers: ['Сравняваме сходни обяви', 'Similar listings form the comparison'],
  methodologyPeersHelp: ['Същият квартал, тип апартамент, група година на строеж и основа за ДДС. Самата обява е изключена от медианата; нужни са поне 8 други обяви. Неизвестната година е отделна група, която може да смесва различни възрасти.', 'Peers share neighborhood, apartment type, construction-year band and VAT basis. The listing itself is excluded from its comparison median; at least 8 other listings are required. Unknown construction years form a separate group that may mix property ages.'],
  methodologyPeersV2Help: ['Поне 8 други обяви със сходна локация, тип, ДДС, възраст, етап, площ и етаж. Метод 3 отчита и конструкция, обзавеждане и асансьор, когато са заявени; липсващите характеристики се показват отделно. Предпочитаме една референтна улица, когато извадката е достатъчна. Диапазонът е между 25-ия и 75-ия персентил на офертните цени, без произволни надценки по характеристики. Това е пазарен ориентир от обяви; договорените продажни цени са неизвестни.', 'At least 8 other ads match location, type, VAT, age, completion, area and floor. Method 3 also considers advertised construction, furnishing and lift; missing factors are shown separately. A street reference is preferred when enough peers exist. The range spans the 25th–75th percentiles of asking prices, without arbitrary attribute premiums. This is an asking-market guide; agreed sale prices are unknown.'],
  methodologyDeals: ['Сигнал за проверка', 'A lead to investigate'],
  methodologyDealsHelp: ['Прагът е поне 20% под сравнимата медиана. Разлики от 60% или повече са отбелязани за проверка и не се изпращат като нови съвпадения. Площта и годината са заявени от рекламодателя.', 'The threshold is at least 20% below the comparable median. Differences of 60% or more are flagged for review and excluded from new alerts. Area and construction year are advertiser statements.'],
  methodologySource: ['Една обява ≠ един имот', 'One listing does not equal one property'],
  methodologySourceHelp: ['Премахваме повторенията по ID на обявата. Различни обяви за един физически имот може да останат отделни. Обявите не се свързват автоматично с кадастъра или с официален Акт 16.', 'Duplicate listing IDs are removed. Multiple listings for one physical property may remain separate. Listings are not automatically linked to the cadastre or official Act 16 evidence.'],
  history: ['История на завършените снимки', 'Completed snapshot history'],
  historyEmpty: ['Все още има само една отправна снимка. Измененията се изчисляват след следващи завършени обновявания.', 'Only one baseline snapshot is available so far. Changes are calculated after later completed updates.'],
  historyHelp: ['Последни {n} завършени снимки. Промяна в състава на обявите също може да промени медианата.', 'Last {n} completed snapshots. A change in the mix of listings can also change the median.'],
  sourceLink: ['Източник: imot.bg', 'Source: imot.bg'],
  noValue: ['—', '—'],
};

const EMPTY_FILTERS = { neighborhood: '', type: '', vat: '', seller: '', precision: '', location_key: '', min_discount: '', min_area: '', max_area: '', min_price: '', max_price: '', construction_type: '', furnishing: '', elevator: '', deals_only: false, change: '', sort: 'discount' };
const ALERT_KEY = 'sofiapermits.market.watching.v1';
const DEFAULT_ALERT = { enabled: false, neighborhood: '', type: '', minDiscount: 20, includeUnknownVat: false, seenKeys: [], baselineSnapshot: '' };

function useText() {
  const { lang } = useI18n();
  return { lang, tr: (key, vars = {}) => {
    let value = TEXT[key]?.[lang === 'bg' ? 0 : 1] || key;
    Object.entries(vars).forEach(([name, item]) => { value = value.replaceAll(`{${name}}`, String(item)); });
    return value;
  } };
}

function numeric(value) { return typeof value === 'number' && Number.isFinite(value) ? value : null; }
function formatNumber(value, lang, digits = 0) { const n = numeric(value); return n === null ? '—' : n.toLocaleString(lang === 'bg' ? 'bg-BG' : 'en-GB', { maximumFractionDigits: digits }); }
function formatDate(value, lang, withTime = false) {
  if (!value) return '—';
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return '—';
  return new Intl.DateTimeFormat(lang === 'bg' ? 'bg-BG' : 'en-GB', { day: 'numeric', month: 'short', year: 'numeric', ...(withTime && String(value).includes('T') ? { hour: '2-digit', minute: '2-digit' } : {}), timeZone: 'Europe/Sofia' }).format(date);
}
function safeOfferUrl(value) {
  try { const url = new URL(value); return url.protocol === 'https:' && ['imot.bg', 'www.imot.bg'].includes(url.hostname) ? url.href : null; } catch { return null; }
}
function vatText(value, tr) { return tr(value === 'included' ? 'vatIncluded' : value === 'excluded' ? 'vatExcluded' : 'vatUnknown'); }
function sellerText(value, tr) { return tr(value === 'agency' ? 'sellerAgency' : value === 'private' ? 'sellerPrivate' : 'sellerUnknown'); }
function precisionText(value, tr) { return tr(value === 'street' ? 'precisionStreet' : value === 'neighborhood' ? 'precisionNeighborhood' : value === 'address' ? 'precisionAddress' : 'precisionUnknown'); }
function typeText(value, lang) {
  if (lang === 'bg') return value;
  const normalized = String(value || '').trim().toLocaleUpperCase('bg-BG');
  return { '2-СТАЕН': '2-room apartment', '3-СТАЕН': '3-room apartment', '4-СТАЕН': '4-room apartment', 'МНОГОСТАЕН': 'Multi-room apartment', 'МЕЗОНЕТ': 'Maisonette' }[normalized] || value;
}
function constructionText(value, lang) {
  if (lang === 'bg' || typeof value !== 'string') return value;
  const text = value.trim();
  for (const [pattern, label] of [[/^Ще бъде въведен(?:а|о)? в експлоатация\s*/iu, 'Expected completion'], [/^Въведен(?:а|о)? в експлоатация\s*/iu, 'Completion stated']]) {
    if (pattern.test(text)) {
      const remainder = text.replace(pattern, '').replace(/\s*г\.?$/iu, '').trim();
      return remainder ? `${label} · ${remainder}` : label;
    }
  }
  return value;
}
function headlineMetric(row) {
  if ((row?.headline_priced_count || 0) > 0) return { ...row, priced_count: row.headline_priced_count, vat_basis: row.headline_vat_basis || 'included' };
  const unknown = (row?.by_vat_basis || []).find((item) => item.vat_basis === 'unknown' && item.priced_count > 0);
  return unknown || { ...row, priced_count: row?.headline_priced_count || 0, vat_basis: row?.headline_vat_basis || 'included' };
}
function alertEventKey(offer) { return `${offer.id}:${offer.change?.kind || ''}:${offer.price_eur ?? ''}:${offer.observed_at || offer.first_seen_at || ''}`; }
function initialAlerts() {
  try {
    const saved = JSON.parse(localStorage.getItem(ALERT_KEY) || 'null');
    if (!saved || typeof saved !== 'object') return { ...DEFAULT_ALERT };
    return { ...DEFAULT_ALERT, enabled: saved.enabled === true, neighborhood: typeof saved.neighborhood === 'string' ? saved.neighborhood : '', type: typeof saved.type === 'string' ? saved.type : '', minDiscount: [20, 25, 30, 40, 50].includes(saved.minDiscount) ? saved.minDiscount : 20, includeUnknownVat: saved.includeUnknownVat === true, seenKeys: Array.isArray(saved.seenKeys) ? saved.seenKeys.filter((key) => typeof key === 'string').slice(-600) : [], baselineSnapshot: typeof saved.baselineSnapshot === 'string' ? saved.baselineSnapshot : '' };
  } catch { return { ...DEFAULT_ALERT }; }
}

function AskingEstimate({ estimate }) {
  const { lang, tr } = useText();
  if (!estimate) return null;
  const available = estimate.status === 'available' && estimate.peer_count >= 8 && numeric(estimate.range_low_eur) !== null && numeric(estimate.range_high_eur) !== null;
  return <div className={`market-asking-estimate${available ? '' : ' is-unavailable'}`}>
    <span><BarChart3 size={13} />{tr('askingEstimate')}</span>
    {available ? <><strong>{formatNumber(estimate.range_low_eur, lang)}–{formatNumber(estimate.range_high_eur, lang)} €</strong><p>{tr('askingSample', { n: estimate.peer_count, price: formatNumber(estimate.indicated_price_eur, lang) })}</p><small>{tr(estimate.location_basis === 'street' ? 'askingStreet' : 'askingNeighborhood')}</small>{estimate.evidence?.price_position && estimate.evidence.price_position !== 'unavailable' && <span className={`estimate-position is-${estimate.evidence.price_position}`}>{({ below_range: ['Под сравнимия диапазон', 'Below the comparable range'], within_range: ['В сравнимия диапазон', 'Within the comparable range'], above_range: ['Над сравнимия диапазон', 'Above the comparable range'] }[estimate.evidence.price_position] || [])[lang === 'bg' ? 0 : 1]}</span>}<details><summary>{lang === 'bg' ? 'Какво е сравнено и какво липсва' : 'Matched factors and missing evidence'}<CircleHelp size={12} /></summary><p>{tr('askingHelp')}</p><EstimateEvidence evidence={estimate.evidence} lang={lang} /></details></> : <><p>{tr(estimate.status === 'needs_review' ? 'askingReview' : estimate.status === 'invalid_inputs' ? 'askingInvalid' : 'askingInsufficient')}</p>{estimate.evidence && <details><summary>{lang === 'bg' ? 'Данни за сравнението' : 'Comparison evidence'}<ChevronDown size={12} /></summary><EstimateEvidence evidence={estimate.evidence} lang={lang} /></details>}</>}
  </div>;
}

function EstimateEvidence({ evidence, lang }) {
  const bg = lang === 'bg';
  const labels = { neighborhood: ['квартал', 'neighborhood'], type: ['тип жилище', 'apartment type'], vat_basis: ['ДДС', 'VAT'], construction_age: ['възраст', 'building age'], construction_type: ['конструкция', 'construction'], completion_stage: ['етап', 'completion'], area_basis: ['основа на площта', 'area basis'], floor: ['етаж', 'floor'], furnishing: ['обзавеждане', 'furnishing'], condition: ['състояние', 'condition'], elevator: ['асансьор', 'lift'], area_tolerance: ['сходна площ (±25%)', 'similar area (±25%)'], street: ['референтна улица', 'reference street'] };
  const list = (fields) => (fields || []).map((key) => labels[key]?.[bg ? 0 : 1] || key).join(', ');
  if (!evidence) return <p>{bg ? 'Ограничени характеристики в това извлечение.' : 'Limited property attributes in this snapshot.'}</p>;
  return <dl className="estimate-evidence-list"><div><dt>{bg ? 'Налични сравними характеристики' : 'Matched attributes'}</dt><dd>{list(evidence.matched_fields) || '—'}</dd></div><div><dt>{bg ? 'Липсващи характеристики' : 'Missing attributes'}</dt><dd>{list(evidence.missing_fields) || (bg ? 'Няма от използваните полета' : 'None among the model fields')}</dd></div><div><dt>{bg ? 'Пълнота на сравнението' : 'Comparison coverage'}</dt><dd>{evidence.quality === 'detailed' ? (bg ? 'Подробно по заявените характеристики' : 'Detailed advertised attributes') : evidence.quality === 'insufficient' ? (bg ? 'Недостатъчно сходни обяви' : 'Insufficient peers') : (bg ? 'Ограничено — липсват важни данни' : 'Limited — important data is missing')}</dd></div><div><dd>{bg ? 'Диапазонът е между 25-ия и 75-ия персентил на офертните цени. Различни обяви за един имот може да останат в извадката. Не са известни договорените продажни цени.' : 'The range spans the 25th–75th percentiles of asking prices. Different ads for one property may remain in the sample. Agreed sale prices are unknown.'}</dd></div></dl>;
}

function ListingAnalysis({ offer }) {
  const { lang, tr } = useText();
  const analysis = offer.analysis;
  if (!analysis) return null;
  const facts = [];
  if (analysis.completion_stage !== 'unknown') facts.push(['completion', analysis.completion_stage === 'planned' ? 'completionPlanned' : 'completionCompleted']);
  if (analysis.condition !== 'unknown') facts.push(['condition', analysis.condition === 'renovated' ? 'conditionRenovated' : 'conditionNeedsRenovation']);
  if (analysis.area_basis !== 'unknown') facts.push(['areaBasis', { net: 'areaNet', gross: 'areaGross', terrace_included: 'areaTerrace' }[analysis.area_basis]]);
  return <div className="market-listing-analysis">
    <details><summary>{tr('analysisTitle')}<ChevronDown size={13} /></summary><dl>{facts.map(([label, value]) => <div key={label}><dt>{tr(label)}</dt><dd>{tr(value)}</dd></div>)}</dl><p>{analysis.description_analyzed ? tr('analysisChecked', { date: formatDate(analysis.checked_at, lang) }) : tr('analysisPartial')}</p></details>
  </div>;
}

/** The source writes "5-ти ет. от 8"; a card needs only "ет. 5 от 8". */
function floorText(value, lang) {
  const match = String(value).match(/^(\d+)(?:-?[а-я]{2})?\s*(?:ет\.?)?(?:\s*от\s*(\d+))?$/iu);
  if (!match) return value;
  return lang === 'bg' ? `ет. ${match[1]}${match[2] ? ` от ${match[2]}` : ''}` : `floor ${match[1]}${match[2] ? ` of ${match[2]}` : ''}`;
}

/** One line that answers "is this price high or low?". */
function PriceVerdict({ offer }) {
  const { lang, tr } = useText();
  const comparison = offer.comparison || {};
  const discount = numeric(comparison.below_median_pct);
  if (discount === null || (comparison.peer_count || 0) < 8) return <p className="offer-verdict is-none">{lang === 'bg' ? 'Няма достатъчно сходни обяви за сравнение' : 'Not enough similar listings to compare'}</p>;
  if (discount >= 60) return <p className="offer-verdict is-review"><Info size={15} aria-hidden="true" />{tr('review')}</p>;
  const value = formatNumber(Math.abs(discount), lang, 0);
  const state = discount >= 3 ? 'below' : discount <= -3 ? 'above' : 'near';
  return <p className={`offer-verdict is-${state}`}>{state === 'below' && <ArrowDownRight size={16} aria-hidden="true" />}{state === 'below' ? (lang === 'bg' ? `${value}% под сходните обяви` : `${value}% below similar listings`) : state === 'above' ? (lang === 'bg' ? `${value}% над сходните обяви` : `${value}% above similar listings`) : (lang === 'bg' ? 'Близо до сходните обяви' : 'Close to similar listings')}</p>;
}

function OfferCard({ offer, mode, onShowLocation }) {
  const { lang, tr } = useText();
  const [open, setOpen] = useState(false);
  const bg = lang === 'bg';
  const comparison = offer.comparison || {};
  const historical = mode === 'historical_bootstrap' || offer.historical;
  const link = safeOfferUrl(offer.url);
  const change = offer.change?.kind;
  const quotedUnitPrice = numeric(offer.quoted_eur_per_sqm);
  const priced = numeric(offer.price_eur) !== null;
  const drop = change === 'price_drop' ? numeric(offer.change?.price_drop_pct) : null;
  const badge = historical ? tr('historicalOffer') : change === 'price_drop' ? `${tr('priceDrop')}${drop ? ` · −${formatNumber(drop, lang, 0)}%` : ''}` : change === 'new' ? tr('newOffer') : change === 'became_eligible' ? tr('newlyEligible') : null;
  const sellerEvidence = tr(offer.seller_evidence === 'agency_profile' ? 'sellerAgencyEvidence' : offer.seller_evidence === 'explicit_private_claim' ? 'sellerPrivateEvidence' : offer.seller_evidence === 'conflicting_signals' ? 'sellerConflicting' : 'sellerUnknown');
  const year = offer.construction_year ? (offer.construction_year >= new Date().getFullYear() && (offer.analysis?.completion_stage === 'planned' || offer.property_features?.year_basis === 'planned') ? (bg ? `строеж до ${offer.construction_year}` : `due ${offer.construction_year}`) : (bg ? `${offer.construction_year} г.` : `built ${offer.construction_year}`)) : null;
  const facts = [numeric(offer.area_sqm) !== null && `${formatNumber(offer.area_sqm, lang, 0)} ${tr('sqm')}`, offer.floor_bg && floorText(offer.floor_bg, lang), year].filter(Boolean);
  const risks = { share_sale: 'riskShare', auction: 'riskAuction', tenanted: 'riskTenanted', nonresidential: 'riskNonresidential', mandatory_extra_cost: 'riskExtra' };
  const riskFlags = (offer.analysis?.risk_flags || []).filter((key) => risks[key]);
  return <article className="offer-card">
    <div className="offer-card-price"><strong>{priced ? `${formatNumber(offer.price_eur, lang)} €` : (bg ? 'Цена при запитване' : 'Price on request')}</strong>{badge && <span className={`offer-badge${historical ? ' is-historical' : ''}`}>{badge}</span>}</div>
    {priced && <p className="offer-card-unit">{formatNumber(quotedUnitPrice ?? offer.eur_per_sqm, lang)} {tr('unit')} · {offer.vat_basis === 'included' ? (bg ? 'с ДДС / не се начислява' : 'VAT included / not charged') : vatText(offer.vat_basis, tr).replace(/^./, (letter) => bg && offer.vat_basis === 'excluded' ? letter.toLocaleLowerCase('bg') : letter)}</p>}
    <h3>{typeText(offer.type_bg, lang)?.toLocaleLowerCase(bg ? 'bg' : 'en') || tr('unknown')} · {offer.neighborhood_bg || tr('unknown')}</h3>
    <p className="offer-card-facts">{facts.join(' · ')}</p>
    {(offer.address_bg || offer.location?.precision === 'street') && <p className="offer-card-address">{offer.address_bg || offer.location.label_bg}</p>}
    <PriceVerdict offer={offer} />
    {riskFlags.length > 0 && <ul className="offer-card-risks">{riskFlags.map((key) => <li key={key}><Info size={13} aria-hidden="true" />{tr(risks[key])}</li>)}</ul>}
    <div className="offer-card-actions">
      {link && <a href={link} target="_blank" rel="noreferrer">{bg ? 'Виж обявата' : 'View listing'}<ArrowUpRight size={16} aria-hidden="true" /><span className="sr-only">{bg ? ' в imot.bg, нов прозорец' : ' on imot.bg, new window'}</span></a>}
      {offer.location && onShowLocation && <button type="button" className="market-offer-map-action" data-offer-id={offer.id} onClick={(event) => onShowLocation(offer.location, event.currentTarget, offer.id)}><MapIcon size={16} aria-hidden="true" />{bg ? 'На картата' : 'On the map'}</button>}
    </div>
    <details className="offer-card-more" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>{bg ? 'Разходи и подробности' : 'Costs and details'}<ChevronDown size={16} aria-hidden="true" /></summary>
      {open && <div>
        <PurchaseCosts offer={offer} lang={lang} />
        {(comparison.peer_count || 0) >= 8 && <p>{tr('peers', { n: comparison.peer_count })}: {formatNumber(comparison.median_eur_per_sqm, lang)} {tr('unit')}.{offer.vat_basis === 'unknown' && ` ${tr('comparisonVatUnknown')}.`}</p>}
        {offer.asking_estimate && <AskingEstimate estimate={offer.asking_estimate} />}
        <ListingAttributes offer={offer} lang={lang} />
        <ListingAnalysis offer={offer} />
        <dl className="offer-card-source">
          <div><dt>{tr('seller')}</dt><dd>{sellerText(offer.seller_type, tr)}<small>{sellerEvidence}</small></dd></div>
          {offer.construction_label_bg && <div><dt>{tr('year')}</dt><dd>{constructionText(offer.construction_label_bg, lang)}</dd></div>}
          {offer.location && <div><dt>{tr('precision')}</dt><dd>{precisionText(offer.location.precision, tr)} · {offer.location.label_bg}</dd></div>}
          <div><dt>{bg ? 'Данни от' : 'Data from'}</dt><dd>{formatDate(offer.last_modified_at || offer.observed_at, lang)}</dd></div>
        </dl>
        {offer.price_total_derived === true && <p>{tr('derivedTotal')}</p>}
      </div>}
    </details>
  </article>;
}

function Pagination({ page, pages, onPage, busy = false }) {
  const { tr } = useText();
  if (pages <= 1) return null;
  return <nav className="market-pagination" aria-label={tr('page', { page, pages })}><button type="button" disabled={busy || page <= 1} onClick={() => onPage(page - 1)} aria-label={tr('previous')}><ChevronLeft size={17} /></button><span>{tr('page', { page, pages })}</span><button type="button" disabled={busy || page >= pages} onClick={() => onPage(page + 1)} aria-label={tr('next')}><ChevronRight size={17} /></button></nav>;
}

function AlertPanel({ summary, onCountChange }) {
  const { lang, tr } = useText();
  const [preferences, setPreferences] = useState(initialAlerts);
  const [draft, setDraft] = useState(() => { const p = initialAlerts(); return { neighborhood: p.neighborhood, type: p.type, minDiscount: p.minDiscount, includeUnknownVat: p.includeUnknownVat }; });
  const [expanded, setExpanded] = useState(false);
  const [alertPage, setAlertPage] = useState(1);
  const [saved, setSaved] = useState(false);
  const [storageError, setStorageError] = useState(false);
  const [candidateState, setCandidateState] = useState({ key: '', loading: false, error: false, items: [] });
  const [candidateRevision, setCandidateRevision] = useState(0);
  const options = summary.filter_options || {};
  const historical = summary.mode !== 'daily';
  const firstBaseline = summary.history?.baseline === true;
  const capture = Date.parse(summary.captured_at);
  const fresh = Number.isFinite(capture) && Date.now() - capture <= 48 * 3600 * 1000 && capture - Date.now() <= 6 * 3600 * 1000;
  const suppressed = historical || firstBaseline || !fresh;
  const candidateQueryKey = preferences.enabled && !suppressed && preferences.baselineSnapshot !== summary.snapshot_id ? JSON.stringify({ snapshot: summary.snapshot_id, captured: summary.captured_at, neighborhood: preferences.neighborhood, type: preferences.type, minDiscount: preferences.minDiscount, includeUnknownVat: preferences.includeUnknownVat }) : '';
  useEffect(() => {
    if (!candidateQueryKey) return undefined;
    const query = JSON.parse(candidateQueryKey);
    const controller = new AbortController();
    setCandidateState((previous) => ({ ...previous, key: candidateQueryKey, loading: true, error: false }));
    async function loadCandidates() {
      const items = new Map();
      let pages = 1;
      let expectedTotal = null;
      for (let page = 1; page <= pages; page += 1) {
        const data = await marketApi.listings({ daily_only: 1, deals_only: 1, include_unknown_vat: query.includeUnknownVat ? 1 : undefined, min_discount: query.minDiscount, neighborhood: query.neighborhood, type: query.type, sort: 'newest', page_size: 60, page }, controller.signal);
        if (controller.signal.aborted) return;
        if (!Array.isArray(data?.items) || data.items.length > 60 || !Number.isSafeInteger(data.total) || data.total < 0 || data.total > 50000 || !Number.isSafeInteger(data.pages) || data.pages < 1 || data.pages > 834 || data.pages !== Math.max(1, Math.ceil(data.total / 60)) || data.page !== page || data.mode !== 'daily' || data.snapshot_id !== query.snapshot || data.captured_at !== query.captured || (expectedTotal !== null && (data.total !== expectedTotal || data.pages !== pages))) throw new Error('Incomplete or changing daily alert snapshot.');
        pages = data.pages; expectedTotal = data.total;
        for (const offer of data.items) {
          if (!offer || typeof offer.id !== 'string') throw new Error('Invalid daily alert record.');
          items.set(offer.id, offer);
        }
      }
      if (items.size !== expectedTotal) throw new Error('Incomplete daily alert results.');
      if (!controller.signal.aborted) setCandidateState({ key: candidateQueryKey, loading: false, error: false, items: [...items.values()] });
    }
    loadCandidates().catch(() => { if (!controller.signal.aborted) setCandidateState((previous) => ({ ...previous, key: candidateQueryKey, loading: false, error: true })); });
    return () => controller.abort();
  }, [candidateQueryKey, candidateRevision]);
  const candidatesLoading = Boolean(candidateQueryKey) && (candidateState.key !== candidateQueryKey || candidateState.loading);
  const candidatesError = Boolean(candidateQueryKey) && candidateState.key === candidateQueryKey && candidateState.error;
  const candidatesReady = Boolean(candidateQueryKey) && candidateState.key === candidateQueryKey && !candidateState.loading && !candidateState.error;
  const seenKeys = new Set(preferences.seenKeys);
  const candidates = candidateState.items.filter((offer) => {
    const discount = numeric(offer.comparison?.below_median_pct);
    const knownVatAllowed = ['included', 'excluded'].includes(offer.vat_basis) && offer.comparison?.alert_eligible === true;
    const unknownVatAllowed = preferences.includeUnknownVat === true && offer.vat_basis === 'unknown' && offer.change?.area_changed !== true && offer.change?.price_basis_changed !== true;
    return !offer.historical && offer.comparison?.eligible === true && (knownVatAllowed || unknownVatAllowed) && discount !== null && discount >= preferences.minDiscount && discount < 60
      && (!preferences.neighborhood || offer.neighborhood_key === preferences.neighborhood) && (!preferences.type || offer.type_key === preferences.type)
      && ['new', 'price_drop', 'became_eligible'].includes(offer.change?.kind) && !seenKeys.has(alertEventKey(offer));
  });
  const unseen = candidateQueryKey ? candidates : [];
  useEffect(() => { if (!candidateQueryKey || candidatesReady) onCountChange?.(unseen.length); }, [onCountChange, unseen.length, candidateQueryKey, candidatesReady]);
  function savePreferences(next) {
    setPreferences(next);
    try { localStorage.setItem(ALERT_KEY, JSON.stringify(next)); setStorageError(false); } catch { setStorageError(true); }
  }
  function enable(event) {
    event.preventDefault();
    const keys = [...(summary.daily_candidates || []), ...candidateState.items].map(alertEventKey);
    savePreferences({ ...preferences, ...draft, enabled: true, baselineSnapshot: summary.snapshot_id, seenKeys: [...new Set([...preferences.seenKeys, ...keys])].slice(-600) });
    setSaved(true); setExpanded(false); setAlertPage(1);
  }
  function markSeen() {
    savePreferences({ ...preferences, baselineSnapshot: summary.snapshot_id, seenKeys: [...new Set([...preferences.seenKeys, ...unseen.map(alertEventKey)])].slice(-600) });
    setExpanded(false); setAlertPage(1);
  }
  return <section className="market-alerts" aria-labelledby="market-alert-title">
    <div className="market-alert-intro"><div className="market-section-icon"><Bell size={20} /></div><div><div className="market-eyebrow">{tr(preferences.enabled ? 'alertEnabled' : 'alertDisabled')}</div><h2 id="market-alert-title">{tr('alertTitle')}</h2><p>{tr('alertHelp')}</p></div>{candidatesReady && unseen.length > 0 && <button className="market-alert-count" type="button" onClick={() => setExpanded(!expanded)}><Bell size={14} />{tr('alertNewCount', { n: unseen.length })}<ChevronDown size={14} /></button>}</div>
    <form className="market-alert-form" onSubmit={enable}>
      <label><span>{tr('neighborhood')}</span><select value={draft.neighborhood} onChange={(event) => { setDraft({ ...draft, neighborhood: event.target.value }); setSaved(false); }}><option value="">{tr('anyNeighborhood')}</option>{(options.neighborhoods || []).map((item) => <option value={item.key} key={item.key}>{item.label_bg}</option>)}</select></label>
      <label><span>{tr('type')}</span><select value={draft.type} onChange={(event) => { setDraft({ ...draft, type: event.target.value }); setSaved(false); }}><option value="">{tr('anyType')}</option>{(options.types || []).map((item) => <option value={item.key} key={item.key}>{typeText(item.label_bg, lang)}</option>)}</select></label>
      <label><span>{tr('alertMin')}</span><select value={draft.minDiscount} onChange={(event) => { setDraft({ ...draft, minDiscount: Number(event.target.value) }); setSaved(false); }}>{[20, 25, 30, 40, 50].map((n) => <option key={n} value={n}>{n}%</option>)}</select></label>
      <label className="market-alert-vat-option"><input type="checkbox" checked={draft.includeUnknownVat} onChange={(event) => { setDraft({ ...draft, includeUnknownVat: event.target.checked }); setSaved(false); }} /><span><strong>{tr('alertUnknownVatOption')}</strong><small>{tr('alertUnknownVatHelp')}</small></span></label>
      <div className="market-alert-save-actions"><button className="market-button is-primary" type="submit"><Bell size={15} />{tr(preferences.enabled ? 'alertUpdate' : 'alertSave')}</button>{preferences.enabled && <button className="market-button is-quiet" type="button" onClick={() => { savePreferences({ ...preferences, enabled: false }); setSaved(false); }}><BellOff size={15} />{tr('alertStop')}</button>}</div>
    </form>
    {storageError && <p className="market-inline-note is-warning" role="status">{tr('alertStorage')}</p>}
    {saved && <p className="market-inline-note" role="status"><Check size={14} />{tr('alertSaved')}</p>}
    {suppressed ? <p className="market-inline-note"><Info size={14} />{tr(historical ? 'alertHistorical' : firstBaseline ? 'alertBaseline' : 'alertStale')}</p> : candidatesLoading ? <p className="market-inline-note" role="status"><Loader2 size={14} className="animate-spin" />{tr('alertLoading')}</p> : candidatesError ? <div className="market-inline-note is-warning" role="status"><Info size={14} /><span>{tr('alertError')} <button className="market-alert-retry" type="button" onClick={() => setCandidateRevision((n) => n + 1)}>{tr('retry')}</button></span></div> : preferences.enabled && unseen.length === 0 ? <p className="market-inline-note">{tr('alertEmpty')}</p> : null}
    <p className="market-inline-note">{tr(preferences.includeUnknownVat ? 'alertVatHelpOpted' : 'alertVatHelp')}</p>
    {expanded && candidatesReady && unseen.length > 0 && <div className="market-alert-matches"><div className="market-alert-matches-heading"><strong>{tr('alertNewCount', { n: unseen.length })}</strong><button type="button" onClick={markSeen}>{tr('alertMarkSeen')}<Check size={14} /></button></div><div className="offer-grid">{unseen.slice((Math.min(alertPage, Math.ceil(unseen.length / 6)) - 1) * 6, Math.min(alertPage, Math.ceil(unseen.length / 6)) * 6).map((offer) => <OfferCard key={offer.id} offer={offer} mode={summary.mode} />)}</div><Pagination page={Math.min(alertPage, Math.ceil(unseen.length / 6))} pages={Math.ceil(unseen.length / 6)} onPage={setAlertPage} /></div>}
  </section>;
}

function NeighborhoodTable({ summary, onSelect }) {
  const { lang, tr } = useText();
  const [query, setQuery] = useState('');
  const [sort, setSort] = useState('count');
  const [page, setPage] = useState(1);
  const rows = useMemo(() => (summary.neighborhoods || []).filter((row) => row.label_bg.toLocaleLowerCase('bg-BG').includes(query.trim().toLocaleLowerCase('bg-BG'))).sort((a, b) => {
    if (sort === 'name') return a.label_bg.localeCompare(b.label_bg, 'bg');
    if (sort === 'count') return b.count - a.count || a.label_bg.localeCompare(b.label_bg, 'bg');
    const key = sort === 'mean' ? 'mean_eur_per_sqm' : 'median_eur_per_sqm';
    return (numeric(headlineMetric(a)[key]) ?? Infinity) - (numeric(headlineMetric(b)[key]) ?? Infinity) || b.count - a.count;
  }), [summary.neighborhoods, query, sort]);
  const pages = Math.max(1, Math.ceil(rows.length / 12));
  const currentPage = Math.min(page, pages);
  const visible = rows.slice((currentPage - 1) * 12, currentPage * 12);
  const maxMedian = Math.max(1, ...rows.map((row) => numeric(headlineMetric(row).median_eur_per_sqm) || 0));
  return <section className="market-section market-neighborhood-section" aria-labelledby="market-neighborhood-title">
    <div className="market-section-heading"><div><h2 id="market-neighborhood-title">{tr('tableTitle')}</h2><p>{tr('tableHelp')}</p></div><div className="market-table-controls"><label className="market-search-field"><Search size={16} /><input type="search" value={query} onChange={(event) => { setQuery(event.target.value); setPage(1); }} placeholder={tr('searchNeighborhood')} aria-label={tr('searchNeighborhood')} /></label><select value={sort} onChange={(event) => { setSort(event.target.value); setPage(1); }} aria-label={tr('order')}><option value="count">{tr('orderCount')}</option><option value="median">{tr('orderMedian')}</option><option value="mean">{tr('orderMean')}</option><option value="name">{tr('orderName')}</option></select></div></div>
    <div className="market-table-wrap"><table className="market-neighborhood-table"><thead><tr><th scope="col">{tr('neighborhood')}</th><th scope="col">{tr('count')}</th><th scope="col">{tr('sample')}</th><th scope="col">{tr('mean')}</th><th scope="col">{tr('medianColumn')}</th><th scope="col">{tr('medianPrice')}</th></tr></thead><tbody>{visible.map((row) => { const metric = headlineMetric(row); return <tr key={row.key}><th scope="row"><button type="button" onClick={() => onSelect(row.key)} aria-label={tr('viewNeighborhood', { name: row.label_bg })}>{row.label_bg}<ArrowUpRight size={13} /></button></th><td>{formatNumber(row.count, lang)}</td><td>{formatNumber(metric.priced_count, lang)}{metric.vat_basis === 'unknown' && <small>{tr('vatUnknown')}</small>}{metric.priced_count < 8 && <small>{tr('smallSample')}</small>}</td><td>{formatNumber(metric.mean_eur_per_sqm, lang)}</td><td className="market-median-cell"><strong>{formatNumber(metric.median_eur_per_sqm, lang)}</strong><span className="market-price-bar" aria-hidden="true"><i style={{ width: `${Math.max(0, Math.min(100, (numeric(metric.median_eur_per_sqm) || 0) / maxMedian * 100))}%` }} /></span></td><td>{formatNumber(metric.median_price_eur, lang)}{numeric(metric.median_price_eur) !== null && ' €'}</td></tr>; })}</tbody></table>{visible.length === 0 && <p className="market-empty">{tr('emptyNeighborhoods')}</p>}</div>
    <div className="market-table-footer"><span>{tr('tableRange', { from: rows.length ? (currentPage - 1) * 12 + 1 : 0, to: Math.min(currentPage * 12, rows.length), total: rows.length })}</span><Pagination page={currentPage} pages={pages} onPage={setPage} /></div>
  </section>;
}

function MarketListings({ summary, sectionRef, externalSelection, active = true }) {
  const { lang, tr } = useText();
  const [draft, setDraft] = useState({ ...EMPTY_FILTERS });
  const [filters, setFilters] = useState({ ...EMPTY_FILTERS });
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [rangeError, setRangeError] = useState(false);
  const [view, setView] = useState('list');
  const [mapVisited, setMapVisited] = useState(false);
  const [targetedFocus, setTargetedFocus] = useState(null);
  const [referenceLabel, setReferenceLabel] = useState('');
  const [moreOpen, setMoreOpen] = useState(false);
  const [state, setState] = useState({ loading: true, error: false, data: null });
  const focusSequence = useRef(0);
  const mapSectionRef = useRef(null);
  const listReturn = useRef(null);
  const returnToListPending = useRef(false);
  const loadedListQuery = useRef('');
  const listingQuery = JSON.stringify({ filters, page, revision, snapshot: summary.snapshot_id });
  const options = summary.filter_options || {};
  useEffect(() => {
    if (!externalSelection) return;
    const next = { ...EMPTY_FILTERS, ...externalSelection.filters };
    setDraft(next); setFilters(next); setPage(1); setRangeError(false); setReferenceLabel(''); setView('list'); setTargetedFocus(null); listReturn.current = null;
  }, [externalSelection]);
  useEffect(() => {
    if (!active || view !== 'list') return undefined;
    if (loadedListQuery.current === listingQuery) return undefined;
    const controller = new AbortController();
    setState((previous) => ({ ...previous, loading: true, error: false }));
    marketApi.listings({ ...filters, deals_only: filters.deals_only ? 1 : undefined, page, page_size: 24 }, controller.signal).then((data) => { if (!controller.signal.aborted) { loadedListQuery.current = listingQuery; setState({ loading: false, error: false, data }); } }).catch(() => { if (!controller.signal.aborted) setState({ loading: false, error: true, data: null }); });
    return () => controller.abort();
  }, [active, filters, listingQuery, page, revision, summary.snapshot_id, view]);
  useEffect(() => {
    if (!active || view !== 'list' || !returnToListPending.current || !listReturn.current || state.loading || loadedListQuery.current !== listingQuery) return undefined;
    const frame = window.requestAnimationFrame(() => {
      const previous = listReturn.current;
      if (!previous) return;
      const workspace = sectionRef.current?.closest('.market-workspace');
      if (workspace) workspace.scrollTop = previous.scrollTop;
      const button = previous.button?.isConnected ? previous.button : Array.from(sectionRef.current?.querySelectorAll('.market-offer-map-action[data-offer-id]') || []).find((item) => item.dataset.offerId === previous.offerId);
      button?.focus({ preventScroll: true });
      returnToListPending.current = false;
    });
    return () => window.cancelAnimationFrame(frame);
  }, [active, listingQuery, sectionRef, state.data, state.loading, view]);
  useEffect(() => {
    if (!active || view !== 'map' || !targetedFocus) return undefined;
    const frame = window.requestAnimationFrame(() => mapSectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
    return () => window.cancelAnimationFrame(frame);
  }, [active, targetedFocus, view]);
  const typing = useRef(0);
  useEffect(() => () => window.clearTimeout(typing.current), []);
  function commit(next) {
    window.clearTimeout(typing.current);
    for (const [min, max] of [['min_area', 'max_area'], ['min_price', 'max_price']]) {
      if ([min, max].some((key) => next[key] !== '' && (!Number.isFinite(Number(next[key])) || Number(next[key]) < 0)) || (next[min] !== '' && next[max] !== '' && Number(next[min]) > Number(next[max]))) { setRangeError(true); return; }
    }
    setRangeError(false); setFilters({ ...next }); setPage(1); setTargetedFocus(null); listReturn.current = null;
  }
  /** A choice applies at once; a typed number applies after a short pause. */
  function update(key, value, wait = false) {
    const next = { ...draft, [key]: value };
    setDraft(next); window.clearTimeout(typing.current);
    if (wait) typing.current = window.setTimeout(() => commit(next), 700); else commit(next);
  }
  function clearAll() { const next = { ...EMPTY_FILTERS, sort: filters.sort }; setDraft(next); setReferenceLabel(''); commit(next); }
  function showLocation(location, button, offerId) {
    const workspace = sectionRef.current?.closest('.market-workspace');
    listReturn.current = { scrollTop: workspace?.scrollTop || 0, button, offerId };
    returnToListPending.current = false;
    focusSequence.current += 1;
    setTargetedFocus({ id: focusSequence.current, location }); setMapVisited(true); setView('map');
  }
  function showList() { if (view === 'list') return; returnToListPending.current = Boolean(listReturn.current); setView('list'); }
  function chooseReference(area) {
    const next = { ...filters, location_key: area.key };
    setDraft(next); setFilters(next); setReferenceLabel(area.label_bg); setPage(1); setView('list'); setRangeError(false); setTargetedFocus(null); listReturn.current = null;
  }
  function clearReference() {
    setDraft((previous) => ({ ...previous, location_key: '' }));
    setFilters((previous) => ({ ...previous, location_key: '' }));
    setReferenceLabel(''); setPage(1); setTargetedFocus(null); listReturn.current = null;
  }
  function clearApplied(key) {
    window.clearTimeout(typing.current);
    setFilters((previous) => ({ ...previous, [key]: EMPTY_FILTERS[key] }));
    setDraft((previous) => ({ ...previous, [key]: EMPTY_FILTERS[key] }));
    setPage(1); setRangeError(false); setTargetedFocus(null); listReturn.current = null;
  }
  // Shown in the bar itself, so they need no separate chip.
  const barKeys = ['neighborhood', 'type', 'max_price', 'min_area', 'sort', 'location_key'];
  const filterLabels = {
    neighborhood: options.neighborhoods?.find((item) => item.key === filters.neighborhood)?.label_bg || filters.neighborhood,
    type: typeText(options.types?.find((item) => item.key === filters.type)?.label_bg || filters.type, lang),
    vat: vatText(filters.vat, tr), seller: sellerText(filters.seller, tr), precision: precisionText(filters.precision, tr),
    construction_type: featureLabel('construction_type', filters.construction_type, lang), furnishing: featureLabel('furnishing', filters.furnishing, lang), elevator: featureLabel('elevator', filters.elevator, lang),
    min_discount: lang === 'bg' ? `Поне ${filters.min_discount}% под сходните` : `At least ${filters.min_discount}% below similar`, min_area: `${tr('minArea')}: ${filters.min_area}`, max_area: `${tr('maxArea')}: ${filters.max_area}`,
    min_price: `${tr('minPrice')}: ${filters.min_price}`, max_price: `${tr('maxPrice')}: ${filters.max_price}`, deals_only: tr('onlyDeals'),
    change: tr({ new: 'newOffer', price_drop: 'priceDrop', became_eligible: 'newlyEligible' }[filters.change] || 'anyChange'),
  };
  const hiddenKeys = Object.keys(filterLabels).filter((key) => !barKeys.includes(key) && filters[key] !== EMPTY_FILTERS[key] && filters[key] !== '');
  const anyFilter = hiddenKeys.length > 0 || barKeys.some((key) => key !== 'sort' && filters[key] !== EMPTY_FILTERS[key]);
  const items = Array.isArray(state.data?.items) ? state.data.items : [];
  const bg = lang === 'bg';
  const select = (key, label, choices, any) => <label key={key} className="offers-field"><span>{label}</span><select value={draft[key]} onChange={(event) => update(key, event.target.value)}><option value="">{any}</option>{choices.map(([value, text]) => <option key={value} value={value}>{text}</option>)}</select></label>;
  const number = (key, label) => <label key={key} className={`offers-field${barKeys.includes(key) ? ' is-secondary' : ''}`}><span>{label}</span><input type="number" min="0" max={key.endsWith('area') ? 100000 : 10000000000} step="any" inputMode="decimal" value={draft[key]} aria-invalid={rangeError || undefined} onChange={(event) => update(key, event.target.value, true)} placeholder="—" /></label>;
  const all = bg ? 'Всички' : 'All';
  return <section className="offers-section" ref={sectionRef} aria-labelledby="market-listings-title">
    <form className="offers-filters" onSubmit={(event) => { event.preventDefault(); commit(draft); }} aria-label={bg ? 'Филтри за обявите' : 'Listing filters'}>
      <div className={`offers-filter-bar${moreOpen ? ' is-open' : ''}`}>
        {select('neighborhood', tr('neighborhood'), (options.neighborhoods || []).map((item) => [item.key, `${item.label_bg} (${item.count})`]), all)}
        {select('type', bg ? 'Стаи' : 'Rooms', (options.types || []).map((item) => [item.key, typeText(item.label_bg, lang).toLocaleLowerCase(bg ? 'bg' : 'en')]), all)}
        {number('max_price', bg ? 'Цена до, €' : 'Price up to, €')}
        {number('min_area', bg ? 'Площ от, м²' : 'Area from, m²')}
        <button type="button" className="offers-more-button" aria-expanded={moreOpen} aria-controls="offers-more-filters" onClick={() => setMoreOpen(!moreOpen)}><Filter size={16} aria-hidden="true" />{bg ? 'Още филтри' : 'More filters'}{hiddenKeys.length > 0 && <b>{hiddenKeys.length}</b>}<ChevronDown size={15} aria-hidden="true" /></button>
      </div>
      <div className="offers-filter-more" id="offers-more-filters" hidden={!moreOpen}>
        {select('min_discount', bg ? 'Под сходните обяви' : 'Below similar listings', [10, 20, 30, 40].map((n) => [String(n), bg ? `с поне ${n}%` : `by at least ${n}%`]), bg ? 'Без значение' : 'Any')}
        {number('min_price', bg ? 'Цена от, €' : 'Price from, €')}
        {number('max_area', bg ? 'Площ до, м²' : 'Area up to, m²')}
        {select('change', bg ? 'Ново' : 'What’s new', [['new', tr('newOffer')], ['price_drop', tr('priceDrop')], ['became_eligible', tr('newlyEligible')]], all)}
        {select('seller', tr('seller'), ['agency', 'private', 'unknown'].map((key) => [key, sellerText(key, tr)]), all)}
        {select('vat', tr('vat'), (options.vat_bases || []).map((item) => [item.key, vatText(item.key, tr)]), all)}
        {[['construction_type', bg ? 'Конструкция' : 'Construction'], ['furnishing', bg ? 'Обзавеждане' : 'Furnishing'], ['elevator', bg ? 'Асансьор' : 'Lift']].map(([field, label]) => select(field, label, Object.keys(FEATURE_LABELS[field]).map((key) => [key, featureLabel(field, key, lang)]), all))}
        {select('precision', tr('precision'), ['street', 'neighborhood', 'unknown'].map((key) => [key, precisionText(key, tr)]), all)}
      </div>
      {rangeError && <p className="offers-range-error" role="alert">{tr('rangeError')}</p>}
    </form>
    <div className="offers-results-bar">
      <h2 id="market-listings-title" tabIndex={-1} aria-live="polite">{numeric(state.data?.total) !== null ? `${formatNumber(state.data.total, lang)} ${state.data.total === 1 ? (bg ? 'обява' : 'listing') : (bg ? 'обяви' : 'listings')}` : (bg ? 'Обяви' : 'Listings')}</h2>
      <label className="offers-sort"><span>{tr('order')}</span><select value={draft.sort} onChange={(event) => update('sort', event.target.value)}><option value="discount">{bg ? 'Най-много под сходните' : 'Furthest below similar'}</option><option value="price">{tr('sortPrice')}</option><option value="eur_per_sqm">{tr('sortUnit')}</option><option value="newest">{bg ? 'Най-нови' : 'Newest'}</option></select></label>
      <div className="offers-view" role="group" aria-label={tr('viewMode')}><button type="button" aria-pressed={view === 'list'} onClick={showList}><List size={16} aria-hidden="true" />{tr('listView')}</button><button type="button" aria-pressed={view === 'map'} onClick={() => { setMapVisited(true); setView('map'); }}><MapIcon size={16} aria-hidden="true" />{bg ? 'Карта' : 'Map'}</button></div>
    </div>
    {anyFilter && <div className="offers-applied">
      {filters.location_key && <button type="button" onClick={clearReference} aria-label={tr('clearReference')}><MapPin size={13} aria-hidden="true" />{referenceLabel || filters.location_key}<X size={13} aria-hidden="true" /></button>}
      {[...['max_price', 'min_area'].filter((key) => filters[key] !== ''), ...hiddenKeys].map((key) => <button type="button" key={key} className={barKeys.includes(key) ? 'is-phone-only' : undefined} onClick={() => clearApplied(key)} aria-label={`${bg ? 'Премахни' : 'Remove'}: ${filterLabels[key]}`}>{filterLabels[key]}<X size={13} aria-hidden="true" /></button>)}
      <button type="button" className="offers-clear" onClick={clearAll}>{tr('reset')}</button>
    </div>}
    <div hidden={view !== 'list'} className={`offers-results${state.loading && items.length ? ' is-refreshing' : ''}`} aria-busy={view === 'list' && state.loading}>{state.loading && !items.length ? <div className="offer-grid" role="status" aria-label={tr('listingsLoading')}>{Array.from({ length: 6 }, (_, index) => <div className="offer-card is-placeholder" key={index} aria-hidden="true"><i /><i /><i /><i /></div>)}</div> : state.error ? <div className="market-empty" role="alert"><p>{tr('listingsError')}</p><button className="market-button" type="button" onClick={() => setRevision((n) => n + 1)}><RefreshCw size={15} />{tr('retry')}</button></div> : items.length === 0 ? <div className="market-empty"><p>{tr('emptyListings')}</p>{anyFilter && <button className="market-button" type="button" onClick={clearAll}>{tr('reset')}</button>}</div> : <><div className="offer-grid">{items.map((offer) => <OfferCard key={offer.id} offer={offer} mode={state.data?.mode || summary.mode} onShowLocation={showLocation} />)}</div><Pagination page={state.data?.page || page} pages={state.data?.pages || 1} busy={state.loading} onPage={(next) => { setPage(next); sectionRef.current?.scrollIntoView({ block: 'start' }); }} /></>}</div>
    {mapVisited && <div hidden={view !== 'map'} ref={mapSectionRef}><Suspense fallback={<div className="market-loading" role="status"><Loader2 size={21} className="animate-spin" />{tr('listingsLoading')}</div>}><OffersMap summary={summary} filters={filters} active={active && view === 'map'} onSelectReference={chooseReference} targetedFocus={targetedFocus} onReturnToList={showList} /></Suspense></div>}
  </section>;
}

function EnrichmentCoverage({ summary }) {
  const { lang, tr } = useText();
  const counts = summary.counts || {};
  if (numeric(counts.description_analyzed_count) === null && numeric(counts.located_count) === null) return null;
  const classified = (numeric(counts.seller_types?.agency) || 0) + (numeric(counts.seller_types?.private) || 0);
  return <aside className="market-enrichment-coverage" aria-label={tr('analysisTitle')}><div>{numeric(counts.located_count) !== null && <span><MapPin size={14} />{tr('locatedCoverage', { n: formatNumber(counts.located_count, lang) })}</span>}<span><ShieldCheck size={14} />{tr('sellerCoverage', { n: formatNumber(classified, lang) })}</span>{numeric(counts.description_analyzed_count) !== null && <span><Layers3 size={14} />{tr('analysisCoverage', { n: formatNumber(counts.description_analyzed_count, lang), total: formatNumber(counts.listing_count, lang) })}</span>}</div><p>{tr('analysisCoverageHelp')}</p></aside>;
}

function Methodology({ summary }) {
  const { lang, tr } = useText();
  const series = Array.isArray(summary.history?.series) ? summary.history.series.slice(-8) : [];
  return <section className="market-section market-methodology" aria-labelledby="market-methodology-title"><div className="market-section-heading"><div><h2 id="market-methodology-title">{tr('methodology')}</h2></div><ShieldCheck className="market-heading-icon" size={25} /></div><div className="market-method-grid">{[['Price', BarChart3], ['Peers', Layers3], ['Deals', CircleHelp], ['Source', ExternalLink]].map(([key, Icon]) => <article key={key}><Icon size={20} /><h3>{tr(`methodology${key}`)}</h3><p>{tr(key === 'Peers' && summary.methodology?.method_version >= 2 ? 'methodologyPeersV2Help' : `methodology${key}Help`)}</p></article>)}</div><details className="market-history"><summary><CalendarDays size={16} />{tr('history')}<ChevronDown size={16} /></summary>{series.length <= 1 ? <p>{tr('historyEmpty')}</p> : <><p>{tr('historyHelp', { n: series.length })}</p><div className="market-history-series">{series.map((point, index) => <div key={`${point.captured_at}-${index}`}><span>{formatDate(point.captured_at, lang)}</span><strong>{formatNumber(point.median_eur_per_sqm, lang)} {tr('unit')}</strong><small>{formatNumber(point.listing_count, lang)} {tr('count').toLocaleLowerCase()}</small></div>)}</div></>}</details><div className="market-method-footer"><a href="https://www.imot.bg/" target="_blank" rel="noreferrer">{tr('sourceLink')}<ArrowUpRight size={14} /></a><span>{tr('captured', { date: formatDate(summary.captured_at, lang, true) })}</span></div></section>;
}

function MarketDashboardContent({ onSummaryChange, onAlertCountChange, active = true }) {
  const { lang, tr } = useText();
  const id = useId();
  const [tab, setTab] = useState('listings');
  const [visited, setVisited] = useState(() => ({ listings: active, statistics: false }));
  const [alertCount, setAlertCount] = useState(0);
  const [revision, setRevision] = useState(0);
  const [state, setState] = useState({ loading: true, error: false, backgroundError: false, data: null });
  const [selection, setSelection] = useState(null);
  const listingsRef = useRef(null);
  const workspaceRef = useRef(null);
  const tabRefs = useRef({});
  const shownTab = useRef('listings');
  const tabScroll = useRef({ listings: 0, statistics: 0, alerts: 0 });
  const consumedSelection = useRef(null);
  const tabs = [['listings', lang === 'bg' ? 'Обяви' : 'Listings', List], ['statistics', lang === 'bg' ? 'Статистика' : 'Statistics', BarChart3], ['alerts', lang === 'bg' ? 'Известия' : 'Alerts', Bell]];
  const reportAlerts = useCallback((count) => { setAlertCount(count); onAlertCountChange?.(count); }, [onAlertCountChange]);
  function changeTab(next) {
    if (next === tab) return;
    tabScroll.current[tab] = workspaceRef.current?.scrollTop || 0;
    if (next !== 'alerts') setVisited((previous) => previous[next] ? previous : { ...previous, [next]: true });
    setTab(next);
  }
  function tabKey(event, current) {
    const order = tabs.map(([key]) => key);
    const index = order.indexOf(current);
    const next = event.key === 'ArrowRight' ? order[(index + 1) % order.length] : event.key === 'ArrowLeft' ? order[(index + order.length - 1) % order.length] : event.key === 'Home' ? order[0] : event.key === 'End' ? order[order.length - 1] : null;
    if (!next) return;
    event.preventDefault(); changeTab(next); tabRefs.current[next]?.focus();
  }
  useEffect(() => {
    if (active && tab !== 'alerts') setVisited((previous) => previous[tab] ? previous : { ...previous, [tab]: true });
  }, [active, tab]);
  useEffect(() => {
    if (!active || shownTab.current === tab) return undefined;
    const frame = window.requestAnimationFrame(() => {
      if (workspaceRef.current) workspaceRef.current.scrollTop = tabScroll.current[tab] || 0;
      shownTab.current = tab;
    });
    return () => window.cancelAnimationFrame(frame);
  }, [active, tab]);
  useEffect(() => {
    if (!active || tab !== 'listings' || !visited.listings || !selection || consumedSelection.current === selection) return undefined;
    const frame = window.requestAnimationFrame(() => {
      consumedSelection.current = selection;
      listingsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      listingsRef.current?.querySelector('h2')?.focus({ preventScroll: true });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [active, selection, tab, visited.listings]);
  useEffect(() => {
    const controller = new AbortController();
    let pending = false;
    let lastAttempt = 0;
    async function load(quiet) {
      if (pending || controller.signal.aborted) return;
      pending = true; lastAttempt = Date.now();
      if (!quiet) setState((previous) => ({ ...previous, loading: !previous.data, error: false, backgroundError: false }));
      try {
        const data = await marketApi.summary(controller.signal);
        if (!controller.signal.aborted) setState((previous) => ({ loading: false, error: false, backgroundError: false, checkedAt: Date.now(), data: previous.data?.snapshot_id === data?.snapshot_id ? previous.data : data }));
      } catch {
        if (!controller.signal.aborted) setState((previous) => ({ ...previous, loading: false, error: !previous.data, backgroundError: Boolean(previous.data) }));
      } finally { pending = false; }
    }
    load(false);
    const timer = window.setInterval(() => { if (document.visibilityState === 'visible') load(true); }, 60000);
    function onVisible() { if (document.visibilityState === 'visible' && Date.now() - lastAttempt >= 60000) load(true); }
    document.addEventListener('visibilitychange', onVisible);
    return () => { controller.abort(); window.clearInterval(timer); document.removeEventListener('visibilitychange', onVisible); };
  }, [revision]);
  function showListings(filters) { setVisited((previous) => ({ ...previous, listings: true })); setSelection({ filters, id: Date.now() }); changeTab('listings'); }
  const summary = state.data;
  const historical = summary?.mode === 'historical_bootstrap';
  const captured = Date.parse(summary?.captured_at || '');
  const stale = summary && !historical && (!Number.isFinite(captured) || Date.now() - captured > 48 * 3600 * 1000);
  const range = summary?.coverage?.source_date_min && summary?.coverage?.source_date_max ? `${formatDate(summary.coverage.source_date_min, lang)} – ${formatDate(summary.coverage.source_date_max, lang)}` : formatDate(summary?.captured_at, lang);
  const headline = headlineMetric(summary?.totals);
  useEffect(() => { if (summary) onSummaryChange?.(summary); }, [onSummaryChange, summary]);
  return <main ref={workspaceRef} className="market-workspace market-workspace-tabs"><div className="market-shell">
    <header className="offers-header"><h1>{lang === 'bg' ? 'Обяви и цени' : 'Listings and prices'}</h1><p>{summary ? (lang === 'bg' ? `Апартаменти в София и околностите от imot.bg · обновено ${formatDate(summary.captured_at, lang, true)}` : `Apartments in and around Sofia from imot.bg · updated ${formatDate(summary.captured_at, lang, true)}`) : tr('loading')}</p></header>
    <div className="market-workspace-tablist" role="tablist" aria-label={lang === 'bg' ? 'Обяви, статистика и известия' : 'Listings, statistics and alerts'}>{tabs.map(([key, label, Icon]) => <button key={key} ref={(node) => { tabRefs.current[key] = node; }} type="button" role="tab" id={`${id}-tab-${key}`} aria-controls={`${id}-panel-${key}`} aria-selected={tab === key} tabIndex={tab === key ? 0 : -1} onClick={() => changeTab(key)} onKeyDown={(event) => tabKey(event, key)}><Icon size={17} aria-hidden="true" /><span>{label}</span>{key === 'alerts' && alertCount > 0 && <b>{formatNumber(alertCount, lang)}</b>}</button>)}</div>
    {state.loading ? <div className="market-loading"><Loader2 size={28} className="animate-spin" /><span>{tr('loading')}</span></div> : state.error || !summary ? <div className="market-empty market-main-error" role="alert"><Info size={25} /><p>{tr('loadError')}</p><button className="market-button is-primary" type="button" onClick={() => setRevision((n) => n + 1)}><RefreshCw size={15} />{tr('retry')}</button></div> : <>
      {state.backgroundError && <p className="market-inline-note is-warning" role="status"><Info size={15} />{tr('backgroundError')}</p>}
      {historical && <details className="market-data-notice"><summary><Clock3 size={17} aria-hidden="true" /><span><strong>{tr('archive')} · {range}</strong><small>{lang === 'bg' ? 'Наличността на обявите сега не е проверена.' : 'Current listing availability is not verified.'}</small></span><ChevronDown size={15} aria-hidden="true" /></summary><p>{tr('archiveHelp', { period: range })}</p></details>}
      {!historical && (stale || summary.history?.baseline) && <p className="market-inline-note is-warning"><Info size={15} />{tr(stale ? 'stale' : summary.history?.methodology_changed ? 'methodBaseline' : 'baseline')}</p>}
      <div role="tabpanel" id={`${id}-panel-listings`} aria-labelledby={`${id}-tab-listings`} hidden={tab !== 'listings'} tabIndex={0}>{visited.listings && <MarketListings summary={summary} sectionRef={listingsRef} externalSelection={selection} active={active && tab === 'listings'} />}</div>
      <div role="tabpanel" id={`${id}-panel-statistics`} aria-labelledby={`${id}-tab-statistics`} hidden={tab !== 'statistics'} tabIndex={0}>{visited.statistics && <>
      <div className="market-stats-grid"><article><span>{tr('ads')}</span><strong>{formatNumber(summary.counts?.listing_count, lang)}</strong><p>{tr('adHint')}</p></article><article><span>{tr('neighborhoods')}</span><strong>{formatNumber(summary.coverage?.neighborhood_count ?? summary.neighborhoods?.length, lang)}</strong><p>{tr('pricedHint', { n: formatNumber(summary.counts?.priced_count, lang) })}</p></article><article className="is-emphasis"><span>{tr('median')}</span><strong>{formatNumber(headline.median_eur_per_sqm, lang)}<small> €</small></strong><p>{tr('medianHint', { n: formatNumber(headline.priced_count, lang), vat: vatText(headline.vat_basis, tr) })}</p></article><article><span>{tr('opportunities')}</span><strong>{formatNumber(summary.counts?.eligible_count, lang)}</strong><p>{tr('opportunityHint')}</p></article></div>
      <NeighborhoodTable summary={summary} onSelect={(neighborhood) => showListings({ neighborhood })} />
      <details className="market-method-disclosure market-top-disclosure"><summary><TrendingDown size={17} />{lang === 'bg' ? 'Примери с цена под сравнимата медиана' : 'Examples below the comparable median'}<ChevronDown size={16} /></summary><section className="market-section market-top-section" aria-labelledby="market-top-title">
        <div className="market-section-heading"><div><h2 id="market-top-title">{tr('topTitle')}</h2><p>{tr('topHelp')}</p></div><button className="market-button" type="button" onClick={() => showListings({ deals_only: true, min_discount: 20 })}>{tr('viewAll')}<ArrowRight size={15} /></button></div>
        {summary.top_offers?.length ? <div className="offer-grid">{summary.top_offers.slice(0, 6).map((offer) => <OfferCard key={offer.id} offer={offer} mode={summary.mode} />)}</div> : <p className="market-empty">{tr('noTop')}</p>}
      </section></details>
      <details className="market-method-disclosure"><summary><Layers3 size={17} />{tr('scope')}<ChevronDown size={16} /></summary><div className="offers-coverage">
      <div className="market-scope"><span>{tr('scope')}</span><p>{lang === 'bg' ? summary.coverage?.scope_bg || 'Обяви за апартаменти в София и населените места в каталога' : 'Apartment listings in Sofia and settlements in the source catalogue · advertised asking prices'}{summary.coverage?.construction_year_min && <small>{tr('constructionScope', { year: summary.coverage.construction_year_min })}</small>}</p></div>
      <EnrichmentCoverage summary={summary} />
      </div></details>
      <details className="market-method-disclosure"><summary><ShieldCheck size={17} />{tr('methodology')}<ChevronDown size={16} /></summary><Methodology summary={summary} /></details>
      </>}</div>
      <div role="tabpanel" id={`${id}-panel-alerts`} aria-labelledby={`${id}-tab-alerts`} hidden={tab !== 'alerts'} tabIndex={0}><AlertPanel summary={summary} onCountChange={reportAlerts} /></div>
    </>}
  </div></main>;
}

export function MarketTeaser({ onOpen, alertCount = 0 }) {
  const { tr } = useText();
  return <button className="market-teaser" type="button" onClick={onOpen}><span className="market-section-icon"><BarChart3 size={19} /></span><span><strong>{tr('title')}</strong><small>{tr('intro')}</small>{alertCount > 0 && <em className="market-teaser-alert-count"><Bell size={12} />{tr('alertNewCount', { n: alertCount })}</em>}</span><ArrowRight size={16} /></button>;
}

export default function MarketDashboard(props) {
  return <PurchaseCostProvider><MarketDashboardContent {...props} /></PurchaseCostProvider>;
}
