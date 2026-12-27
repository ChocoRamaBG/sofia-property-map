import React from 'react';
import { MapPin } from 'lucide-react';
import { useI18n } from '@/lib/i18n';
import { CITIES, CITY, cityUrl } from '@/lib/city';

export default function CitySwitch() {
  const { lang, pick } = useI18n();
  return <nav className="city-switch" aria-label={pick('Избор на град', 'Choose a city')}>
    <MapPin size={14} aria-hidden="true" />
    {Object.values(CITIES).map((city) => <a key={city.key} href={cityUrl(city.key)} aria-current={city.key === CITY.key ? 'true' : undefined}
      onClick={(event) => {
        event.preventDefault();
        if (city.key !== CITY.key) window.location.assign(cityUrl(city.key));
      }}>{city[lang]}</a>)}
  </nav>;
}
