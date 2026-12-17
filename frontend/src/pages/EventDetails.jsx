import { Link, useLocation, useParams } from 'react-router-dom'
import DataTable from '../components/DataTable'
import { Status } from '../components/EventList'
import Feedback, { Problem } from '../components/Feedback'
import useData from '../hooks/useData'
import { useSession } from '../hooks/useSession'
import { dateTime, formats, statuses } from '../labels'

function Results({ event }) {
  const results = useData('events/' + event.id + '/results/')
  if (!results.data) return <Feedback query={results} />
  const items = results.data.results

  if (event.format === 'team') {
    return <DataTable headers={['Хозяева', 'Счёт', 'Гости']} items={items}
      cells={m => [m.home, m.home_score + ' : ' + m.away_score, m.away]} />
  }
  return <DataTable headers={['Место', 'Участник', 'Результат']} items={items}
    cells={r => [r.place, r.name, r.performance]} />
}

function Entries({ id }) {
  const entries = useData('events/' + id + '/entries/', true)
  return (
    <section>
      <h2>Заявки</h2>
      <Feedback query={entries} />
      {entries.data && <DataTable items={entries.data} empty="Заявок пока нет."
        headers={['Участник', 'Команда', 'Дата подачи', 'Статус']}
        cells={e => [e.applicant, e.team || 'Личный зачёт', dateTime(e.created_at), statuses[e.status]]} />}
    </section>
  )
}

export default function EventDetails() {
  const { id } = useParams()
  const { state } = useLocation()
  const { user } = useSession()
  const valid = /^[1-9]\d*$/.test(id) && Number.isSafeInteger(Number(id))
  const query = useData(valid ? 'events/' + id + '/' : null)
  if (!valid) return <Problem status={404} message="Соревнование не найдено." />
  if (!query.data) return <Feedback query={query} />

  const event = query.data
  const canManage = user?.role === 'admin' || (user?.role === 'organizer' && user.id === event.organizer_id)

  return (
    <>
      <Link to={state?.from || '/events'} className="back">← Назад к списку</Link>
      <div className="detail-head">
        <p className="eyebrow">{event.sport.name} · {formats[event.format]} зачёт</p>
        <h1>{event.title}</h1>
        <Status event={event} />
      </div>
      <dl className="facts">
        <div><dt>Старт</dt><dd>{dateTime(event.starts_at)}</dd></div>
        <div><dt>Приём заявок до</dt><dd>{dateTime(event.deadline)}</dd></div>
        <div><dt>Площадка</dt><dd>{event.venue.name}<small>{event.venue.address}</small></dd></div>
        <div><dt>Организатор</dt><dd>{event.organizer.username}</dd></div>
        <div><dt>{event.format === 'team' ? 'Допущено команд' : 'Допущено участников'}</dt>
          <dd>{event.capacity - event.available} из {event.capacity}</dd>
        </div>
        <div><dt>Свободных мест</dt><dd>{event.available}</dd></div>
      </dl>
      {event.status === 'finished' && <section><h2>Результаты</h2><Results event={event} /></section>}
      {canManage && event.status !== 'draft' && <Entries id={id} />}
    </>
  )
}
