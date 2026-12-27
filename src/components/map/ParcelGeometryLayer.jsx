import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { GeoJSON } from 'react-leaflet';
import { svg } from 'leaflet';
import { realEstateApi } from '@/api/realEstateApi';
import { invalidFilterArea, invalidFilterDates, invalidFilterSearch, propertyFilterParams } from '@/lib/propertyFilters';
import { displayDate, pointType, REGISTER_COLORS } from '@/lib/registerUi';
import { useI18n } from '@/lib/i18n';
import { checkedCollection } from '@/lib/parcelShapes';
import './ParcelGeometryLayer.css';

const MIN_ZOOM = 16;
// Dark register colours disappear on a photo, so satellite uses brighter lines.
const PHOTO_COLORS = { exploitation_certificates: '#3df0ab', building_permits: '#ffb938', projecting_visas: '#c6b5ff', no_records: '#ffffff' };

function safeSource(source, lang) {
  let url = null;
  try { const parsed = new URL(source?.url); if (parsed.protocol === 'https:' && !parsed.username && !parsed.password) url = parsed.href; } catch { /* Missing provenance remains explicitly unknown. */ }
  return { source_url: url, source_name: (lang === 'bg' ? source?.label_bg : source?.label_en) || source?.label_bg || source?.label_en || null, captured_at: source?.captured_at || null };
}
export function useParcelGeometry({ bounds, filters, active, parcelMode, revision = 0 }) {
  const { lang } = useI18n();
  const params = propertyFilterParams(filters || {});
  const invalidFilters = invalidFilterArea(filters) || invalidFilterDates(filters) || invalidFilterSearch(filters);
  const enabled = Boolean(active && parcelMode === 'boundaries' && bounds && Number(bounds.zoom) >= MIN_ZOOM && !invalidFilters);
  const key = JSON.stringify({ bounds: bounds ? [bounds.north, bounds.south, bounds.east, bounds.west, bounds.zoom] : null, params, revision });
  const [state, setState] = useState({ key: null, data: null, status: 'zoom_in' });
  useEffect(() => {
    if (!enabled) return undefined;
    const controller = new AbortController();
    setState({ key, data: null, status: 'loading' });
    const timer = window.setTimeout(() => {
      realEstateApi.boundaries(bounds, filters, controller.signal).then((result) => {
        if (controller.signal.aborted) return;
        const data = checkedCollection(result);
        const status = { available: 'ready', zoom_in: 'zoom_in', too_dense: 'dense', unavailable: 'unavailable' }[data.status];
        setState({ key, data, status });
      }).catch((error) => { if (!controller.signal.aborted && error.name !== 'AbortError') setState({ key, data: null, status: 'error' }); });
    }, 120);
    return () => { controller.abort(); window.clearTimeout(timer); };
  }, [enabled, key]);
  const current = enabled && state.key === key ? state : { key, data: null, status: invalidFilters ? 'unavailable' : enabled ? 'loading' : 'zoom_in' };
  const data = current.status === 'ready' ? current.data : null;
  const status = useMemo(() => ({ status: current.status, min_zoom: MIN_ZOOM, reason: current.data?.reason || null, total: data?.total ?? null, geometry_count: data?.geometry_count ?? null, missing_count: data?.missing_count ?? null, fallback_count: data?.fallback_points.length ?? null, ...safeSource(current.data?.source, lang) }), [current.status, current.data, data, lang]);
  return { data, status, key };
}

function metric(value, lang, unit) {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? `${new Intl.NumberFormat(lang === 'bg' ? 'bg-BG' : 'en-GB', { maximumFractionDigits: 2 }).format(value)} ${unit}` : null;
}

export default function ParcelGeometryLayer({ data, dataKey, selectedKey, hoveredKey, onSelect, onHover, photo = false }) {
  const { lang, t, pick } = useI18n();
  const group = useRef(null);
  const actions = useRef({ onSelect, onHover });
  actions.current = { onSelect, onHover };
  const renderer = useMemo(() => svg({ padding: 0.15, pane: 'parcel-boundaries' }), []);
  const style = useCallback((feature) => {
    const plot = feature.properties;
    const selected = plot.cadastral_id === selectedKey;
    const hovered = plot.cadastral_id === hoveredKey;
    const colors = photo ? PHOTO_COLORS : REGISTER_COLORS;
    const color = colors[pointType(plot)] || colors.no_records;
    return { color: selected ? (photo ? '#ffe14d' : '#173f39') : color, weight: selected ? 3.5 : hovered ? 2.5 : 1.5, opacity: 0.95, fillColor: color, fillOpacity: selected ? 0.3 : hovered ? 0.23 : photo ? 0.04 : 0.1, lineJoin: 'round', lineCap: 'round' };
  }, [selectedKey, hoveredKey, photo]);
  const eachFeature = useCallback((feature, layer) => {
    const plot = feature.properties;
    const source = safeSource(plot.source || data.source, lang);
    const tooltip = document.createElement('div');
    const title = document.createElement('strong'); title.textContent = plot.cadastral_id; tooltip.appendChild(title);
    const rows = [t(`legend.${pointType(plot)}`), pick('Кадастрална граница от отворени данни', 'Cadastral boundary from open data')];
    const area = metric(plot.area_m2, lang, 'm²');
    const perimeter = metric(plot.published_perimeter_m ?? plot.perimeter_m, lang, 'm');
    if (area) rows.push(`${pick('Публикувана площ:', 'Published area:')} ${area}`);
    if (perimeter) rows.push(`${pick('Публикуван периметър:', 'Published perimeter:')} ${perimeter}`);
    rows.push(`${source.source_name || pick('Източникът не е посочен', 'Source not stated')} · ${source.captured_at ? displayDate(source.captured_at, lang) : pick('Непозната дата на извличане', 'Capture date unknown')}`);
    rows.push(pick('За официално трасиране е нужна кадастрална услуга.', 'An official cadastral service is needed for legal setting-out.'));
    for (const text of rows) { const line = document.createElement('span'); line.textContent = text; tooltip.appendChild(line); }
    layer.bindTooltip(tooltip, { sticky: true, direction: 'auto', className: 'parcel-boundary-tooltip', opacity: 1 });
    const selectedPlot = { ...plot, geometry_bounds: feature.bbox || null };
    layer.on({ click: () => actions.current.onSelect?.(selectedPlot), mouseover: () => actions.current.onHover?.(plot.cadastral_id), mouseout: () => actions.current.onHover?.(null) });
    let element;
    const keyboard = (event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); event.stopPropagation(); actions.current.onSelect?.(selectedPlot); } };
    const focus = () => { actions.current.onHover?.(plot.cadastral_id); layer.openTooltip(); };
    const blur = () => { actions.current.onHover?.(null); layer.closeTooltip(); };
    layer.on('add', () => {
      element = layer.getElement();
      if (!element) return;
      element.setAttribute('tabindex', '0'); element.setAttribute('role', 'button');
      element.setAttribute('aria-label', `${pick('Имот', 'Plot')} ${plot.cadastral_id}. ${t(`legend.${pointType(plot)}`)}${area ? `. ${area}` : ''}`);
      element.addEventListener('keydown', keyboard); element.addEventListener('focus', focus); element.addEventListener('blur', blur);
    });
    layer.on('remove', () => { element?.removeEventListener('keydown', keyboard); element?.removeEventListener('focus', focus); element?.removeEventListener('blur', blur); });
  }, [data.source, lang, pick, t]);
  useEffect(() => {
    group.current?.eachLayer((layer) => {
      const selected = layer.feature?.properties?.cadastral_id === selectedKey;
      const element = layer.getElement();
      if (selected) { element?.setAttribute('aria-current', 'true'); layer.bringToFront(); }
      else element?.removeAttribute('aria-current');
    });
  }, [dataKey, lang, selectedKey]);
  return <GeoJSON key={`${dataKey}:${lang}`} ref={group} data={data} renderer={renderer} pane="parcel-boundaries" smoothFactor={0} className="parcel-boundary-path" style={style} onEachFeature={eachFeature} />;
}
