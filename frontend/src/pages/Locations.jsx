import { useSearchParams } from 'react-router-dom'
import { useMemo, useState } from 'react'
import VenueMap, { routeUrl } from '../components/VenueMap'
import Feedback from '../components/Feedback'
import useData from '../hooks/useData'

export default function Locations() {
  const venues = useData('venues/', true)
  const [query, setQuery] = useState('')
  const [params, setParams] = useSearchParams()
  const places = useMemo(() => (venues.data || []).filter(place =>
    (place.name + ' ' + place.address).toLowerCase().includes(query.toLowerCase().trim())
  ), [venues.data, query])
  const index = places.findIndex(place => String(place.id) === params.get('venue'))
  const selected = places[index]
  const mapped = places.filter(place => place.latitude != null).length

  function select(place) {
    setParams({ venue: place.id }, { replace: true })
  }

  return <>
    <div className="section-head">
      <h1>Карта площадок</h1>
      {venues.data && <strong>На карте {mapped} из {places.length}</strong>}
    </div>
    <Feedback query={venues} />
    {venues.data && <div className="locations">
      <div className="place-list">
        <label>Поиск по названию или адресу
          <input type="search" placeholder="Например, стадион" value={query}
            onChange={e => { setQuery(e.target.value); setParams({}, { replace: true }) }} />
        </label>
        <div className="place-options">
          {!places.length && <p className="notice">Площадок не найдено.</p>}
          {places.map((place, i) => <button key={place.id} onClick={() => select(place)}
            aria-pressed={i === index}>
            <span>{i + 1}</span>
            <div><strong>{place.name}</strong><small>{place.address}</small>
              {place.latitude == null && <small>Без координат</small>}
            </div>
          </button>)}
        </div>
      </div>
      <div>
        <VenueMap places={places} selected={selected?.id} onSelect={select} />
        {selected ? <div className="location-info">
          <div><h3>{selected.name}</h3><p>{selected.address}</p></div>
          <div className="links">
            <a className="button" target="_blank" rel="noreferrer" href={routeUrl(selected)}>
              {selected.latitude == null ? 'Найти адрес ↗' : 'Построить маршрут ↗'}
            </a>
            <button className="text-link" onClick={() => setParams({}, { replace: true })}>Показать все</button>
          </div>
        </div> : <p className="map-help">Выберите площадку в списке или нажмите на метку для построения маршрута.</p>}
      </div>
    </div>}
  </>
}
