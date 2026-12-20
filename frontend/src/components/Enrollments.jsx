import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import DataTable from './DataTable'
import EnrollmentActions from './EnrollmentActions'
import { Empty, Problem, Resource } from './Feedback'
import Pagination from './Pagination'
import useData from '../hooks/useData'
import { enrollmentStatuses, formatDateTime, positiveId } from '../labels'

export function EnrollmentStatus({ status }) {
  return <span className={`badge ${status}`}>{enrollmentStatuses[status] || status}</span>
}

function EnrollmentDetails({ id, page, onPage, close, coach, reloadList }) {
  const detail = useData(id ? `enrollments/${id}/` : null, { authenticated: true })
  const history = useData(id && detail.data ? `enrollments/${id}/history/?page=${page}` : null,
    { authenticated: true })
  const [lastChange, setLastChange] = useState(null)

  function refresh() {
    detail.reload()
    history.reload()
    reloadList()
  }

  function changed(result) {
    setLastChange({ previous: detail.data, result })
    refresh()
  }

  return (
    <aside className="panel record-detail" aria-label="История заявки">
      <div className="section-heading">
        <h2>История заявки</h2>
        <div className="form-actions">
          {id && <button type="button" className="button button-outline" disabled={detail.loading}
            onClick={refresh}>Обновить заявку</button>}
          <button type="button" className="button button-outline" onClick={close}>Закрыть</button>
        </div>
      </div>
      {!id ? <Problem error={{ status: 404 }} /> : (
        <Resource resource={detail} pending="Загружаем заявку…">
          {saved => {
            const record = lastChange?.previous === saved ? lastChange.result : saved
            return (
              <>
                <p><strong>{record.group.section_name}</strong> · {record.group.name}</p>
                <EnrollmentStatus status={record.status} />
                {(coach || record.family_member) && <p className="muted">
                  Участник · {record.family_member?.name ?? record.participant.username}
                  {coach && record.family_member && ` · аккаунт ${record.participant.username}`}
                </p>}
                <EnrollmentActions record={record} coach={coach} onChanged={changed} />
                <Resource resource={history} pending="Загружаем историю…">
                  {data => data.results.length ? (
                    <>
                      <ol className="timeline">
                        {data.results.map(item => (
                          <li key={item.created_at + item.to_status}>
                            <strong>{enrollmentStatuses[item.to_status]}</strong>
                            <time dateTime={item.created_at}>{formatDateTime(item.created_at, true)}</time>
                            {item.reason && <p>{item.reason}</p>}
                          </li>
                        ))}
                      </ol>
                      <Pagination data={data} page={page} onChange={onPage} label="Страницы истории" />
                    </>
                  ) : <p className="muted">У заявки пока нет истории.</p>}
                </Resource>
              </>
            )
          }}
        </Resource>
      )}
    </aside>
  )
}

export default function Enrollments({ coach = false }) {
  const [params, setParams] = useSearchParams()
  const page = positiveId(params.get('page')) || 1
  const recordId = params.get('record')
  const status = params.get('status') || ''
  const historyPage = positiveId(params.get('historyPage')) || 1
  const endpoint = coach ? 'coach/enrollments/' : 'enrollments/'
  const apiQuery = new URLSearchParams({ page })
  if (coach && status) apiQuery.set('status', status)
  const list = useData(endpoint + '?' + apiQuery, { authenticated: true })

  function selection(id) {
    const next = new URLSearchParams(params)
    if (id) next.set('record', id)
    else next.delete('record')
    next.delete('historyPage')
    return next
  }

  function setPage(name, value) {
    setParams(previous => {
      const next = new URLSearchParams(previous)
      if (value === 1) next.delete(name)
      else next.set(name, value)
      return next
    })
  }

  const columns = [
    { label: 'Секция и группа', render: row => <><strong>{row.group.section_name}</strong><small>{row.group.name}</small></> },
    { label: 'Участник', render: row => row.family_member
      ? <>{row.family_member.name}{coach && <small>{row.participant.username}</small>}</>
      : coach ? row.participant.username : 'Я' },
    { label: 'Статус', render: row => <EnrollmentStatus status={row.status} /> },
    { label: 'Дата подачи', render: row => formatDateTime(row.created_at) },
    { label: 'Действие', render: row => <Link to={'?' + selection(row.id)}
      aria-current={String(row.id) === recordId ? 'true' : undefined}>История</Link> },
  ]

  return (
    <>
      <div className="list-controls">
        {coach && (
          <label className="field standalone-filter">
            <span>Статус заявки</span>
            <select value={status} onChange={event => {
              const value = event.target.value
              setParams(value ? { status: value } : {})
            }}>
              <option value="">Все статусы</option>
              {Object.entries(enrollmentStatuses).map(([value, name]) =>
                <option key={value} value={value}>{name}</option>)}
            </select>
          </label>
        )}
        <button type="button" className="button button-outline" disabled={list.loading}
          onClick={list.reload}>Обновить список</button>
      </div>
      <Resource resource={list} pending="Загружаем заявки…">
        {data => data.results.length ? (
          <>
            <DataTable label={coach ? 'Очередь тренера' : 'Мои заявки'} columns={columns} rows={data.results} />
            <Pagination data={data} page={page} onChange={value => setPage('page', value)} />
          </>
        ) : <Empty title={coach ? 'В очереди нет заявок' : 'У вас пока нет заявок'}>
          {coach ? <p>Выберите другой статус или вернитесь позже.</p> : <Link to="/sections">Открыть каталог секций</Link>}
        </Empty>}
      </Resource>
      {recordId !== null && <EnrollmentDetails key={recordId} id={positiveId(recordId)} page={historyPage}
        onPage={value => setPage('historyPage', value)} close={() => setParams(selection(null))}
        coach={coach} reloadList={list.reload} />}
    </>
  )
}
