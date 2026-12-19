import { Link } from 'react-router-dom'

export default function Admin() {
  return (
    <section className="preview">
      <h1>Управление секциями</h1>
      <p>Здесь администратор будет управлять секциями, группами и расписанием.</p>
      <Link to="/management/editor">Открыть черновик редактора</Link>
    </section>
  )
}
