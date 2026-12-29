import React, { useState } from 'react';
import { Marker, Pane, Polyline, Tooltip, useMap, useMapEvents } from 'react-leaflet';
import { divIcon, point } from 'leaflet';
import { useI18n } from '@/lib/i18n';
import { displayDate } from '@/lib/registerUi';
import './DocumentPins.css';

const LIMIT = 10;
const PATHS = {
  building: '<rect x="5" y="3" width="14" height="18" rx="1.5"/><path d="M9 8h1M14 8h1M9 12h1M14 12h1M10 21v-4h4v4"/>',
  network: '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
  works: '<path d="m14 7 3-3 3 3-3 3zM15.5 8.5 5 19a1.8 1.8 0 0 1-2.5-2.5L13 6"/>',
  visa: '<path d="M12 20h8M16 4l4 4L9 19l-5 1 1-5z"/>',
  done: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
};
const icon = (item, active) => divIcon({ className: 'document-pin-icon', iconSize: [36, 36], iconAnchor: [18, 18],
  html: `<span class="document-pin${active ? ' is-active' : ''}" style="--document-color:${item.color}"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${PATHS[item.icon]}</svg></span>` });

/** One pin per document around the open plot, joined to it by a line. */
export default function DocumentPins({ plot, items, activeId, onSelect }) {
  const { lang, pick } = useI18n();
  const map = useMap();
  const [, redraw] = useState(0);
  useMapEvents({ zoomend: () => redraw((value) => value + 1) });
  const centre = [Number(plot.lat), Number(plot.lng)];
  if (items.length < 2 || !centre.every(Number.isFinite)) return null;
  const shown = items.slice(0, LIMIT);
  const active = items.find((item) => item.id === activeId);
  if (active && !shown.includes(active)) shown[LIMIT - 1] = active;
  // A fan above the plot; many documents close into a wider ring.
  const step = shown.length > 6 ? 360 / shown.length : 58;
  const radius = shown.length > 6 ? 88 : 66;
  const origin = map.project(centre);
  const place = (position) => {
    const angle = ((position - (shown.length - 1) / 2) * step - 90) * Math.PI / 180;
    return map.unproject(origin.add(point(Math.cos(angle) * radius, Math.sin(angle) * radius)));
  };
  return <>
    <Pane name="document-lines" style={{ zIndex: 590 }} />
    {shown.map((item, position) => {
      const where = place(position);
      const chosen = item.id === activeId;
      const label = [pick(...item.name), item.name !== item.register && pick(...item.register), item.date && displayDate(item.date, lang)].filter(Boolean).join(' · ');
      return <React.Fragment key={item.id}>
        <Polyline pane="document-lines" interactive={false} positions={[centre, where]} pathOptions={{ color: '#fff', weight: chosen ? 7 : 5, opacity: 0.9 }} />
        <Polyline pane="document-lines" interactive={false} positions={[centre, where]} pathOptions={{ color: item.color, weight: chosen ? 4 : 2, opacity: 1 }} />
        <Marker position={where} icon={icon(item, chosen)} zIndexOffset={chosen ? 1500 : 1400} title={label} alt={label} keyboard eventHandlers={{ click: () => onSelect(item.id) }}>
          <Tooltip direction="top" offset={[0, -16]}><strong>{pick(...item.name)}</strong><span className="point-tooltip-status">{pick(...item.register)}{item.date && ` · ${displayDate(item.date, lang)}`}</span></Tooltip>
        </Marker>
      </React.Fragment>;
    })}
  </>;
}
