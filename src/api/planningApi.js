import { withCity } from '@/lib/city';

const API_URL = import.meta.env.VITE_API_URL || './api.php';

export async function planningList(params, signal) {
  const url = withCity(new URL(API_URL, window.location.href));
  url.searchParams.set('action', 'planning');
  Object.entries(params).forEach(([key, value]) => { if (value !== '' && value !== null && value !== undefined) url.searchParams.set(key, String(value)); });
  const response = await fetch(url, { headers: { Accept: 'application/json' }, signal });
  const payload = await response.json().catch(() => null);
  if (!response.ok || !payload || payload.error) throw new Error(payload?.error || 'The planning registers could not be read.');
  return payload;
}
