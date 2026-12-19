import { Link } from 'react-router-dom'

export default function Catalog() {
  return (
    <section className="preview">
      <h1>Спортивные секции</h1>
      <p>Каталог и фильтры по виду спорта и уровню подготовки появятся после подключения данных.</p>
      <Link to="/sections/1">Открыть черновик карточки секции</Link>
    </section>
  )
}
