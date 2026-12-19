import { Link } from 'react-router-dom'

export default function Section() {
  return (
    <section className="preview">
      <Link className="back-link" to="/sections">← К каталогу</Link>
      <h1>Карточка секции</h1>
      <p>Здесь появятся тренировочные группы, расписание, площадки и условия записи.</p>
    </section>
  )
}
