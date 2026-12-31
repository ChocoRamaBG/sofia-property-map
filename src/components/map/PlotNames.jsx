import React from 'react';
import { Marker, Pane, useMap } from 'react-leaflet';
import { divIcon } from 'leaflet';
import './PlotNames.css';

const WIDTH = 150;
const HEIGHT = 24;

/** The middle of the largest outline, for a label. */
export function outlineCentre(geometry) {
  const rings = geometry.type === 'Polygon' ? [geometry.coordinates[0]] : geometry.coordinates.map((polygon) => polygon[0]);
  let best = null;
  for (const ring of rings) {
    const [x0, y0] = ring[0];
    let area = 0; let x = 0; let y = 0;
    for (let i = 1; i < ring.length; i += 1) {
      const [ax, ay, bx, by] = [ring[i - 1][0] - x0, ring[i - 1][1] - y0, ring[i][0] - x0, ring[i][1] - y0];
      const cross = ax * by - bx * ay;
      area += cross; x += (ax + bx) * cross; y += (ay + by) * cross;
    }
    if (area && (!best || Math.abs(area) > best.area)) best = { area: Math.abs(area), lat: y0 + y / (3 * area), lng: x0 + x / (3 * area) };
  }
  return best;
}

/** Company names under the points. Names that would overlap are left out; the
 *  next zoom has room for them, and every plot shows its name when opened. */
export default function PlotNames({ items, selectedKey }) {
  const map = useMap();
  const taken = [];
  const shown = [...items].sort((a, b) => (b.id === selectedKey) - (a.id === selectedKey) || a.id.localeCompare(b.id)).filter((item) => {
    const { x, y } = map.project([item.lat, item.lng]);
    const width = Math.min(WIDTH, 16 + (item.name.length + (item.more > 0 ? 4 : 0)) * 7.4);
    if (taken.some((other) => Math.abs(other.x - x) < (other.width + width) / 2 + 4 && Math.abs(other.y - y) < HEIGHT)) return false;
    taken.push({ x, y, width });
    return true;
  });
  return <Pane name="plot-names" style={{ zIndex: 440 }}>
    {shown.map((item) => {
      const label = document.createElement('span');
      label.className = 'plot-name'; label.setAttribute('aria-hidden', 'true');
      const name = document.createElement('span'); name.textContent = item.name; label.appendChild(name);
      if (item.more > 0) { const more = document.createElement('b'); more.textContent = `+${item.more}`; label.appendChild(more); }
      return <Marker key={`${item.id}:${item.name}`} pane="plot-names" position={[item.lat, item.lng]} interactive={false} keyboard={false} icon={divIcon({ className: 'plot-name-icon', iconSize: [0, 0], html: label })} />;
    })}
  </Pane>;
}
