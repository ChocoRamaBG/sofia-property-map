import React, { useCallback, useEffect, useState } from 'react';
import { ChevronDown, Loader2, Sparkles } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { CITY, withCity } from '@/lib/city';
import { displayCount, displayDate } from '@/lib/registerUi';
import { realEstateApi } from '@/api/realEstateApi';
import './NewsPanel.css';

const PREVIEW = 6;
const LABELS = {
  building_permits: { bg: ['ново разрешение за строеж', 'нови разрешения за строеж'], en: ['new building permit', 'new building permits'], one: ['Разрешение за строеж', 'Building permit'] },
  exploitation_certificates: { bg: ['нов Акт 16', 'нови Акт 16'], en: ['new Act 16', 'new Act 16 certificates'], one: ['Акт 16', 'Act 16'] },
  projecting_visas: { bg: ['нова виза за проектиране', 'нови визи за проектиране'], en: ['new design visa', 'new design visas'], one: ['Виза за проектиране', 'Design visa'] },
  companies: { bg: ['фирма добавена към имот на сайта', 'фирми добавени към имоти на сайта'], en: ['company added to a plot on the site', 'companies added to plots on the site'] },
};
const total = (update) => Object.values(update.counts).reduce((sum, value) => sum + value, 0);

function Update({ update, onOpen, opening, failed }) {
  const { lang, pick } = useI18n();
  const [all, setAll] = useState(false);
  const items = update.items || [];
  const lines = Object.entries(update.counts).map(([code, count]) => {
    const label = LABELS[code]?.[lang];
    return [code, `${displayCount(count, lang)} ${label ? label[count === 1 ? 0 : 1] : `${pick(count === 1 ? 'нов запис' : 'нови записа', count === 1 ? 'new record' : 'new records')} · ${update.labels?.[code]?.[lang === 'bg' ? 0 : 1] || pick('Планиране', 'Planning')}`}`];
  });
  if (update.changed) lines.push(['changed', `${displayCount(update.changed, lang)} ${pick(update.changed === 1 ? 'променен документ' : 'променени документа', update.changed === 1 ? 'changed document' : 'changed documents')}`]);
  return <li className="news-update">
    <h2>{displayDate(update.at, lang)}</h2>
    <ul className="news-counts">{lines.map(([code, text]) => <li key={code}>{text}</li>)}</ul>
    {items.length > 0 && <ul className="news-plots">{(all ? items : items.slice(0, PREVIEW)).map((item) => {
      const key = `${item.code}-${item.plot}-${item.issued_at}`;
      return <li key={key}><button type="button" onClick={() => onOpen(item.plot)} disabled={opening === item.plot}>
        <span><strong>{LABELS[item.code]?.one[lang === 'bg' ? 0 : 1] || pick('Документ', 'Document')}</strong>{item.large && <em>{pick('голяма сграда', 'large building')}</em>}</span>
        <small>{item.plot}{item.issued_at ? ` · ${displayDate(item.issued_at, lang)}` : ''}</small>
        {opening === item.plot && <Loader2 size={14} className="animate-spin" aria-hidden="true" />}
      </button>{failed === item.plot && <p role="alert">{pick('Имотът не може да се покаже сега.', 'This plot cannot be shown now.')}</p>}</li>;
    })}</ul>}
    {!all && items.length > PREVIEW && <button type="button" className="news-more" onClick={() => setAll(true)}>{pick(`Покажи още ${items.length - PREVIEW}`, `Show ${items.length - PREVIEW} more`)}</button>}
  </li>;
}

/** What the latest automatic updates added in this city. */
export default function NewsPanel({ onOpenPlot }) {
  const { lang, pick } = useI18n();
  const [news, setNews] = useState(null);
  const [opening, setOpening] = useState(null);
  const [failed, setFailed] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    fetch(withCity(new URL('./news.php', window.location.href)), { headers: { Accept: 'application/json' }, signal: controller.signal })
      .then((response) => (response.ok ? response.json() : null)).then((data) => { if (Array.isArray(data?.updates)) setNews(data); }).catch(() => {});
    return () => controller.abort();
  }, []);
  const open = useCallback(async (plot) => {
    setOpening(plot); setFailed(null);
    try {
      const found = (await realEstateApi.search(plot)).items?.find((item) => item.cadastral_id === plot);
      if (found) onOpenPlot(found); else setFailed(plot);
    } catch { setFailed(plot); } finally { setOpening(null); }
  }, [onOpenPlot]);
  const checks = Object.values(news?.checked || {}).sort();
  if (!checks.length) return null;
  const latest = news.updates[0];
  // The municipality can refuse automatic reading; then say so instead of
  // letting an old register look checked.
  const registerRefused = CITY.key === 'sofia' && !(Date.now() - new Date(news.checked.registry || 0).getTime() < 15 * 864e5);
  return <details className="news-panel">
    <summary><Sparkles size={16} aria-hidden="true" /><span>{pick('Какво ново', "What's new")}</span>
      <small>{latest ? `${displayCount(total(latest) || latest.changed, lang)} ${pick('на', 'on')} ${displayDate(latest.at, lang)}` : pick('няма промени', 'no changes')}</small><ChevronDown size={14} aria-hidden="true" /></summary>
    <p className="news-checked">{pick('Последна проверка:', 'Last check:')} {displayDate(checks[checks.length - 1], lang)}. {pick('Фирмите проверяваме всеки ден, документите – всеки понеделник.', 'We check companies every day and documents every Monday.')}{CITY.key === 'burgas' && ` ${pick('Разрешенията и Акт 16 за Бургас се добавят ръчно.', 'Permits and Act 16 for Burgas are added by hand.')}`}{registerRefused && ` ${pick('Разрешенията, Акт 16 и визите за София не са проверени: сайтът на общината в момента не допуска автоматично четене.', 'Permits, Act 16 and visas for Sofia were not checked: the municipal site does not currently allow automatic reading.')}`}</p>
    {news.updates.length > 0 ? <ul className="news-updates">{news.updates.map((update) => <Update key={`${update.kind}-${update.at}`} update={update} onOpen={open} opening={opening} failed={failed} />)}</ul>
      : <p>{pick('Няма нови записи от началото на проверките.', 'No new records since the checks began.')}</p>}
  </details>;
}
