import { Link } from 'react-router-dom'
import EventList from '../components/EventList'
import Feedback from '../components/Feedback'
import useData from '../hooks/useData'

export default function Home() {
  const events = useData('events/?upcoming=true')

  return (
    <>
      <section className="hero">
        <img src="/sprinter.png" alt="" width="1536" height="1024" />
        <div>
          <p className="eyebrow">Календарь соревнований</p>
          <h1>Найди свой<br />старт<span>.</span></h1>
          <Link className="button" to="/events">Все соревнования <span aria-hidden="true">→</span></Link>
        </div>
      </section>
      <section>
        <div className="section-head">
          <h2>Ближайшие старты</h2>
          <div className="links">
            <Link to="/events?format=individual">Личные ↗</Link>
            <Link to="/events?format=team">Командные ↗</Link>
          </div>
        </div>
        <Feedback query={events} />
        {events.data && <EventList events={events.data.results.slice(0, 3)} empty="Ближайших стартов пока нет." />}
      </section>
    </>
  )
}
