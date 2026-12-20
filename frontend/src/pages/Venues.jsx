import { useState } from 'react'
import { Empty, Resource } from '../components/Feedback'
import useData from '../hooks/useData'

export function routeUrl(address) {
  return 'https://www.google.com/maps/dir/?' + new URLSearchParams({ api: '1', destination: address })
}

function VenueMap({ venues }) {
  const [selected, setSelected] = useState('')
  const venue = venues.find(item => String(item.id) === selected) || venues[0]
  return <div className="panel feature-panel page-stack">
    <label className="field"><span>Площадка</span>
      <select value={venue.id} onChange={event => setSelected(event.target.value)}>
        {venues.map(item => <option value={item.id} key={item.id}>{item.name} · {item.address}</option>)}
      </select>
    </label>
    <iframe className="venue-map" title={`Карта · ${venue.name}`} loading="lazy"
      src={'https://maps.google.com/maps?' + new URLSearchParams({ q: venue.address, output: 'embed', hl: 'ru' })} />
    <div className="form-actions">
      <strong>{venue.address}</strong>
      <a className="button button-outline" href={routeUrl(venue.address)} target="_blank" rel="noreferrer">Построить маршрут</a>
    </div>
  </div>
}

export default function Venues() {
  const data = useData('venues/', { allPages: true })
  return <section className="page-stack">
    <h1>Карта площадок</h1>
    <Resource resource={data} pending="Загружаем площадки…">
      {venues => venues.length ? <VenueMap venues={venues} /> : <Empty title="Площадок пока нет" />}
    </Resource>
  </section>
}
