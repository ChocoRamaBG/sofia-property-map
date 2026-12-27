import React, { useState } from 'react';
import { AlertCircle, Eye, EyeOff, Loader2, Maximize, MousePointerClick, Pencil, Trash2 } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { REGISTER_COLORS } from '@/lib/registerUi';
import { MY_PLOTS_LIMIT } from '@/lib/myPlots';
import './MyPlots.css';

const DOCUMENTS = [
  ['building_permits', 'has_building_permit', 'Разрешение', 'Permit'],
  ['exploitation_certificates', 'has_exploitation_certificate', 'Акт 16', 'Act 16'],
  ['projecting_visas', 'has_projecting_visa', 'Виза за проектиране', 'Design visa'],
];

/** Every document type linked to the plot, not only the most advanced one. */
function PlotDocuments({ plot }) {
  const { pick } = useI18n();
  const linked = DOCUMENTS.filter(([, flag]) => Number(plot[flag]));
  return <span className="my-plot-documents">{linked.length ? linked.map(([type, , bg, en]) => <em key={type}><i style={{ background: REGISTER_COLORS[type] }} />{pick(bg, en)}</em>) : <em><i style={{ background: REGISTER_COLORS.no_records }} />{pick('Няма свързани документи', 'No linked documents')}</em>}</span>;
}

export default function MyPlotsPanel({ items, loading, error, onRetry, only, onOnlyChange, picking, onPickingChange, selectedKey, onOpen, onShowAll, onRename, onRemove, onClear }) {
  const { lang, pick } = useI18n();
  const [editing, setEditing] = useState(null);
  const [confirming, setConfirming] = useState(false);
  const area = (value) => typeof value === 'number' && value > 0 ? `${Math.round(value).toLocaleString(lang === 'bg' ? 'bg-BG' : 'en-GB')} ${pick('м²', 'm²')}` : null;
  return <section className="my-plots" aria-labelledby="my-plots-title">
    <h1 id="my-plots-title">{pick('Моите имоти', 'My plots')}</h1>
    <button type="button" className="my-plots-pick" aria-pressed={picking} onClick={() => onPickingChange(!picking)}><MousePointerClick size={17} aria-hidden="true" />{picking ? pick('Готово с избирането', 'Done choosing') : pick('Избери имоти от картата', 'Choose plots on the map')}</button>
    {items.length === 0 ? <p className="my-plots-empty">{pick('Още няма избрани имоти. Избери ги от картата или отвори имот и натисни „Добави в Моите имоти“. Границите им ще се виждат и когато отдалечиш картата.', 'No plots chosen yet. Choose them on the map, or open a plot and press “Add to My plots”. Their borders stay visible when you zoom out.')}</p> : <>
      <div className="my-plots-actions">
        <button type="button" aria-pressed={only} onClick={() => onOnlyChange(!only)}>{only ? <Eye size={16} aria-hidden="true" /> : <EyeOff size={16} aria-hidden="true" />}{only ? pick('Покажи и останалите', 'Show the rest') : pick('Скрий останалите', 'Hide the rest')}</button>
        <button type="button" onClick={onShowAll}><Maximize size={16} aria-hidden="true" />{pick('Виж всички', 'View all')}</button>
      </div>
      {error && <p className="my-plots-error" role="alert"><AlertCircle size={15} aria-hidden="true" />{pick('Границите не се заредиха.', 'The borders did not load.')}<button type="button" onClick={onRetry}>{pick('Опитай пак', 'Try again')}</button></p>}
      <ol>{items.map(({ id, name, number, shape }) => <li key={id} className={id === selectedKey ? 'is-selected' : ''}>
        {editing === id ? <form onSubmit={(event) => { event.preventDefault(); onRename(id, new FormData(event.currentTarget).get('name')); setEditing(null); }}>
          <input name="name" autoFocus defaultValue={name} maxLength={60} placeholder={pick('Име, напр. „Парцел до парка“', 'Name, e.g. “Plot by the park”')} aria-label={pick(`Име на имот ${id}`, `Name of plot ${id}`)} onKeyDown={(event) => { if (event.key === 'Escape') setEditing(null); }} />
          <button type="submit">{pick('Запази', 'Save')}</button>
        </form> : <>
          <button type="button" className="my-plots-open" disabled={!shape} onClick={() => onOpen(shape)}>
            <span className="my-plot-number">{number}</span>
            <span><strong>{name || id}</strong><small>{shape ? [name && id, area(shape.plot.area_m2)].filter(Boolean).join(' · ') : shape === null ? pick('Няма го в текущия кадастър', 'Not in the current cadastre') : loading ? <><Loader2 size={11} className="animate-spin" aria-hidden="true" />{pick('Зареждане…', 'Loading…')}</> : id}</small>{shape && <PlotDocuments plot={shape.plot} />}</span>
          </button>
          <button type="button" className="my-plots-icon" title={pick('Преименувай', 'Rename')} aria-label={pick(`Преименувай ${name || id}`, `Rename ${name || id}`)} onClick={() => setEditing(id)}><Pencil size={15} aria-hidden="true" /></button>
          <button type="button" className="my-plots-icon" title={pick('Премахни', 'Remove')} aria-label={pick(`Премахни ${name || id}`, `Remove ${name || id}`)} onClick={() => onRemove(id)}><Trash2 size={15} aria-hidden="true" /></button>
        </>}
      </li>)}</ol>
      <div className="my-plots-foot"><p>{pick(`${items.length} от ${MY_PLOTS_LIMIT}. Списъкът се пази само в този браузър.`, `${items.length} of ${MY_PLOTS_LIMIT}. The list is kept only in this browser.`)}</p>
        <button type="button" onBlur={() => setConfirming(false)} onClick={() => { if (confirming) onClear(); setConfirming(!confirming); }}>{confirming ? pick('Сигурно ли е?', 'Are you sure?') : pick('Изчисти списъка', 'Clear the list')}</button></div>
    </>}
  </section>;
}
