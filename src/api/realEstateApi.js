import { withCity } from '@/lib/city';
import { propertyFilterParams } from '@/lib/propertyFilters';

const API_URL = import.meta.env.VITE_API_URL || './api.php';

async function request(action, params = {}, signal) {
  const url = withCity(new URL(API_URL, window.location.href));
  url.searchParams.set('action', action);
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null) url.searchParams.set(key, String(value));
  });
  const response = await fetch(url, { headers: { Accept: 'application/json' }, signal });
  const payload = await response.json().catch(() => {
    throw new Error('The data service returned an invalid response.');
  });
  if (!response.ok || payload.error) throw new Error(payload.error || `Request failed (${response.status})`);
  return payload;
}

export const realEstateApi = {
  meta: () => request('meta'),
  viewport: (bounds, filters = {}, signal) => request('viewport', { ...bounds, ...propertyFilterParams(filters) }, signal),
  boundaries: (bounds, filters = {}, signal) => request('boundaries', { ...bounds, ...propertyFilterParams(filters) }, signal),
  search: (query, filters = {}, signal) => {
    const params = propertyFilterParams(filters);
    return request('search', { ...(!params.search_terms && query ? { q: query } : {}), ...params }, signal);
  },
  plotShapes: (ids, signal) => request('plots', { ids }, signal),
  plot: (id) => request('plot', { id }),
  /** Opens or closes the names of private clients. Returns 'open', or why not. */
  peopleSession: async (body) => {
    const url = withCity(new URL(API_URL, window.location.href));
    url.searchParams.set('action', 'people_session');
    const response = await fetch(url, { method: 'POST', headers: { Accept: 'application/json', 'Content-Type': 'application/json' }, body: JSON.stringify(body), credentials: 'same-origin' });
    if (response.ok) return (await response.json()).people_access;
    return response.status === 403 ? 'wrong' : response.status === 429 ? 'blocked' : 'unavailable';
  },
};
