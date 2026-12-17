import { Link, useLocation } from 'react-router-dom'
import { datePart, eventStatus, formats } from '../labels'

export function Status({ event }) {
  const status = eventStatus(event)
  return <span className={'status ' + (status === 'Регистрация открыта' ? 'open' : '')}>{status}</span>
}

export default function EventList({ events, empty = 'Соревнований пока нет.' }) {
  const { pathname, search } = useLocation()
  if (!events.length) return <p className="notice">{empty}</p>

  return (
    <ul className="events">
      {events.map(event => (
        <li key={event.id}>
          <Link className="event" to={'/events/' + event.id} state={{ from: pathname + search }}>
            <time dateTime={event.starts_at}>
              <b>{datePart(event.starts_at, { day: '2-digit' })}</b>
              {datePart(event.starts_at, { month: 'short' }).replace('.', '')}
            </time>
            <div className="event-title">
              <small>{event.sport.name} · {formats[event.format]} зачёт</small>
              <h3>{event.title}</h3>
            </div>
            <div className="event-place">
              {event.venue.name}
              <small>{datePart(event.starts_at, { year: 'numeric' })} · {datePart(event.starts_at, { timeStyle: 'short' })} мск</small>
            </div>
            <Status event={event} />
            <span className="arrow" aria-hidden="true">↗</span>
          </Link>
        </li>
      ))}
    </ul>
  )
}
