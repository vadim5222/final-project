import { Link } from 'react-router-dom'

export function Problem({ status, message, retry }) {
  const titles = { 401: 'Нужен вход', 403: 'Доступ закрыт', 404: 'Страница не найдена' }
  return (
    <section className="notice" role="alert">
      <h2>{status && status + ' · '}{titles[status] || 'Не удалось загрузить данные'}</h2>
      <p>{message}</p>
      {retry && <button className="text-link" onClick={retry}>Повторить</button>}
      {status === 401 && <Link to="/auth">Войти</Link>}
      {(status === 403 || status === 404) && <Link to="/events">К соревнованиям →</Link>}
    </section>
  )
}

export default function Feedback({ query }) {
  if (query.error) {
    const { status, message } = query.error
    const retry = !status || status >= 500 ? query.reload : null
    return <Problem status={status} message={message} retry={retry} />
  }
  if (!query.data) return <p className="notice" role="status">Загрузка…</p>
  return null
}

export function FormError({ error }) {
  if (!error) return null
  const fields = Object.values(error.fields || {}).flat()
  return <p className="error" role="alert">{fields.length ? fields.join(' ') : error.message}</p>
}
