import { Link } from 'react-router-dom'
import Enrollments from '../components/Enrollments'

export default function Profile() {
  return (
    <section className="page-stack">
      <header className="page-heading heading-with-action">
        <div><h1>Мои записи</h1><p>Заявки в тренировочные группы и решения тренеров.</p></div>
        <Link className="button button-outline" to="/sections">К каталогу</Link>
      </header>
      <Enrollments />
    </section>
  )
}
