import { useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import DataTable from '../components/DataTable'
import Feedback from '../components/Feedback'
import Pagination from '../components/Pagination'
import useData from '../hooks/useData'
import { statuses } from '../labels'
import History from '../components/History'
import { NameForm } from '../components/Forms'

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
          headers={['Соревнование', 'Команда', 'Статус', 'История', 'Билет']}
          cells={row => [
            <Link to={'/events/' + row.event_id} state={{ from: '/profile' + search }}>{row.event}</Link>,
            row.team || 'Личный зачёт',
            statuses[row.status],
            <button className="text-link" onClick={() => setSelected(entry === row ? null : row.id)}>
              {entry === row ? 'Скрыть' : 'Показать'}
            </button>,
            row.checked_in_at ? 'На месте' : row.status === 'approved' && row.event_status === 'published'
              ? <Link to={'/events/' + row.event_id + '#ticket'} state={{ from: '/profile' + search }}>QR-билет</Link> : '—',
          ]} />}
        <Pagination data={entries.data} />
      </section>
      {entry && <History entry={entry} />}
      <section>
        <div className="section-head">
          <h2>Мои команды</h2>
          <NameForm label="Создать команду" path="teams/" onSave={teams.reload} />
        </div>
        <Feedback query={teams} />
        {teams.data && <DataTable items={teams.data} empty="У вас пока нет команд."
          headers={['Команда', 'Капитан']} cells={team => [team.name, team.captain.username]} />}
      </section>
    </>
  )
}
