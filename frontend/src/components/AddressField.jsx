import { useEffect, useRef, useState } from 'react'
import { request } from '../api/client'
import { FieldError } from './Forms'
import VenueMap from './VenueMap'

export default function AddressField({ venue, point, setPoint, error }) {
  const input = useRef(null)
  const [term, setTerm] = useState('')
  const [results, setResults] = useState(null)
  const [active, setActive] = useState(-1)
  const [mapOpen, setMapOpen] = useState(false)
  const options = results?.suggestions || []

  useEffect(() => {
    if (term.length < 3) return
    const controller = new AbortController()
    const { signal } = controller
    const timer = setTimeout(async () => {
      try {
        const response = await request('venues/suggestions/?q=' + encodeURIComponent(term), { signal })
        if (!signal.aborted) setResults(response)
      } catch {
        if (!signal.aborted) setResults({ online: false })
      }
    }, 420)
    return () => { clearTimeout(timer); controller.abort() }
  }, [term])

  function search(text) {
    if (text.trim() === term && term) return
    setActive(-1)
    setResults(null)
    setTerm(text.trim())
  }

  function choose(place) {
    input.current.value = place.address
    setPoint(place.latitude == null ? null : place)
    search('')
    input.current.focus()
  }

  function keyDown(e) {
    if (e.key === 'Escape') search('')
    if (!options.length) return
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      const delta = e.key === 'ArrowDown' ? 1 : -1
      setActive(i => (i === -1 && delta < 0 ? options.length - 1 : (i + delta + options.length) % options.length))
    } else if (e.key === 'Enter' && active >= 0) {
      e.preventDefault()
      choose(options[active])
    }
  }

  return <>
    <div className="address-field" onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget)) search('') }}>
      <label>Адрес
        <input ref={input} required name="address" maxLength="255" autoComplete="off"
          placeholder="Город, улица, дом" defaultValue={venue.address}
          role="combobox" aria-expanded={options.length > 0} aria-autocomplete="list"
          aria-controls="addresses" aria-activedescendant={active >= 0 ? 'address-' + active : undefined}
          onKeyDown={keyDown} onFocus={e => { if (!point) search(e.target.value) }}
          onInput={e => { setPoint(null); search(e.target.value) }} />
        <FieldError name="address" error={error} />
        <FieldError name="non_field_errors" error={error} />
      </label>
      <div id="addresses" role="listbox" aria-label="Подсказки адресов" hidden={!options.length}>
        {options.map((place, i) => <button key={place.address} role="option" aria-selected={i === active}
          id={'address-' + i} type="button" tabIndex={-1}
          onMouseDown={e => e.preventDefault()} onClick={() => choose(place)}>{place.address}</button>)}
      </div>
      {term.length >= 3 && <small role="status">
        {!results ? 'Ищем адрес…' : !results.online ? 'Онлайн-поиск недоступен. Можно ввести адрес вручную.'
          : !options.length ? 'Совпадений нет. Уточните адрес или укажите точку вручную.' : 'Адреса · © OpenStreetMap'}
      </small>}
    </div>
    <div className="wide point-picker">
      <div className="links">
        <button type="button" className="text-link" onClick={() => setMapOpen(!mapOpen)}>
          {mapOpen ? 'Скрыть карту' : point ? 'Уточнить на карте' : 'Поставить точку на карте'}
        </button>
        {point ? <small>Координаты · {point.latitude}, {point.longitude}</small>
          : <small>Для метки выберите подсказку с координатами или нажмите на карту.</small>}
        {point && <button type="button" className="text-link" onClick={() => setPoint(null)}>Убрать метку</button>}
      </div>
      {mapOpen && <VenueMap places={point ? [point] : []} selected={point?.id}
        onPoint={coords => setPoint({ ...coords, address: input.current.value.trim() })} />}
      <FieldError name="latitude" error={error} />
      <FieldError name="longitude" error={error} />
    </div>
  </>
}
