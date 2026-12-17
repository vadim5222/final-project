import { useSearchParams } from 'react-router-dom'
import DataTable from '../components/DataTable'
import Feedback from '../components/Feedback'
import Pagination from '../components/Pagination'
import useData from '../hooks/useData'
import { roles } from '../labels'

export default function Admin() {
  const [params] = useSearchParams()
  const page = params.get('page') || '1'
  const stats = useData('stats/')
  const users = useData('users/?page=' + encodeURIComponent(page))
  const venues = useData('venues/', true)
  const sports = useData('sports/', true)

  return (
    <>
      <h1>Управление</h1>
      <Feedback query={stats} />
      {stats.data && <dl className="totals">
        <div><dt>Пользователи</dt><dd>{stats.data.users}</dd></div>
        <div><dt>Соревнования</dt><dd>{stats.data.events.total}</dd></div>
        <div><dt>Заявки</dt><dd>{stats.data.entries.total}</dd></div>
        <div><dt>Команды</dt><dd>{stats.data.teams}</dd></div>
      </dl>}
      <section>
        <h2>Пользователи</h2>
        <Feedback query={users} />
        {users.data && <DataTable items={users.data.results} headers={['Логин', 'Роль']}
          cells={u => [u.username, roles[u.role]]} />}
        <Pagination data={users.data} />
      </section>
      <section>
        <h2>Площадки</h2>
        <Feedback query={venues} />
        {venues.data && <DataTable items={venues.data} headers={['Название', 'Адрес']}
          cells={venue => [venue.name, venue.address]} />}
      </section>
      <section>
        <h2>Виды спорта</h2>
        <Feedback query={sports} />
        {sports.data && <p>{sports.data.map(s => s.name).join(' · ') || 'Справочник пуст.'}</p>}
      </section>
    </>
  )
}
