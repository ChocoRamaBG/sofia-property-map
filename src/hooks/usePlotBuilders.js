import { useQueries } from '@tanstack/react-query';
import { withCity } from '@/lib/city';

const LIMIT = 12;

/** Companies that build on the given plots, read once per cadastral region. */
export default function usePlotBuilders(ids, active) {
  const regions = active ? [...new Set(ids.map((id) => id.slice(0, id.lastIndexOf('.'))))].sort() : [];
  const results = useQueries({
    // A wide view crosses many regions; the labels are for close views only.
    queries: regions.length > LIMIT ? [] : regions.map((region) => ({
      queryKey: ['plot-builders', region], staleTime: Infinity, retry: 1,
      queryFn: async ({ signal }) => {
        const url = withCity(new URL('./plot-builders.php', window.location.href));
        url.searchParams.set('regions', region);
        const response = await fetch(url, { signal, headers: { Accept: 'application/json' } });
        const data = await response.json();
        if (!response.ok || !data.plots) throw new Error('Builder names unavailable');
        return data.plots;
      },
    })),
  });
  return Object.assign({}, ...results.map((result) => result.data || {}));
}
