const MAX_ITEMS = 600;
const MAX_VERTICES = 100000;
const CADASTRAL_ID = /^\d{4,6}\.\d{1,6}\.\d{1,6}$/;

function coordinate(value, limit) { return typeof value === 'number' && Number.isFinite(value) && Math.abs(value) <= limit; }
function flags(properties) {
  return { ...properties, has_exploitation_certificate: Boolean(Number(properties.has_exploitation_certificate)), has_building_permit: Boolean(Number(properties.has_building_permit)), has_projecting_visa: Boolean(Number(properties.has_projecting_visa)) };
}

// Reject an incomplete response as a whole. A dropped feature would otherwise
// make the displayed shapes look like the complete filtered viewport.
export function checkedCollection(payload) {
  if (!payload || payload.type !== 'FeatureCollection' || !['available', 'zoom_in', 'too_dense', 'unavailable'].includes(payload.status)) throw new Error('Invalid parcel geometry response.');
  if (payload.status !== 'available') {
    if (payload.complete === true || payload.features?.length || payload.fallback_points?.length) throw new Error('Unexpected partial parcel geometry response.');
    return payload;
  }
  if (payload.complete !== true || !Array.isArray(payload.features) || !Array.isArray(payload.fallback_points) || payload.features.length + payload.fallback_points.length > MAX_ITEMS) throw new Error('Incomplete parcel geometry response.');
  if (payload.geometry_count !== payload.features.length || payload.missing_count !== payload.fallback_points.length || payload.total !== payload.geometry_count + payload.missing_count) throw new Error('Parcel geometry counts do not reconcile.');
  const ids = new Set();
  let vertices = 0;
  function ringsValid(rings) {
    return Array.isArray(rings) && rings.length > 0 && rings.every((ring) => {
      if (!Array.isArray(ring) || ring.length < 4 || (vertices += ring.length) > MAX_VERTICES) return false;
      const first = ring[0]; const last = ring[ring.length - 1];
      if (!Array.isArray(first) || !Array.isArray(last) || first[0] !== last[0] || first[1] !== last[1]) return false;
      return ring.every((position) => Array.isArray(position) && position.length === 2 && coordinate(position[0], 180) && coordinate(position[1], 90));
    });
  }
  function uniqueId(id) { if (typeof id !== 'string' || !CADASTRAL_ID.test(id) || ids.has(id)) return false; ids.add(id); return true; }
  const features = payload.features.map((feature) => {
    const geometry = feature?.geometry;
    if (feature?.type !== 'Feature' || !uniqueId(feature.properties?.cadastral_id) || !geometry || !['Polygon', 'MultiPolygon'].includes(geometry.type)) throw new Error('Invalid parcel feature.');
    const valid = geometry.type === 'Polygon' ? ringsValid(geometry.coordinates) : Array.isArray(geometry.coordinates) && geometry.coordinates.length > 0 && geometry.coordinates.every(ringsValid);
    if (!valid) throw new Error('Invalid parcel ring.');
    return { ...feature, properties: flags(feature.properties) };
  });
  const fallback = payload.fallback_points.map((point) => {
    if (!uniqueId(point?.cadastral_id) || !coordinate(point.lat, 90) || !coordinate(point.lng, 180)) throw new Error('Invalid parcel fallback point.');
    return flags(point);
  });
  return { ...payload, features, fallback_points: fallback };
}
