import { useState } from 'react'
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom'
import { Empty, Problem, Resource } from '../components/Feedback'
import Pagination from '../components/Pagination'
import useData from '../hooks/useData'
import { formatDate, formatDateTime, levels, positiveId, weekdays } from '../labels'

function GroupCard({ group }) {
  const [opened, setOpened] = useState(false)
  const schedule = useData(opened ? `groups/${group.id}/schedule/` : null)
  const open = group.is_open && new Date(group.enrollment_deadline).getTime() > Date.now()
  const state = !open ? 'Набор закрыт' : group.spots_available ? 'Набор открыт' : 'Мест нет'

  return (
    <article className="panel group-card">
      <div className="group-heading">
        <div><p className="category">{levels[group.level]}</p><h3>{group.name}</h3></div>
        <span className={'badge ' + (open && group.spots_available ? 'approved' : 'neutral')}>{state}</span>
      </div>
      <dl className="facts">
        <div><dt>Площадка</dt><dd>{group.venue.name}<small>{group.venue.address}</small></dd></div>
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
    </article>
  )
}

function Groups({ section }) {
  const [params, setParams] = useSearchParams()
  const page = positiveId(params.get('page')) || 1
  const groups = useData(`groups/?section=${section}&page=${page}`)
  return (
    <div className="page-stack">
      <h2 className="section-title">Тренировочные группы</h2>
      <Resource resource={groups} pending="Загружаем группы…">
        {data => data.results.length ? (
          <>
            <div className="group-grid">{data.results.map(group => <GroupCard key={group.id} group={group} />)}</div>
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
              </header>
              <Groups section={data.id} />
            </>
          )}
        </Resource>
      )}
    </section>
  )
}
