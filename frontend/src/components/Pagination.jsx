import { useSearchParams } from 'react-router-dom'

export default function Pagination({ data }) {
  const [params, setParams] = useSearchParams()
  if (!data || (!data.next && !data.previous)) return null
  const page = Number(params.get('page')) || 1

  function go(number) {
    const next = new URLSearchParams(params)
    if (number === 1) next.delete('page')
    else next.set('page', number)
    setParams(next)
  }

  return (
    <nav className="pagination" aria-label="Страницы">
      <button disabled={!data.previous} onClick={() => go(page - 1)}>← Назад</button>
      <span>Страница {page}</span>
      <button disabled={!data.next} onClick={() => go(page + 1)}>Далее →</button>
    </nav>
  )
}
