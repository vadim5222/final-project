import useData from '../hooks/useData'

export default function ApiStatus() {
  const { data, error, reload } = useData('health/')
  let status = 'Проверяем связь…'
  if (data) status = 'API подключён'
  if (error) status = 'API недоступен'
  return (
    <button className={'health' + (error ? ' offline' : '')} title="Проверить связь с API"
      onClick={reload} disabled={!data && !error}>{status}</button>
  )
}
