import React, { useMemo, useRef } from 'react';
import { GeoJSON, Marker, Pane, Tooltip } from 'react-leaflet';
import { divIcon, svg } from 'leaflet';
import { useI18n } from '@/lib/i18n';
import './MyPlots.css';

const HIGHLIGHT = '#e0146a';
const pin = (number, selected) => divIcon({ className: 'my-plot-pin-icon', iconSize: [28, 34], iconAnchor: [14, 33], html: `<span class="my-plot-pin${selected ? ' is-selected' : ''}">${Number(number)}</span>` });

/** Chosen plots stay outlined at every zoom. Line width is in screen pixels, so
 * a small plot remains visible as a mark after zooming out. */
export default function MyPlotsLayer({ items, selectedKey, onSelect }) {
  const { pick } = useI18n();
  const select = useRef(onSelect); select.current = onSelect;
  const renderer = useMemo(() => svg({ padding: 0.3, pane: 'my-plots' }), []);
  const located = items.filter(({ shape }) => shape && shape.plot.lat != null && shape.plot.lng != null);
  return <>
    <Pane name="my-plots" style={{ zIndex: 435 }} />
    {items.filter(({ shape }) => shape?.feature).map(({ id, shape }) => {
      const selected = id === selectedKey;
      const common = { data: shape.feature, renderer, pane: 'my-plots', smoothFactor: 0 };
      return <React.Fragment key={id}>
        <GeoJSON {...common} interactive={false} style={{ color: '#fff', weight: selected ? 10 : 8, opacity: 0.95, fill: false, lineJoin: 'round' }} />
        <GeoJSON {...common} style={{ color: HIGHLIGHT, weight: selected ? 6 : 4, opacity: 1, fillColor: HIGHLIGHT, fillOpacity: selected ? 0.3 : 0.16, lineJoin: 'round' }} eventHandlers={{ click: () => select.current(shape.plot) }} />
      </React.Fragment>;
    })}
    {located.map(({ id, name, number, shape }) => <Marker key={`${id}:${number}:${id === selectedKey}`} position={[Number(shape.plot.lat), Number(shape.plot.lng)]} icon={pin(number, id === selectedKey)} zIndexOffset={900} title={name || id} alt={pick(`Мой имот ${number}: ${name || id}`, `My plot ${number}: ${name || id}`)} eventHandlers={{ click: () => select.current(shape.plot) }}>
      <Tooltip direction="top" offset={[0, -32]}><strong>{name || id}</strong>{name && <span className="point-tooltip-status">{id}</span>}</Tooltip>
    </Marker>)}
  </>;
}
