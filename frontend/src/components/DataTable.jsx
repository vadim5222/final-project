export default function DataTable({ headers, items, cells, empty = 'Записей пока нет.' }) {
  if (!items.length) return <p className="notice">{empty}</p>

  return (
    <table>
      <thead>
        <tr>{headers.map(name => <th key={name} scope="col">{name}</th>)}</tr>
      </thead>
      <tbody>
        {items.map(item => (
          <tr key={item.id}>
            {cells(item).map((value, index) => (
              <td key={headers[index]} data-label={headers[index]}>{value}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}
