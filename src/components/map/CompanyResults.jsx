import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { ChevronRight } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { withCity } from '@/lib/city';
import { displayCount } from '@/lib/registerUi';

/** The companies that match the search; choosing one opens its place. */
export default function CompanyResults({ query, onOpen }) {
  const { pick, lang } = useI18n();
  const { data } = useQuery({
    queryKey: ['business-search', query], staleTime: 300000, retry: 1,
    queryFn: async ({ signal }) => {
      const url = withCity(new URL('./business-data.php', window.location.href));
      url.searchParams.set('action', 'search'); url.searchParams.set('q', query);
      const response = await fetch(url, { signal, headers: { Accept: 'application/json' } });
      const body = await response.json();
      if (!response.ok || !Array.isArray(body.results)) throw new Error('Company search unavailable');
      return body;
    },
  });
  if (!data?.results.length) return null;
  return <section className="company-results" aria-label={pick('Намерени фирми', 'Companies found')}>
    <ul>{data.results.map((row) => <li key={row.uic}><button type="button" disabled={row.lat == null} onClick={() => onOpen(row)}>
      <span><strong>{row.name}</strong><small>{pick('ЕИК', 'UIC')} {row.uic} · {row.registered_address}</small></span><ChevronRight size={16} aria-hidden="true" /></button></li>)}</ul>
    {data.truncated && <p>{pick(`Първите ${data.results.length} от ${displayCount(data.total, lang)}. Напишете повече от името или ЕИК.`, `The first ${data.results.length} of ${displayCount(data.total, lang)}. Type more of the name or the UIC.`)}</p>}
  </section>;
}
