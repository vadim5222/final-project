export default function DataTable({ label, columns, rows }) {
  return (
    <table className="data-table" aria-label={label} role="table">
      <thead role="rowgroup">
        <tr role="row">
          {columns.map(column => <th key={column.label} scope="col" role="columnheader">{column.label}</th>)}
        </tr>
      </thead>
      <tbody role="rowgroup">
        {rows.map(row => (
          <tr key={row.id} role="row">
            {columns.map(column => (
              <td key={column.label} data-label={column.label} role="cell">
                <span>{column.render(row)}</span>
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}
