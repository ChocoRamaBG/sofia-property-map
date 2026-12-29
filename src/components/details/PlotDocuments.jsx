import React from 'react';
import { Building2, FileCheck2, Hammer, PenTool, Zap } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { displayDate } from '@/lib/registerUi';
import './PlotDocuments.css';

const ICONS = { building: Building2, network: Zap, works: Hammer, visa: PenTool, done: FileCheck2 };

/** One document at a time: a button for each, the chosen one below. */
export default function PlotDocuments({ items, total, active, onSelect, showAll, onShowAll, sectionRef, children }) {
  const { lang, pick } = useI18n();
  const hidden = total - items.length;
  const date = (item) => (item.date ? displayDate(item.date, lang) : pick('Без дата', 'No date'));
  return <section className="plot-documents" aria-labelledby="plot-documents-title" ref={sectionRef}>
    <h3 id="plot-documents-title" tabIndex={-1}>{pick('Документи за имота', 'Documents of the plot')}<span>{items.length}</span></h3>
    {items.length > 1 && <div className="plot-documents-list" role="group" aria-label={pick('Избери документ', 'Choose a document')}>{items.map((item) => {
      const Icon = ICONS[item.icon];
      return <button type="button" key={item.id} aria-pressed={item.id === active.id} onClick={() => onSelect(item.id)} style={{ '--document-color': item.color }}>
        <Icon size={17} aria-hidden="true" /><span><strong>{pick(...item.name)}</strong><small>{item.name !== item.register && `${pick(...item.register)} · `}{date(item)}</small></span></button>;
    })}</div>}
    <div className="plot-documents-open" style={{ '--document-color': active.color }}>{items.length === 1 && <p className="plot-documents-name"><strong>{pick(...active.name)}</strong><small>{pick(...active.register)} · {date(active)}</small></p>}{children}</div>
    {(hidden > 0 || showAll) && <button type="button" className="plot-documents-more" onClick={() => onShowAll(!showAll)}>{showAll ? pick('Само документите по филтъра', 'Only documents matching the filter')
      : hidden === 1 ? pick('Покажи и 1 друг документ, който не отговаря на филтъра', 'Also show 1 document that does not match the filter') : pick(`Покажи и други ${hidden} документа, които не отговарят на филтъра`, `Also show ${hidden} documents that do not match the filter`)}</button>}
  </section>;
}
