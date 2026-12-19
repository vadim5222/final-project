import useData from '../hooks/useData'

export default function ApiStatus() {
  const { data, error, loading, reload } = useData('health/')
  const status = error ? 'offline' : data?.status === 'ok' ? 'online' : 'checking'
  const label = { checking: 'Проверяем связь…', online: 'API подключён', offline: 'API недоступен' }
  return (
    <div className="api-check">
      <span className={`api-status ${status}`} role="status">{label[status]}</span>
      <button type="button" className="retry" disabled={loading} onClick={reload}>Проверить</button>
    </div>
  )
}
