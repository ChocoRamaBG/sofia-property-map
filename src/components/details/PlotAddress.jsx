import React, { useState } from 'react';
import { Check, Copy, ExternalLink, MapPin } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import './PlotAddress.css';

const numbered = (value) => /№\s*\d|(?:бл|вх)\.?\s*\d/i.test(value);
// "ул. ЕКЗАРХ ЙОСИФ" reads as shouting; abbreviations and numerals stay.
const calm = (value) => value.replace(/\p{Lu}{4,}/gu, (word) => /^[IVXLC]+$/.test(word) ? word : word[0] + word.slice(1).toLocaleLowerCase('bg-BG')).replace(/[„“”"]\s*([^„“”"]+?)\s*[„“”"]/g, '„$1“');

/** The address a plot's own documents state after the word "Адрес". */
function documentAddress(sources) {
  const counts = new Map();
  for (const source of sources) for (const document of source.documents || []) for (const value of Object.values(document.raw_fields || {})) {
    const found = typeof value === 'string' && value.match(/(?:^|[,;\n])\s*Адрес(?:\s*:\s*|\s+)([^\n]{4,160})/iu);
    if (found && numbered(found[1])) counts.set(found[1].trim(), (counts.get(found[1].trim()) || 0) + 1);
  }
  return [...counts].sort((a, b) => b[1] - a[1])[0]?.[0] || null;
}

/** Where the plot is, first of all: street and number, copy, and open in a map. */
export default function PlotAddress({ cadastre, sources, plot }) {
  const { pick } = useI18n();
  const [copied, setCopied] = useState(false);
  const official = cadastre?.status !== 'ambiguous' && cadastre?.address ? cadastre.address.trim() : null;
  const stated = official && numbered(official) ? null : documentAddress(sources);
  const address = stated || official;
  const located = plot.lat != null && plot.lng != null;
  if (!address && !located) return null;
  async function copy() { try { await navigator.clipboard.writeText(calm(address)); setCopied(true); window.setTimeout(() => setCopied(false), 1600); } catch { /* The address stays selectable. */ } }
  return <section className="plot-address" aria-label={pick('Адрес на имота', 'Plot address')}>
    <MapPin size={19} aria-hidden="true" />
    <div>
      <strong>{address ? calm(address) : pick('Няма посочен адрес', 'No address stated')}</strong>
      <small>{!address ? pick('Мястото е отбелязано на картата.', 'The place is marked on the map.') : stated ? pick('Адрес от документ за строеж', 'Address from a construction document') : pick('Адрес по кадастъра', 'Address from the cadastre')}</small>
      <div>
        {address && <button type="button" onClick={copy}>{copied ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />}{copied ? pick('Копирано', 'Copied') : pick('Копирай', 'Copy')}</button>}
        {located && <a href={`https://www.google.com/maps/search/?api=1&query=${Number(plot.lat).toFixed(6)},${Number(plot.lng).toFixed(6)}`} target="_blank" rel="noreferrer">{pick('Отвори в Google Maps', 'Open in Google Maps')}<ExternalLink size={13} aria-hidden="true" /></a>}
      </div>
    </div>
  </section>;
}
