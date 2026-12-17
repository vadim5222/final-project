import { useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import DataTable from '../components/DataTable'
import Feedback from '../components/Feedback'
import Pagination from '../components/Pagination'
import useData from '../hooks/useData'
import { dateTime, statuses } from '../labels'

function History({ entry }) {
  const history = useData('entries/' + entry.id + '/history/', true)
  return (
    <section>
      <h2>История · {entry.event}</h2>
      <Feedback query={history} />
      {history.data && <DataTable items={history.data}
        headers={['Дата', 'Автор', 'Статус', 'Причина']}
        cells={row => [dateTime(row.changed_at), row.actor.username, statuses[row.new_status], row.reason || '—']} />}
    </section>
  )
}

export default function Profile() {
  const [params] = useSearchParams()
  const { search } = useLocation()
  const page = params.get('page') || '1'
  const entries = useData('entries/?page=' + encodeURIComponent(page))
  const teams = useData('teams/', true)
  const [selected, setSelected] = useState(null)
  const entry = entries.data?.results.find(row => row.id === selected)

  return (
    <>
      <h1>Мой кабинет</h1>
      <section>
        <h2>Мои заявки</h2>
        <Feedback query={entries} />
        {entries.data && <DataTable items={entries.data.results} empty="Вы пока не подавали заявок."
          headers={['Соревнование', 'Команда', 'Статус', 'История']}
          cells={row => [
            <Link to={'/events/' + row.event_id} state={{ from: '/profile' + search }}>{row.event}</Link>,
            row.team || 'Личный зачёт',
            statuses[row.status],
            <button className="text-link" onClick={() => setSelected(entry === row ? null : row.id)}>
              {entry === row ? 'Скрыть' : 'Показать'}
            </button>,
          ]} />}
        <Pagination data={entries.data} />
      </section>
      {entry && <History entry={entry} />}
      <section>
        <h2>Мои команды</h2>
        <Feedback query={teams} />
        {teams.data && <DataTable items={teams.data} empty="У вас пока нет команд."
          headers={['Команда', 'Капитан']} cells={team => [team.name, team.captain.username]} />}
      </section>
    </>
  )
}
