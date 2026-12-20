import { useState } from 'react'
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom'
import { request } from '../api/client'
import { EnrollmentStatus } from '../components/Enrollments'
import { Empty, Problem, Resource } from '../components/Feedback'
import { FormError } from '../components/FormField'
import Pagination from '../components/Pagination'
import useData from '../hooks/useData'
import { useSession } from '../hooks/useSession'
import useSubmit from '../hooks/useSubmit'
import { useToast } from '../hooks/useToasts'
import { formatDate, formatDateTime, levels, positiveId, weekdays } from '../labels'
import { FavoriteButton } from './ParticipantTools'
import { routeUrl } from './Venues'

function GroupCard({ group, enrollments, ownLoaded, family, refresh }) {
  const [opened, setOpened] = useState(false)
  const [submitted, setSubmitted] = useState({})
  const [member, setMember] = useState('')
  const schedule = useData(opened ? `groups/${group.id}/schedule/` : null)
  const { user, id } = useSession()
  const location = useLocation()
  const notify = useToast()
  const { busy, error, submit, clearError } = useSubmit()
  const open = group.is_open && new Date(group.enrollment_deadline).getTime() > Date.now()
  const state = !open ? 'Набор закрыт' : group.spots_available ? 'Набор открыт' : 'Мест нет'
  const available = open && group.spots_available > 0
  const own = enrollments?.find(record => String(record.family_member?.id ?? '') === member) ?? submitted[member]

  function apply(event) {
    event.preventDefault()
    submit(async signal => {
      try {
        const result = await request(`groups/${group.id}/apply/`, {
          method: 'POST', body: member ? { family_member: Number(member) } : {}, authenticated: true, signal,
        })
        signal.throwIfAborted()
        setSubmitted(previous => ({ ...previous, [member]: result }))
        notify('Заявка отправлена тренеру.')
        refresh()
      } catch (problem) {
        if (problem.status === 409) refresh()
        throw problem
      }
    })
  }

  return (
    <article className="panel group-card">
      <div className="group-heading">
        <div><p className="category">{levels[group.level]}</p><h3>{group.name}</h3></div>
        <span className={'badge ' + (open && group.spots_available ? 'approved' : 'neutral')}>{state}</span>
      </div>
      <dl className="facts">
        <div><dt>Площадка</dt><dd>{group.venue.name}<small>{group.venue.address}</small>
          <a href={routeUrl(group.venue.address)} target="_blank" rel="noreferrer">Маршрут</a></dd></div>
        <div><dt>Тренер</dt><dd>{group.coach.username}</dd></div>
        <div><dt>Сезон</dt><dd>{formatDate(group.starts_on)} — {formatDate(group.ends_on)}</dd></div>
        <div><dt>Свободные места</dt><dd>{group.spots_available} из {group.capacity}</dd></div>
        <div><dt>Приём заявок до</dt><dd>{formatDateTime(group.enrollment_deadline)}</dd></div>
      </dl>
      <details className="schedule" onToggle={event => {
        if (event.currentTarget.open) setOpened(true)
      }}>
        <summary>Расписание</summary>
        <Resource resource={schedule} pending="Загружаем расписание…">
          {data => data.slots.length ? (
            <ul className="schedule-list">{data.slots.map(slot => (
              <li key={slot.id}><span>{weekdays[slot.weekday - 1]}</span><strong>{slot.starts_at}–{slot.ends_at}</strong></li>
            ))}</ul>
          ) : <p className="muted">Тренировки ещё не добавлены.</p>}
        </Resource>
      </details>
      {user?.role === 'participant' && (
        <div className="group-actions">
          <FormError error={error} />
          {family?.length > 0 && <label className="field">
            <span>Участник</span>
            <select value={member} disabled={busy} onChange={event => {
              setMember(event.target.value)
              clearError()
            }}>
              <option value="">Я</option>
              {family.map(child => <option value={child.id} key={child.id}>{child.name}</option>)}
            </select>
          </label>}
          {own ? (
            <div className="form-actions">
              <EnrollmentStatus status={own.status} />
              <Link className="button button-outline" to={`/enrollments?record=${own.id}`}>Открыть заявку</Link>
            </div>
          ) : available && ownLoaded ? (
            <form onSubmit={apply}>
              <button type="submit" className="button button-primary" disabled={busy}>
                {busy ? 'Отправляем…' : 'Подать заявку'}
              </button>
            </form>
          ) : null}
        </div>
      )}
      {!id && available && <Link className="button button-outline group-login" to="/auth"
        state={{ from: location.pathname + location.search }}>Войти для записи</Link>}
    </article>
  )
}

function Groups({ section }) {
  const [params, setParams] = useSearchParams()
  const page = positiveId(params.get('page')) || 1
  const groups = useData(`groups/?section=${section}&page=${page}`)
  const { user } = useSession()
  const own = useData(user?.role === 'participant' ? 'enrollments/' : null,
    { authenticated: true, allPages: true })
  const family = useData(user?.role === 'participant' ? 'family/' : null, { authenticated: true })
  const enrollments = new Map()
  own.data?.forEach(record => {
    if (!enrollments.has(record.group.id)) enrollments.set(record.group.id, [])
    enrollments.get(record.group.id).push(record)
  })

  function refresh() {
    own.reload()
    groups.reload()
  }

  return (
    <div className="page-stack">
      <h2 className="section-title">Тренировочные группы</h2>
      {own.error && <Problem error={own.error} onRetry={own.reload} busy={own.loading} />}
      {family.error && <Problem error={family.error} onRetry={family.reload} busy={family.loading} />}
      <Resource resource={groups} pending="Загружаем группы…">
        {data => data.results.length ? (
          <>
            <div className="group-grid">{data.results.map(group => <GroupCard key={group.id} group={group}
              enrollments={enrollments.get(group.id)} ownLoaded={own.data !== null} family={family.data} refresh={refresh} />)}</div>
            <Pagination data={data} page={page} onChange={number => setParams(number === 1 ? {} : { page: number })}
              label="Страницы групп" />
          </>
        ) : <Empty title="В секции пока нет групп" />}
      </Resource>
    </div>
  )
}

export default function Section() {
  const { id: routeId } = useParams()
  const { state } = useLocation()
  const id = positiveId(routeId)
  const section = useData(id ? `sections/${id}/` : null)
  const back = state?.catalogSearch?.startsWith('?') ? state.catalogSearch : ''

  return (
    <section className="page-stack">
      <Link className="back-link" to={'/sections' + back}>← К каталогу</Link>
      {!id ? <Problem error={{ status: 404 }} /> : (
        <Resource resource={section} pending="Загружаем карточку секции…">
          {data => (
            <>
              <header className="panel detail-heading">
                <p className="category">{data.sport.name}</p>
                <h1>{data.name}</h1>
                {data.description && <p>{data.description}</p>}
                <FavoriteButton key={data.id} section={data.id} />
              </header>
              <Groups section={data.id} />
            </>
          )}
        </Resource>
      )}
    </section>
  )
}
