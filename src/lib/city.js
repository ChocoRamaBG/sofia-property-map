// The city is fixed for one page load. Changing it opens a clean page, so
// filters, saved positions and cached requests never mix between cities.
export const CITIES = {
  sofia: {
    key: 'sofia', bg: 'София', en: 'Sofia', center: [42.684, 23.333], zoom: 13, overviewZoom: 11,
    parcelId: /^68134\.\d{1,6}\.\d{1,6}$/, registers: ['building_permits', 'projecting_visas', 'exploitation_certificates'],
    offers: true, companies: true, companyAddresses: true, market: true, planning: true,
    registerUrl: 'https://nag.sofia.bg/RegisterCertificateForExploitationBuildings',
    addressExample: { bg: 'Напр. ул. Алабин 20, София', en: 'e.g. 20 Alabin Street, Sofia' },
  },
  burgas: {
    key: 'burgas', bg: 'Бургас', en: 'Burgas', center: [42.5048, 27.4626], zoom: 13, overviewZoom: 11,
    parcelId: /^07079\.\d{1,6}\.\d{1,6}$/, registers: ['building_permits', 'exploitation_certificates'],
    offers: false, companies: true, companyAddresses: true, market: false, planning: true, supervisors: false,
    registerUrl: 'https://data.egov.bg/organisation/dataset/7af811a7-3810-4e7c-aa83-d434237ac679',
    addressExample: { bg: 'Напр. ул. Александровска 26, Бургас', en: 'e.g. 26 Aleksandrovska Street, Burgas' },
  },
  pleven: {
    key: 'pleven', bg: 'Плевен', en: 'Pleven', center: [43.4125, 24.6175], zoom: 13, overviewZoom: 12,
    parcelId: /^56722\.\d{1,6}\.\d{1,6}$/, registers: ['building_permits', 'exploitation_certificates'],
    offers: false, companies: true, companyAddresses: true, market: false, planning: true, supervisors: false, builders: false,
    registerUrl: 'https://pleven.bg/bg/registar-za-izdadenite-udostovereniya-za-vavezhdane-v-eksploatatsiya/registar-za-izdadenite-udostovereniya-za-vavezhdane-v-eksploatatsiya',
    addressExample: { bg: 'Напр. ул. Васил Левски 150, Плевен', en: 'e.g. 150 Vasil Levski Street, Pleven' },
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
