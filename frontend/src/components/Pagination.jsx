export default function Pagination({ data, page, onChange, label = 'Страницы списка' }) {
  if (!data.previous && !data.next) return null
  return (
    <nav className="pagination" aria-label={label}>
      <button type="button" className="button button-outline" disabled={!data.previous}
        onClick={() => onChange(page - 1)}>← Назад</button>
      <span>Страница {page}</span>
      <button type="button" className="button button-outline" disabled={!data.next}
        onClick={() => onChange(page + 1)}>Дальше →</button>
    </nav>
  )
}
