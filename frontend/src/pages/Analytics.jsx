import { Link, useSearchParams } from 'react-router-dom'
import useData from '../hooks/useData'
import { useSession } from '../hooks/useSession'
import { datePart, statuses } from '../labels'
import Feedback from '../components/Feedback'
import DataTable from '../components/DataTable'

const palette = {
  approved: '#30bced', pending: '#fc785f', rejected: '#303036', withdrawn: '#aea7bb', expired: '#e3dfe4',
}

function percent(value, total) {
  return total ? Math.round(value / total * 100) + '%' : '—'
}

function Distribution({ counts, total }) {
  let edge = 0
  const stops = Object.keys(palette).map(key => {
    const start = edge
    edge += counts[key] / total * 100
    return palette[key] + ' ' + start + '% ' + edge + '%'
  })
  return <article>
    <h3>Статусы заявок</h3>
    <div className="distribution">
      <div className="ring" aria-hidden="true" style={{ background: 'conic-gradient(' + stops.join(',') + ')' }}>
        <strong>{total}<small>Всего</small></strong>
      </div>
      <dl>
        {Object.keys(palette).map(key => <div key={key}>
          <dt><i style={{ background: palette[key] }} />{statuses[key]}</dt>
          <dd>{counts[key]}</dd>
        </div>)}
      </dl>
    </div>
  </article>
}

function Sports({ sports }) {
  return <article>
    <h3>Заявки по видам спорта</h3>
    <div className="sports-chart">
      {sports.map(sport => <div key={sport.name}>
        <div><span>{sport.name}</span><b>{sport.count}</b></div>
        <div className="track"><i style={{ width: percent(sport.count, sports[0].count) }} /></div>
      </div>)}
    </div>
  </article>
}

function Applications({ days }) {
  const max = days.reduce((peak, item) => Math.max(peak, item.count), 1)
  return <article className="wide">
    <h3>Динамика заявок</h3>
    <small>Дни подачи заявок на выбранные старты</small>
    <div className="timeline" tabIndex={0} role="region" aria-label="Заявки по дате подачи">
      {days.map(({ day, count }) => <div key={day} title={day}>
        <div><b>{count}</b><i style={{ height: percent(count, max) }} /></div>
        <time dateTime={day}>{day.split('-').reverse().join('.')}</time>
      </div>)}
    </div>
  </article>
}

function Stats({ data }) {
  const { totals, events } = data
  if (!events.length) return <p className="notice">За этот период нет опубликованных стартов. Измените даты.</p>
  return <>
    <dl className="totals">
      <div><dt>Соревнования</dt><dd>{events.length}</dd></div>
      <div><dt>Заявки</dt><dd>{totals.entries}</dd></div>
      <div><dt>Заполненность</dt><dd>{percent(totals.approved, totals.capacity)}</dd><small>{totals.approved} из {totals.capacity} мест</small></div>
      <div><dt>Отмечено на входе</dt><dd>{totals.attended}</dd><small>из {totals.approved} допущенных</small></div>
    </dl>
    {totals.entries > 0 ? <div className="charts">
      <Distribution counts={data.statuses} total={totals.entries} />
      <Sports sports={data.sports} />
      <Applications days={data.days} />
    </div> : <p className="notice">На выбранные старты ещё нет заявок.</p>}
    <section>
      <h2>Заполненность стартов</h2>
      <DataTable items={events} headers={['Соревнование', 'Дата', 'Заявки', 'Места заняты', 'На месте']}
        cells={event => [
          <Link to={'/events/' + event.id + '/manage'}>{event.title}</Link>,
          datePart(event.starts_at, { dateStyle: 'medium' }), event.entries,
          <div>{event.approved} из {event.capacity} · {percent(event.approved, event.capacity)}
            <div className="track"><i style={{ width: percent(event.approved, event.capacity) }} /></div>
          </div>, event.attended,
        ]} />
    </section>
  </>
}

export default function Analytics() {
  const { user } = useSession()
  const [params, setParams] = useSearchParams()
  const start = params.get('start') || ''
  const end = params.get('end') || ''
  const invalid = Boolean(start && end && start > end)
  const query = useData(invalid ? null : 'analytics/?' + params)

  function apply(e) {
    e.preventDefault()
    const filters = new URLSearchParams()
    for (const [field, value] of new FormData(e.currentTarget)) {
      if (value) filters.set(field, value)
    }
    if (filters.toString() === params.toString()) query.reload()
    else setParams(filters)
  }

  return <div className="analytics">
    <p className="eyebrow">{user.role === 'admin' ? 'Все старты' : 'Мои старты'}</p>
    <h1>Аналитика</h1>
    <form className="compact" key={params.toString()} onSubmit={apply}>
      <label>Дата старта от<input type="date" name="start" defaultValue={start} /></label>
      <label>До включительно<input type="date" name="end" defaultValue={end} /></label>
      <button className="button">Показать</button>
      {params.size > 0 && <Link className="text-link" to="/analytics">За всё время</Link>}
    </form>
    {invalid ? <p className="error" role="alert">Дата начала периода позже даты окончания.</p>
      : <><Feedback query={query} />{query.data && <Stats data={query.data} />}</>}
  </div>
}
