import { Link } from 'react-router-dom'

export function Loading({ children = 'Загружаем данные…' }) {
  return <p className="loading" role="status">{children}</p>
}

export function Empty({ title = 'Пока ничего нет', children }) {
  return <div className="empty"><h2>{title}</h2>{children}</div>
}

export function Problem({ error, onRetry, busy = false }) {
  const status = error?.status
  const title = {
    401: 'Требуется вход',
    403: 'Доступ закрыт',
    404: 'Страница не найдена',
  }[status] || 'Не удалось загрузить данные'

  return (
    <div className="problem" role="alert">
      <h2>{title}</h2>
      {error?.message && <p>{error.message}</p>}
      {status === 401 && <Link to="/auth">Войти в систему</Link>}
      {onRetry && ![401, 403, 404].includes(status) &&
        <button className="button button-outline" disabled={busy} onClick={onRetry}>
          {busy ? 'Проверяем…' : 'Повторить'}
        </button>}
    </div>
  )
}

export function Resource({ resource, children, pending }) {
  const { data, error, loading, reload } = resource
  return (
    <>
      {error && <Problem error={error} onRetry={reload} busy={loading} />}
      {data !== null ? children(data) : loading && !error && <Loading>{pending}</Loading>}
    </>
  )
}
