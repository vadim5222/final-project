import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { request } from '../api/client'
import ConfirmAction from '../components/ConfirmAction'
import DataTable from '../components/DataTable'
import { Empty, Resource } from '../components/Feedback'
import { FormError } from '../components/FormField'
import { CalendarControls, CalendarGrid, useCalendar } from '../components/TrainingCalendar'
import useData from '../hooks/useData'
import { useSession } from '../hooks/useSession'
import useSubmit from '../hooks/useSubmit'
import { formatDateTime, weekdays } from '../labels'

const privateData = { authenticated: true }

export function ParticipantCalendar() {
  const calendar = useCalendar()
  const data = useData(`calendar/?start=${calendar.start}&end=${calendar.end}`, privateData)
  return <section className="page-stack">
    <h1>Календарь тренировок</h1>
    <div className="panel feature-panel"><CalendarControls calendar={calendar} /></div>
    <Resource resource={data} pending="Загружаем тренировки…">
      {events => <CalendarGrid calendar={calendar} events={events} />}
    </Resource>
  </section>
}

export function FavoriteButton({ section }) {
  const { user } = useSession()
  const data = useData(user?.role === 'participant' ? 'favorites/' : null, privateData)
  const { submit, error, busy } = useSubmit()
  const [optimistic, setOptimistic] = useState(null)
  if (user?.role !== 'participant') return null
  const saved = optimistic?.data === data.data ? optimistic.saved : data.data?.some(item => item.id === section)
  return <div className="form-actions">
    <FormError error={error || data.error} />
    <button type="button" className="button button-outline" aria-pressed={Boolean(saved)}
      disabled={busy || !data.data} onClick={() => submit(async signal => {
        await request(`favorites/${section}/`, { method: saved ? 'DELETE' : 'PUT', authenticated: true, signal })
        setOptimistic({ data: data.data, saved: !saved })
        data.reload()
      })}>{saved ? 'Убрать из избранного' : 'В избранное'}</button>
    <Link to="/enrollments/favorites">Сравнить избранное</Link>
  </div>
}

export function Favorites() {
  const data = useData('favorites/', privateData)
  const { submit, busy, error } = useSubmit()
  const columns = [
    { label: 'Секция', render: row => <Link to={`/sections/${row.id}`}>{row.name}</Link> },
    { label: 'Расписание, площадки и места', render: row => row.groups.length ? (
      <ul className="comparison-groups">{row.groups.map(group => <li key={group.id}>
        <strong>{group.name}</strong><span>{group.venue} · {group.address}</span>
        <span>{group.open ? `Свободно ${group.spots} из ${group.capacity}` : 'Набор закрыт'}</span>
        <span>{group.slots.map(slot => `${weekdays[slot.weekday - 1]} ${slot.starts_at.slice(0, 5)}–${slot.ends_at.slice(0, 5)}`)
          .join(', ') || 'Расписание ещё не добавлено'}</span>
      </li>)}</ul>
    ) : 'Группы ещё не добавлены' },
    { label: 'Действие', render: row => <button type="button" className="text-button delete-action" disabled={busy}
      onClick={() => submit(async signal => {
        await request(`favorites/${row.id}/`, { method: 'DELETE', authenticated: true, signal })
        data.reload()
      })}>Убрать</button> },
  ]
  return <section className="page-stack">
    <h1>Избранные секции</h1>
    <FormError error={error} />
    <Resource resource={data} pending="Загружаем избранное…">
      {rows => rows.length ? <DataTable label="Сравнение секций" columns={columns} rows={rows} /> :
        <Empty title="Избранное пока пусто"><Link to="/sections">Открыть каталог секций</Link></Empty>}
    </Resource>
  </section>
}

export function Family() {
  const data = useData('family/', privateData)
  const [name, setName] = useState('')
  const [editing, setEditing] = useState(null)
  const [removing, setRemoving] = useState(null)
  const { submit, busy, error, clearError } = useSubmit()

  function edit(member) {
    setEditing(member?.id ?? null)
    setName(member?.name ?? '')
    clearError()
  }

  return <section className="page-stack">
    <header className="page-heading"><h1>Семейный кабинет</h1>
      <p>Добавьте детей, чтобы выбирать участника при подаче заявки в секцию.</p></header>
    <form className="panel feature-panel form-actions" onSubmit={event => {
      event.preventDefault()
      submit(async signal => {
        await request(editing ? `family/${editing}/` : 'family/', {
          method: editing ? 'PATCH' : 'POST', body: { name }, authenticated: true, signal,
        })
        edit(null)
        data.reload()
      })
    }}>
      <label className="field"><span>Имя и фамилия ребёнка</span>
        <input required maxLength={120} value={name} onChange={event => setName(event.target.value)} />
      </label>
      <button className="button button-primary" disabled={busy}>{editing ? 'Сохранить' : 'Добавить ребёнка'}</button>
      {editing && <button className="button button-outline" type="button" disabled={busy} onClick={() => edit(null)}>Отмена</button>}
      <FormError error={error} />
    </form>
    <Resource resource={data} pending="Загружаем список детей…">
      {rows => rows.length ? <DataTable label="Дети" rows={rows} columns={[
        { label: 'Ребёнок', render: row => row.name },
        { label: 'Действия', render: row => <div className="table-actions">
          <button type="button" className="text-button" disabled={busy} onClick={() => edit(row)}>Изменить</button>
          <button type="button" className="text-button delete-action" disabled={busy} onClick={() => setRemoving(row)}>Удалить</button>
        </div> },
      ]} /> : <Empty title="Дети ещё не добавлены" />}
    </Resource>
    {removing && <ConfirmAction title="Удалить из семейного кабинета?" confirmText="Удалить"
      onClose={() => setRemoving(null)} onConfirm={async signal => {
        await request(`family/${removing.id}/`, { method: 'DELETE', authenticated: true, signal })
        if (editing === removing.id) edit(null)
        setRemoving(null)
        data.reload()
      }}>{removing.name}</ConfirmAction>}
  </section>
}

export function Notices() {
  const data = useData('notifications/', privateData)
  const { reload } = data
  useEffect(() => {
    const timer = window.setInterval(reload, 30000)
    window.addEventListener('focus', reload)
    return () => {
      window.clearInterval(timer)
      window.removeEventListener('focus', reload)
    }
  }, [reload])
  return <section className="page-stack">
    <header className="page-heading heading-with-action">
      <h1>Уведомления</h1>
      <button type="button" className="button button-outline" disabled={data.loading} onClick={reload}>Обновить</button>
    </header>
    <Resource resource={data} pending="Загружаем уведомления…">
      {rows => rows.length ? <ol className="timeline panel feature-panel" aria-live="polite">
        {rows.map(row => <li key={row.id}><strong>{row.message}</strong>
          {row.created_at && <time dateTime={row.created_at}>{formatDateTime(row.created_at, true)}</time>}
        </li>)}
      </ol> : <Empty title="Уведомлений пока нет" />}
    </Resource>
  </section>
}
