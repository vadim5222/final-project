import { enrollmentStatuses } from '../labels'

const dateFormats = {
  day: new Intl.DateTimeFormat('ru-RU', { day: 'numeric', month: 'short', timeZone: 'UTC' }),
  month: new Intl.DateTimeFormat('ru-RU', { month: 'short', year: '2-digit', timeZone: 'UTC' }),
  year: new Intl.DateTimeFormat('ru-RU', { year: 'numeric', timeZone: 'UTC' }),
}

const trendLabels = { day: 'По дням', month: 'По месяцам', year: 'По годам' }

function percent(number, total) {
  return total ? Math.round(number * 100 / total) : null
}

function Trend({ unit, points }) {
  const peak = points.reduce((largest, point) => point.count > largest.count ? point : largest, { count: 0 })
  const label = date => dateFormats[unit].format(new Date(date + 'T00:00:00Z'))
  return <section className="panel feature-panel analytics-trend">
    <div className="section-heading">
      <div><h2>Динамика заявок</h2><p className="muted">{trendLabels[unit]}</p></div>
      {peak.count > 0 && <p className="analytics-peak"><span>Пик заявок</span><strong>{peak.count} · {label(peak.date)}</strong></p>}
    </div>
    {points.length ? (
      <div className="trend-scroll" tabIndex={0} role="region" aria-label="Динамика заявок, прокручиваемая диаграмма">
        <ul className="trend-bars" style={{ '--columns': points.length }}>
          {points.map(point => <li key={point.date}>
            <strong>{point.count}</strong>
            <div className="trend-bar-track" aria-hidden="true">
              <div className="trend-bar" style={{ height: `${percent(point.count, peak.count) ?? 0}%` }} />
            </div>
            <time dateTime={point.date}>{label(point.date)}</time>
          </li>)}
        </ul>
      </div>
    ) : <p className="muted">За выбранный период заявок нет.</p>}
  </section>
}

function StatusBreakdown({ statuses, total }) {
  return <section className="panel feature-panel">
    <h2>Статусы заявок</h2>
    <ul className="analytics-legend">
      {Object.entries(statuses).map(([status, count]) => <li key={status}>
        <div><span className={`status-dot status-${status}`} aria-hidden="true" />
          <span>{enrollmentStatuses[status]}</span></div>
        <strong>{count} <small>{percent(count, total) ?? 0}%</small></strong>
      </li>)}
    </ul>
    {total > 0 && <div className="status-bar" aria-hidden="true">
      {Object.entries(statuses).filter(([, count]) => count > 0).map(([status, count]) => (
        <span key={status} className={`status-${status}`} style={{ flexGrow: count }} />
      ))}
    </div>}
  </section>
}

function SectionRanking({ sections }) {
  const top = sections.filter(section => section.requests > 0).slice(0, 5)
  return <section className="panel feature-panel">
    <h2>Популярные секции</h2>
    {top.length ? <ol className="analytics-ranking">
      {top.map(section => <li key={section.id}>
        <div><span>{section.name}</span><strong>{section.requests}</strong></div>
        <div className="analytics-track" aria-hidden="true">
          <div style={{ width: `${percent(section.requests, top[0].requests)}%` }} />
        </div>
      </li>)}
    </ol> : <p className="muted">За выбранный период заявок нет.</p>}
  </section>
}

export default function ReportAnalytics({ report }) {
  const { statuses, attendance, trend } = report.analytics
  const approval = percent(statuses.approved, report.requests)
  const attendanceRate = percent(attendance.present, attendance.marked)
  const fullGroups = report.groups.filter(group => group.approved >= group.capacity).length

  return <>
    <dl className="analytics-metrics">
      <div className="panel">
        <dt>Заявки за период</dt><dd>{report.requests}</dd>
        <span>{statuses.pending} на рассмотрении</span>
      </div>
      <div className="panel">
        <dt>Доля подтверждённых</dt><dd>{approval === null ? '—' : `${approval}%`}</dd>
        <span>{statuses.approved} из {report.requests} заявок</span>
      </div>
      <div className="panel">
        <dt>Посещаемость</dt><dd>{attendanceRate === null ? '—' : `${attendanceRate}%`}</dd>
        <span>{attendance.present} из {attendance.marked} отметок</span>
      </div>
      <div className="panel">
        <dt>Группы без мест</dt><dd>{fullGroups}</dd>
        <span>из {report.groups.length} групп</span>
      </div>
    </dl>
    <div className="analytics-grid">
      <Trend {...trend} />
      <StatusBreakdown statuses={statuses} total={report.requests} />
      <SectionRanking sections={report.sections} />
    </div>
  </>
}
