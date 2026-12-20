import { Link } from 'react-router-dom'
import Enrollments from '../components/Enrollments'

export default function Coach() {
  return (
    <section className="page-stack">
      <header className="page-heading">
        <h1>Очередь тренера</h1>
        <p>Заявки участников в ваши тренировочные группы.</p>
      </header>
      <nav className="form-actions" aria-label="Инструменты тренера">
        <Link className="button button-outline" to="/coach/training">Тренировки и посещаемость</Link>
        <Link className="button button-outline" to="/coach/reports">Статистика и Excel</Link>
      </nav>
      <Enrollments coach />
    </section>
  )
}
