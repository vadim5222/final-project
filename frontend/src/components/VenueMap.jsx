import { useEffect, useEffectEvent, useRef, useState } from 'react'
import 'leaflet/dist/leaflet.css'

export function routeUrl(place) {
  return place.latitude != null
    ? 'https://yandex.ru/maps/?rtext=~' + place.latitude + ',' + place.longitude
    : 'https://yandex.ru/maps/?text=' + encodeURIComponent(place.address)
}

export default function VenueMap({ places, selected, onSelect, onPoint }) {
  const box = useRef(null)
  const [layer, setLayer] = useState(null)
  const [failed, setFailed] = useState(false)
  const [loading, setLoading] = useState(true)
  const editable = Boolean(onPoint)
  const pick = useEffectEvent(latlng => onPoint?.({
    latitude: Number(latlng.lat.toFixed(7)), longitude: Number(latlng.wrap().lng.toFixed(7)),
  }))
  const choose = useEffectEvent(place => onSelect?.(place))

  useEffect(() => {
    let closed = false, map, observer
    import('leaflet').then(({ default: L }) => {
      if (closed) return
      map = L.map(box.current, { scrollWheelZoom: false, minZoom: 2 })
      L.tileLayer(import.meta.env.VITE_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19, attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      }).on('loading', () => { setLoading(true); setFailed(false) })
        .on('tileerror', () => setFailed(true))
        .on('load', () => setLoading(false)).addTo(map)
      if (editable) map.on('click', e => pick(e.latlng))
      if (window.ResizeObserver) {
        observer = new window.ResizeObserver(() => map.invalidateSize())
        observer.observe(box.current)
      }
      setLayer({ map, L })
    }).catch(() => setFailed(true))
    return () => {
      closed = true
      observer?.disconnect()
      map?.remove()
    }
  }, [editable])

  useEffect(() => {
    if (!layer) return
    const { map, L } = layer
    const pins = L.layerGroup().addTo(map)
    const points = []
    for (const [index, place] of places.entries()) {
      if (place.latitude == null) continue
      const position = [place.latitude, place.longitude]
      points.push(position)
      const active = selected === place.id
      const title = place.name || place.address || 'Выбранная точка'
      const marker = L.marker(position, {
        title, alt: title, zIndexOffset: active ? 500 : 0,
        icon: L.divIcon({
          className: 'map-pin' + (active ? ' is-selected' : ''),
          html: '<b>' + (editable ? '•' : index + 1) + '</b>',
          iconSize: [34, 34], iconAnchor: [17, 34],
        }),
      }).addTo(pins)
      const label = document.createElement('strong')
      label.textContent = title
      marker.bindTooltip(label, { direction: 'top', offset: [0, -34], permanent: active && !editable })
      if (!editable) marker.on('click', () => choose(place))
    }
    const focus = places.find(place => place.id === selected && place.latitude != null)
    if (focus) {
      map.setView([focus.latitude, focus.longitude], editable ? Math.max(map.getZoom() || 0, 15) : 16)
    } else if (points.length) {
      map.fitBounds(points, { padding: [40, 50], maxZoom: 15 })
    } else if (!map.getZoom()) {
      map.setView([55.75, 37.62], 10)
    }
    return () => { pins.remove() }
  }, [layer, places, selected, editable])

  return <div className="map-frame">
    <div className="venue-map" ref={box} aria-label={editable ? 'Выбор точки на карте' : 'Карта спортивных площадок'} />
    {failed ? <p className="map-error" role="status">Карта загружена не полностью. Проверьте подключение к интернету.</p>
      : loading && <p className="map-loading" role="status">Загружаем карту…</p>}
  </div>
}
