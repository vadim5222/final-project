import { useState } from 'react'
import DataTable from './DataTable'
import Feedback from './Feedback'
import { ActionError, DeleteButton, FieldError } from './Forms'
import useData from '../hooks/useData'
import useAction from '../hooks/useAction'
import { useSession } from '../hooks/useSession'
import AddressField from './AddressField'

function VenueForm({ venue, cancel, saved }) {
  const action = useAction()
  const { notify } = useSession()
  const [point, setPoint] = useState(venue.latitude != null ? venue : null)

  async function submit(event) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const name = data.get('name').trim()
    const address = data.get('address').trim()
    const errors = {}
    if (!name) errors.name = 'Введите название площадки.'
    if (!address) errors.address = 'Укажите адрес.'
    if (Object.keys(errors).length) return action.invalid(errors)

    const location = point?.address === address ? point : null
    const body = { name, address, latitude: location?.latitude ?? null, longitude: location?.longitude ?? null }
    const result = venue.id
      ? await action.send('venues/' + venue.id + '/', body, 'PUT')
      : await action.send('venues/', body)
    if (result) {
      notify('Площадка сохранена')
      saved()
    }
  }

  return (
    <form className="form-grid panel" onSubmit={submit}>
      <label>Название
        <input autoFocus required name="name" maxLength="150" defaultValue={venue.name} />
        <FieldError name="name" error={action.error} />
      </label>
      <AddressField venue={venue} point={point} setPoint={setPoint} error={action.error} />
      {!action.error?.fields && <div className="wide"><ActionError error={action.error} /></div>}
      <div className="links wide">
        <button className="button" disabled={action.busy}>Сохранить</button>
        <button type="button" disabled={action.busy} onClick={cancel}>Отмена</button>
      </div>
    </form>
  )
}

export default function Venues() {
  const venues = useData('venues/', true)
  const [editing, setEditing] = useState(null)
  function saved() {
    setEditing(null)
    venues.reload()
  }
  return (
    <section className="venues">
      <div className="section-head">
        <h2>Площадки</h2>
        {!editing && <button className="button" onClick={() => setEditing({})}>+ Новая площадка</button>}
      </div>
      {editing && <VenueForm venue={editing} cancel={() => setEditing(null)} saved={saved} />}
      <Feedback query={venues} />
      {venues.data && !editing && <DataTable items={venues.data} headers={['Название', 'Адрес', 'Действия']}
        cells={place => [place.name, place.address, (
          <div className="links">
            <button className="text-link" onClick={() => setEditing(place)}>Изменить</button>
            <DeleteButton name={place.name} path={'venues/' + place.id + '/'} onDelete={venues.reload} />
          </div>
        )]} />}
    </section>
  )
}
