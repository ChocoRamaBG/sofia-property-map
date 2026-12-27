import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { realEstateApi } from '@/api/realEstateApi';
import { checkedCollection } from '@/lib/parcelShapes';
import { CITY } from '@/lib/city';

// The list belongs to one city and stays in this browser only.
const KEY = `sofiapermits.my-plots.v1.${CITY.key}`;
export const MY_PLOTS_LIMIT = 100;
const BATCH = 20;

function read() {
  try {
    const stored = JSON.parse(localStorage.getItem(KEY) || '[]');
    const seen = new Set();
    return (Array.isArray(stored) ? stored : []).filter((plot) => typeof plot?.id === 'string' && CITY.parcelId.test(plot.id) && !seen.has(plot.id) && seen.add(plot.id))
      .slice(0, MY_PLOTS_LIMIT).map((plot) => ({ id: plot.id, name: typeof plot.name === 'string' ? plot.name.slice(0, 60) : '' }));
  } catch { return []; }
}

export function useMyPlots() {
  const [plots, setPlots] = useState(read);
  const latest = useRef(plots);
  const save = useCallback((next) => {
    latest.current = next; setPlots(next);
    try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* The list still works until the page closes. */ }
  }, []);
  useEffect(() => {
    const update = (event) => { if (event.key === KEY) { latest.current = read(); setPlots(latest.current); } };
    window.addEventListener('storage', update);
    return () => window.removeEventListener('storage', update);
  }, []);
  /** Returns false when the plot cannot be added. */
  const toggle = useCallback((id) => {
    const current = latest.current;
    if (current.some((plot) => plot.id === id)) save(current.filter((plot) => plot.id !== id));
    else if (!CITY.parcelId.test(id || '') || current.length >= MY_PLOTS_LIMIT) return false;
    else save([...current, { id, name: '' }]);
    return true;
  }, [save]);
  const rename = useCallback((id, name) => save(latest.current.map((plot) => plot.id === id ? { ...plot, name: name.trim().slice(0, 60) } : plot)), [save]);
  const clear = useCallback(() => save([]), [save]);
  return { plots, toggle, rename, clear };
}

/** Loads each chosen plot's shape once. An entry without geometry is a point,
 * and null means the current cadastral extract does not contain the plot. */
export function useMyPlotShapes(plots, enabled) {
  const [shapes, setShapes] = useState({});
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const missing = enabled ? plots.map((plot) => plot.id).filter((id) => !(id in shapes)).slice(0, BATCH).join(',') : '';
  useEffect(() => {
    if (!missing) return undefined;
    const controller = new AbortController();
    setError(false);
    realEstateApi.plotShapes(missing, controller.signal).then((payload) => {
      const data = checkedCollection(payload);
      if (data.status !== 'available') throw new Error('Shapes unavailable');
      const next = Object.fromEntries(missing.split(',').map((id) => [id, null]));
      for (const feature of data.features) next[feature.properties.cadastral_id] = { plot: { ...feature.properties, geometry_bounds: feature.bbox || null }, feature };
      for (const point of data.fallback_points) next[point.cadastral_id] = { plot: point, feature: null };
      if (!controller.signal.aborted) setShapes((current) => ({ ...current, ...next }));
    }).catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, [missing, attempt]);
  const retry = useCallback(() => setAttempt((value) => value + 1), []);
  const items = useMemo(() => plots.map((plot, index) => ({ ...plot, number: index + 1, shape: shapes[plot.id] })), [plots, shapes]);
  return { items, loading: Boolean(missing) && !error, error: Boolean(missing) && error, retry };
}

/** Leaflet bounds around the given plots, or null when none has a location. */
export function plotsBounds(items) {
  const boxes = items.flatMap(({ shape }) => {
    if (!shape) return [];
    const box = shape.feature?.bbox;
    if (box) return [box];
    const { lat, lng } = shape.plot;
    return lat == null || lng == null ? [] : [[Number(lng), Number(lat), Number(lng), Number(lat)]];
  });
  return boxes.length ? [[Math.min(...boxes.map((box) => box[1])), Math.min(...boxes.map((box) => box[0]))], [Math.max(...boxes.map((box) => box[3])), Math.max(...boxes.map((box) => box[2]))]] : null;
}
