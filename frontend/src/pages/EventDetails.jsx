import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import DataTable from '../components/DataTable'
import { Status } from '../components/EventList'
import Feedback, { Problem } from '../components/Feedback'
import useData from '../hooks/useData'
import { useSession } from '../hooks/useSession'
import { dateTime, formats } from '../labels'
import { ActionError, DeleteButton } from '../components/Forms'
import Participation from '../components/Participation'
import Bracket from '../components/Bracket'
import useAction from '../hooks/useAction'

function Results({ event }) {
  const results = useData('events/' + event.id + '/results/')
  if (!results.data) return <Feedback query={results} />
  const items = results.data.results

  if (event.format === 'team') {
    if (results.data.bracket.length) return <Bracket rounds={results.data.bracket} event={event} />
    return <DataTable headers={['Хозяева', 'Счёт', 'Гости']} items={items}
      cells={m => [m.home, m.home_score + ' : ' + m.away_score, m.away]} />
  }
  return <DataTable headers={['Место', 'Участник', 'Результат']} items={items}
    cells={r => [r.place, r.name, r.performance]} />
}

function DraftActions({ event, refresh }) {
  const action = useAction()
  const navigate = useNavigate()
  const { notify } = useSession()
  const path = 'events/' + event.id + '/'

  async function publish() {
    if (!window.confirm('Опубликовать старт? Изменение и удаление станут недоступны.')) return
    if (await action.send(path + 'publish/', {})) {
      notify('Регистрация открыта')
      refresh()
    }
  }

  return (
    <section>
      <div className="links">
        <button className="button" disabled={action.busy} onClick={publish}>Опубликовать</button>
        <Link className="text-link" to={'/organizer/editor?id=' + event.id}>Изменить</Link>
        <DeleteButton path={path} name={event.title} onDelete={() => navigate('/organizer', { replace: true })} />
      </div>
      <ActionError error={action.error} />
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
        <div><dt>Площадка</dt><dd>{event.venue.name}<small>{event.venue.address}</small>
          <small><Link className="text-link" to={'/venues?venue=' + event.venue.id}>Показать на карте</Link></small>
        </dd></div>
        <div><dt>Организатор</dt><dd>{event.organizer.username}</dd></div>
        <div><dt>{event.format === 'team' ? 'Допущено команд' : 'Допущено участников'}</dt>
          <dd>{event.capacity - event.available} из {event.capacity}</dd>
        </div>
        <div><dt>Свободных мест</dt><dd>{event.available}</dd></div>
      </dl>
      {event.status === 'finished' && <section><h2>Результаты</h2><Results event={event} /></section>}
      {canManage && event.status === 'draft' && <DraftActions event={event} refresh={query.reload} />}
      {canManage && event.status !== 'draft' && (
        <section><Link className="button" to={'/events/' + id + '/manage'}>Заявки и протокол →</Link></section>
      )}
      {user?.role === 'participant' && <Participation event={event} refresh={query.reload} />}
      {!user && event.status === 'published' && Date.parse(event.deadline) > Date.now() && (
        <section><Link className="button" to="/auth" state={{ from: '/events/' + id }}>Войти для участия</Link></section>
      )}
    </>
  )
}
