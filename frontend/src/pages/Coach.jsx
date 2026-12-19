import Enrollments from '../components/Enrollments'

export default function Coach() {
  return (
    <section className="page-stack">
      <header className="page-heading">
        <h1>Очередь тренера</h1>
        <p>Заявки участников в ваши тренировочные группы.</p>
      </header>
      <Enrollments coach />
    </section>
  )
}
