import { Link } from 'react-router-dom'

export default function Editor() {
  return (
    <section className="preview">
      <Link className="back-link" to="/management">← К управлению</Link>
      <h1>Редактор секций и групп</h1>
      <p>Здесь появятся формы создания и редактирования каталога и тренировочных групп.</p>
    </section>
  )
}
