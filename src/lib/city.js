// The city is fixed for one page load. Changing it opens a clean page, so
// filters, saved positions and cached requests never mix between cities.
export const CITIES = {
  sofia: {
    key: 'sofia', bg: 'София', en: 'Sofia', center: [42.684, 23.333], zoom: 13, overviewZoom: 11,
    parcelId: /^68134\.\d{1,6}\.\d{1,6}$/, registers: ['building_permits', 'projecting_visas', 'exploitation_certificates'],
    offers: true, companies: true, market: true,
    registerUrl: 'https://nag.sofia.bg/RegisterCertificateForExploitationBuildings',
    addressExample: { bg: 'Напр. ул. Алабин 20, София', en: 'e.g. 20 Alabin Street, Sofia' },
  },
  burgas: {
    key: 'burgas', bg: 'Бургас', en: 'Burgas', center: [42.5048, 27.4626], zoom: 13, overviewZoom: 11,
    parcelId: /^07079\.\d{1,6}\.\d{1,6}$/, registers: ['building_permits', 'exploitation_certificates'],
    offers: false, companies: false, market: false,
    registerUrl: 'https://data.egov.bg/organisation/dataset/7af811a7-3810-4e7c-aa83-d434237ac679',
    addressExample: { bg: 'Напр. ул. Александровска 26, Бургас', en: 'e.g. 26 Aleksandrovska Street, Burgas' },
  },
};

function requestedCity() {
  const key = new URLSearchParams(window.location.search).get('city');
  return Object.hasOwn(CITIES, key ?? '') ? CITIES[key] : CITIES.sofia;
}

export const CITY = requestedCity();
export const isDefaultCity = CITY.key === 'sofia';

export function cityUrl(key) {
  const workspace = window.location.hash === '#activity' ? '#activity' : '#map';
  return `${window.location.pathname}${key === 'sofia' ? '' : `?city=${key}`}${workspace}`;
}

export function withCity(url) {
  if (!isDefaultCity) url.searchParams.set('city', CITY.key);
  return url;
}
