import { Link, useSearchParams } from 'react-router-dom'
import EventList from '../components/EventList'
import Feedback from '../components/Feedback'
import Pagination from '../components/Pagination'
import useData from '../hooks/useData'

export default function Organizer() {
  const [params] = useSearchParams()
  const page = params.get('page') || '1'
  const events = useData('events/?mine=true&ordering=-starts_at&page=' + encodeURIComponent(page))

  return (
    <>
      <div className="section-head">
        <h1>Мои старты</h1>
        <Link className="button" to="/organizer/editor">+ Создать соревнование</Link>
      </div>
      <Feedback query={events} />
      {events.data && <EventList events={events.data.results} empty="Вы ещё не создавали соревнований." />}
      <Pagination data={events.data} />
    </>
  )
}
