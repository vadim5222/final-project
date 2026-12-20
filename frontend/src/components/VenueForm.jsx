import { useEffect, useId, useState } from 'react'
import { request } from '../api/client'
import FormField, { FormError, errorText } from './FormField'
import useSubmit from '../hooks/useSubmit'

function AddressField({ error }) {
  const listId = useId()
  const [value, setValue] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const [result, setResult] = useState(null)
  const query = value.trim()
  const search = open && query.length >= 3
  const suggestions = search && result?.query === query ? result.suggestions : []
  const expanded = suggestions.length > 0

  useEffect(() => {
    if (!search) return
    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      try {
        const data = await request('venues/address-suggestions/?' + new URLSearchParams({ q: query }), {
          authenticated: true, signal: controller.signal,
        })
        if (!controller.signal.aborted) setResult({ query, ...data })
      } catch {
        if (!controller.signal.aborted) setResult({ query, suggestions: [], service_available: false })
      }
    }, 350)
    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [query, search])

  function select(address) {
    setValue(address)
    setActive(-1)
    setOpen(false)
  }

  return <div className="address-field">
    <FormField label="Адрес" error={error}>
      <input name="address" value={value} required maxLength={255} autoComplete="off"
        placeholder="Город, улица, номер дома" role="combobox" aria-autocomplete="list"
        aria-expanded={expanded} aria-controls={expanded ? listId : undefined}
        aria-activedescendant={expanded && active >= 0 ? `${listId}-${active}` : undefined}
        onBlur={() => { setOpen(false); setActive(-1) }}
        onChange={event => {
          setValue(event.target.value)
          setActive(-1)
          setOpen(true)
        }}
        onKeyDown={event => {
          if (event.key === 'Escape' && open) {
            event.preventDefault()
            setOpen(false)
            setActive(-1)
          } else if (['ArrowDown', 'ArrowUp'].includes(event.key)) {
            event.preventDefault()
            setOpen(true)
            if (expanded) setActive(index => event.key === 'ArrowDown'
              ? (index + 1) % suggestions.length
              : index <= 0 ? suggestions.length - 1 : index - 1)
          } else if (event.key === 'Enter' && expanded && suggestions[active]) {
            event.preventDefault()
            select(suggestions[active])
          }
        }} />
    </FormField>
    <small className="muted">Подсказки по данным <a href="https://www.openstreetmap.org/copyright"
      target="_blank" rel="noreferrer">OpenStreetMap</a>.</small>
    {search && result?.query !== query && <small className="muted address-status" role="status">Ищем адреса…</small>}
    {expanded && <ul id={listId} role="listbox" aria-label="Подсказки адресов" className="address-suggestions">
      {suggestions.map((address, index) => <li id={`${listId}-${index}`} role="option" aria-selected={active === index}
        key={address} onPointerDown={event => event.preventDefault()} onClick={() => select(address)}>
        {address}
      </li>)}
    </ul>}
    {search && result?.query === query && !expanded && <small className="muted address-status" role="status">
      {result.service_available ? 'Адрес не найден. Можно ввести его вручную.' : 'Подсказки недоступны. Можно ввести адрес вручную.'}
    </small>}
  </div>
}

export default function VenueForm({ onSaved, onClose }) {
  const { busy, error, submit } = useSubmit()
  return <form className="panel feature-panel form venue-form" onSubmit={event => {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget))
    submit(async signal => {
      const venue = await request('venues/', { method: 'POST', authenticated: true, body, signal })
      signal.throwIfAborted()
      onSaved(venue)
    })
  }}>
    <h2>Новая площадка</h2>
    <FormField label="Название площадки" error={errorText(error, 'name')}>
      <input name="name" required maxLength={120} autoFocus />
    </FormField>
    <AddressField error={errorText(error, 'address')} />
    <FormError error={error} />
    <div className="form-actions">
      <button className="button button-primary" disabled={busy}>{busy ? 'Сохраняем…' : 'Сохранить площадку'}</button>
      <button className="button button-outline" type="button" onClick={onClose} disabled={busy}>Отмена</button>
    </div>
  </form>
}
