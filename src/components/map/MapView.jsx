import React, { useEffect, useMemo } from 'react';
import { CircleMarker, MapContainer, Marker, Pane, Popup, TileLayer, Tooltip, useMap, useMapEvents } from 'react-leaflet';
import { divIcon, svg } from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { CITY } from '@/lib/city';
import { useI18n } from '@/lib/i18n';
import usePlotBuilders from '@/hooks/usePlotBuilders';
import { displayCount, pointType, REGISTER_COLORS } from '@/lib/registerUi';
import DocumentPins from './DocumentPins';
import MyPlotsLayer from './MyPlotsLayer';
import PlotNames, { outlineCentre } from './PlotNames';
import ParcelGeometryLayer, { useParcelGeometry } from './ParcelGeometryLayer';

const EMPTY_GEOMETRY = { type: 'FeatureCollection', features: [] };
const NAMES_ZOOM = 18;
const pointIdentity = (item) => item?.cadastral_id || item?.address_id || null;

const TILES = {
  standard: {
    url: 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
    attribution: '&copy; OpenStreetMap contributors',
    maxZoom: 19,
  },
  satellite: {
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    attribution: 'Imagery &copy; Esri, Maxar, Earthstar Geographics',
    maxZoom: 19,
    labels: 'https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',
  },
};

const ADDRESS_ICON = divIcon({
  className: 'address-location-icon', iconSize: [34, 42], iconAnchor: [17, 40], popupAnchor: [0, -34],
  html: '<svg viewBox="0 0 34 42" width="34" height="42" aria-hidden="true"><path d="M17 40C12 32 2 25 2 17a15 15 0 0 1 30 0c0 8-10 15-15 23Z" fill="#c86624" stroke="white" stroke-width="3"/><circle cx="17" cy="17" r="5" fill="white"/></svg>',
});

function MapBridge({ onMapReady }) {
  const map = useMap();
  useEffect(() => { onMapReady(map); }, [map, onMapReady]);
  useEffect(() => {
    let frame;
    const observer = new ResizeObserver(() => {
      window.cancelAnimationFrame(frame);
      frame = window.requestAnimationFrame(() => {
        const container = map.getContainer();
        if (container.clientWidth && container.clientHeight) map.invalidateSize({ pan: true, animate: false });
      });
    });
    observer.observe(map.getContainer());
    return () => { observer.disconnect(); window.cancelAnimationFrame(frame); };
  }, [map]);
  return null;
}

function emitBounds(map, onChange) {
  const bounds = map.getBounds();
  onChange({ north: bounds.getNorth(), south: bounds.getSouth(), east: bounds.getEast(), west: bounds.getWest(), zoom: map.getZoom() });
}

function BoundsWatcher({ onChange }) {
  const map = useMapEvents({
    moveend() { emitBounds(map, onChange); },
    zoomend() { emitBounds(map, onChange); },
  });
  useEffect(() => { emitBounds(map, onChange); }, [map, onChange]);
  return null;
}

export default function MapView({
  parcels = [], selectedParcel, selectedKey, hoveredKey, baseLayer = 'standard', userLocation, addressLocation,
  onSelect, onHover, onBoundsChange, onMapReady, onClusterClick,
  parcelMode = 'points', bounds, filters = {}, active = true, boundaryRevision = 0, onBoundaryStatusChange, dataMode = 'properties', myPlots = [], onlyMyPlots = false, documents = [], documentId = null, onDocumentSelect,
}) {
  const { t, lang, pick } = useI18n();
  const businesses = dataMode === 'companies';
  const pointRenderer = useMemo(() => svg({ padding: 0.15, pane: 'parcel-points' }), []);
  const geometry = useParcelGeometry({ bounds, filters, active: active && !onlyMyPlots, parcelMode, revision: boundaryRevision });
  const geometryReady = !onlyMyPlots && parcelMode === 'boundaries' && Boolean(geometry.data);
  const myIds = new Set(myPlots.filter((item) => item.shape).map((item) => item.id));
  const visiblePoints = onlyMyPlots ? [] : (geometryReady ? geometry.data.fallback_points : parcels).filter((item) => !myIds.has(item.cadastral_id));
  const selectedInGeometry = geometryReady && geometry.data.features.some((feature) => feature.properties.cadastral_id === selectedKey);
  useEffect(() => { onBoundaryStatusChange?.(parcelMode === 'boundaries' ? geometry.status : null); }, [onBoundaryStatusChange, parcelMode, geometry.status]);
  const named = Number(bounds?.zoom) >= (businesses ? NAMES_ZOOM - 1 : NAMES_ZOOM);
  const places = useMemo(() => {
    if (!named) return [];
    const points = visiblePoints.filter((item) => item.kind !== 'cluster' && Number.isFinite(Number(item.lat)) && Number.isFinite(Number(item.lng))).map((item) => ({ id: pointIdentity(item), lat: Number(item.lat), lng: Number(item.lng), name: item.company_name, count: item.company_count }));
    const outlines = geometryReady ? geometry.data.features.map((feature) => ({ id: feature.properties.cadastral_id, ...outlineCentre(feature.geometry) })).filter((item) => item.lat) : [];
    return [...points, ...outlines];
  }, [named, parcels, geometryReady, geometry.data, onlyMyPlots, dataMode]);
  const builders = usePlotBuilders(places.map((item) => item.id), named && !businesses && CITY.builders !== false);
  const names = places.flatMap((item) => {
    const [name, more] = businesses ? [item.name, item.count - 1] : builders[item.id] || [];
    return name ? [{ ...item, name, more }] : [];
  });
  const tiles = TILES[baseLayer] || TILES.standard;
  const selectedInView = selectedInGeometry || visiblePoints.some((item) => pointIdentity(item) === selectedKey);
  const selectedOutside = !selectedInView && !myIds.has(selectedKey) && selectedParcel?.lat != null && selectedParcel?.lng != null && Number.isFinite(Number(selectedParcel.lat)) && Number.isFinite(Number(selectedParcel.lng)) ? selectedParcel : null;
  const fallbackHelp = geometryReady ? pick('Координатна точка · няма налична еднозначна граница в тази снимка.', 'Coordinate point · no unambiguous boundary is available in this snapshot.') : pick('Координатна точка · пълните граници не са заредени за този изглед.', 'Coordinate point · complete boundaries are not loaded for this view.');

  return (
    <MapContainer center={CITY.center} zoom={CITY.zoom} zoomControl={false} preferCanvas className="h-full w-full" scrollWheelZoom>
      <TileLayer url={tiles.url} attribution={tiles.attribution} maxZoom={tiles.maxZoom} key={baseLayer} />
      {tiles.labels && <TileLayer url={tiles.labels} maxZoom={tiles.maxZoom} zIndex={2} />}
      <Pane name="parcel-boundaries" style={{ zIndex: 410 }}><ParcelGeometryLayer data={geometryReady ? geometry.data : EMPTY_GEOMETRY} dataKey={geometryReady ? geometry.key : 'empty'} selectedKey={selectedKey} hoveredKey={hoveredKey} onSelect={onSelect} onHover={onHover} photo={baseLayer === 'satellite'} /></Pane>
      <MyPlotsLayer items={myPlots} selectedKey={selectedKey} onSelect={onSelect} />
      {selectedParcel && documents.length > 1 && <DocumentPins plot={selectedParcel} items={documents} activeId={documentId || documents[0].id} onSelect={onDocumentSelect} />}
      <Pane name="parcel-points" style={{ zIndex: 430 }} />
      <PlotNames items={names} selectedKey={selectedKey} />
      {visiblePoints.map((item, index) => {
        const cluster = item.kind === 'cluster';
        const identity = pointIdentity(item);
        const addressOnly = businesses && Boolean(item.address_id) && !item.cadastral_id;
        const selected = identity === selectedKey;
        const hovered = identity === hoveredKey;
        const type = pointType(item);
        const radius = selected ? 9 : hovered ? 8 : businesses ? 6 : type === 'no_records' ? 4 : 6;
        const color = selected ? '#163f47' : businesses ? (addressOnly ? '#b67624' : '#176982') : REGISTER_COLORS[type];
        const position = [Number(item.lat), Number(item.lng)];
        if (!Number.isFinite(position[0]) || !Number.isFinite(position[1])) return null;
        if (cluster) {
          const count = Number(item.count);
          if (!Number.isFinite(count) || count < 1) return null;
          const certificateCount = Number(item.certificate_count) || 0;
          const scale = count >= 1000 ? 'xlarge' : count >= 100 ? 'large' : count >= 10 ? 'medium' : 'small';
          const size = { small: 34, medium: 40, large: 48, xlarge: 58 }[scale];
          const clusterLabel = businesses ? pick(`${displayCount(count, lang)} местоположения · ${displayCount(item.company_count, lang)} фирми`, `${displayCount(count, lang)} locations · ${displayCount(item.company_count, lang)} companies`) : t(count === 1 ? 'map.clusterSingle' : 'map.cluster', { n: displayCount(count, lang) });
          const certificateLabel = certificateCount > 0 ? t('map.clusterCertificates', { n: displayCount(certificateCount, lang) }) : '';
          const clusterZoom = Number.isFinite(Number(item.zoom)) ? Number(item.zoom) : 13;
          const addressCluster = businesses && item.parcel_count === 0 && item.address_only_count > 0;
          const icon = divIcon({
            className: 'plot-cluster-icon', iconSize: [size, size], iconAnchor: [size / 2, size / 2],
            html: `<span class="plot-cluster plot-cluster-${scale} ${businesses ? 'plot-cluster-business' : ''} ${addressCluster ? 'plot-cluster-address' : ''}" style="width:${size}px;height:${size}px"><span class="cluster-count">${displayCount(count, lang)}</span></span>`,
          });
          return <Marker key={`cluster-${item.cell_key || index}`} position={position} icon={icon} title={[clusterLabel, certificateLabel].filter(Boolean).join(' ')} keyboard zIndexOffset={size} eventHandlers={{ click: () => onClusterClick(position, Math.min(19, clusterZoom + 2), item.bounds, count) }}>
            <Tooltip direction="top" offset={[0, -(size / 2) + 5]}><span>{clusterLabel}</span>{businesses && Number.isFinite(Number(item.parcel_count)) && Number.isFinite(Number(item.address_only_count)) && <span className="cluster-tooltip-certificate">{pick(`${displayCount(item.parcel_count, lang)} с парцел · ${displayCount(item.address_only_count, lang)} само адрес`, `${displayCount(item.parcel_count, lang)} with parcels · ${displayCount(item.address_only_count, lang)} address only`)}</span>}{certificateCount > 0 && <span className="cluster-tooltip-certificate">{certificateLabel}</span>}</Tooltip>
          </Marker>;
        }
        return (
          <CircleMarker key={`${dataMode}:${parcelMode}:${identity}`} center={position} radius={radius} renderer={parcelMode === 'boundaries' ? pointRenderer : undefined} pane={parcelMode === 'boundaries' ? 'parcel-points' : 'overlayPane'}
            pathOptions={{ color: selected ? '#fff' : color, weight: selected ? 3 : 1, fillColor: color, fillOpacity: !businesses && type === 'no_records' && !selected ? 0.58 : 0.94, ...(parcelMode === 'boundaries' ? { dashArray: '2 2' } : {}) }}
            eventHandlers={{
              click: () => onSelect(item),
              mouseover: () => onHover(identity),
              mouseout: () => onHover(null),
            }}>
            <Tooltip direction="top" offset={[0, -4]} className={businesses ? 'parcel-fallback-tooltip company-point-tooltip' : parcelMode === 'boundaries' ? 'parcel-fallback-tooltip' : undefined}><strong>{addressOnly ? item.registered_address || item.label || pick('Официален адрес', 'Official address') : item.cadastral_id}</strong>{businesses && item.company_name && <span className="point-tooltip-status">{item.company_name}{item.company_count > 1 && ` +${item.company_count - 1}`}</span>}<span className="point-tooltip-status">{businesses ? pick(`${displayCount(item.company_count, lang)} фирми с регистриран адрес`, `${displayCount(item.company_count, lang)} companies with a registered address`) : t(`legend.${type}`)}</span>{businesses ? <span>{addressOnly ? pick('Официална общинска адресна точка · парцелът не е установен.', 'Official municipal address point · parcel not established.') : pick('Точка в кадастралния имот · отворете за фирмените данни.', 'Point inside the cadastral plot · open for company details.')}</span> : parcelMode === 'boundaries' && <span>{fallbackHelp}</span>}</Tooltip>
          </CircleMarker>
        );
      })}
      {selectedOutside ? (
        <CircleMarker key={`selected:${parcelMode}`} center={[Number(selectedOutside.lat), Number(selectedOutside.lng)]} radius={8} renderer={parcelMode === 'boundaries' ? pointRenderer : undefined} pane={parcelMode === 'boundaries' ? 'parcel-points' : 'overlayPane'}
          pathOptions={{ color: '#fff', weight: 3, fillColor: selectedOutside.address_id && !selectedOutside.cadastral_id ? '#b67624' : '#163f47', fillOpacity: 1 }}>
          <Tooltip className={parcelMode === 'boundaries' || selectedOutside.address_id ? 'parcel-fallback-tooltip company-point-tooltip' : undefined}><strong>{selectedOutside.cadastral_id || selectedOutside.label || selectedOutside.registered_address || pick('Официален адрес', 'Official address')}</strong>{selectedOutside.address_id && !selectedOutside.cadastral_id && <span>{pick('Официален адрес · парцелът не е установен.', 'Official address · parcel not established.')}</span>}{parcelMode === 'boundaries' && !selectedOutside.address_id && <span>{pick('Избрана координатна точка · за този имот в текущия филтриран изглед няма заредена граница.', 'Selected coordinate point · this plot has no loaded boundary in the current filtered view.')}</span>}</Tooltip>
        </CircleMarker>
      ) : null}
      {userLocation ? (
        <CircleMarker key={`location:${parcelMode}`} center={[userLocation.lat, userLocation.lng]} radius={7} renderer={parcelMode === 'boundaries' ? pointRenderer : undefined} pane={parcelMode === 'boundaries' ? 'parcel-points' : 'overlayPane'}
          pathOptions={{ color: '#fff', weight: 2, fillColor: '#2563eb', fillOpacity: 1 }}>
          <Tooltip>{t('map.you')}</Tooltip>
        </CircleMarker>
      ) : null}
      {addressLocation && <Marker position={[addressLocation.lat, addressLocation.lng]} icon={ADDRESS_ICON} zIndexOffset={1200} title={addressLocation.label}>
        <Tooltip>{lang === 'bg' ? 'Адресно местоположение' : 'Address location'} · {addressLocation.label}</Tooltip>
        <Popup><strong>{addressLocation.label}</strong><p>{lang === 'bg' ? 'Приблизително местоположение от OpenStreetMap. Изберете кадастрална точка отделно за официалните сведения.' : 'Approximate OpenStreetMap location. Select a cadastral point separately for official records.'}</p><a href={addressLocation.source_url} target="_blank" rel="noopener noreferrer">OpenStreetMap ↗</a></Popup>
      </Marker>}
      <BoundsWatcher onChange={onBoundsChange} />
      <MapBridge onMapReady={onMapReady} />
    </MapContainer>
  );
}
