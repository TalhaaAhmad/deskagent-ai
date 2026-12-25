const HIDE = { sm: "hidden sm:table-cell", md: "hidden md:table-cell" };

/**
 * A list in the dashboard's style. columns: { name, width, right, quiet, from, cell(item) }.
 * The first column names the row. quiet: the column's name is only read aloud.
 * from: sm or md, the screen from which the column is shown. On a smaller one, put its facts in the first column.
 * current is the id of the row that is open beside the list.
 */
export default function ItemTable({ label, columns, items, current }) {
  return (
    <div className="relative overflow-x-auto">
      <table aria-label={label} className="w-full">
        <thead>
          <tr className="border-b border-line">
            {columns.map(({ name, width, right, quiet, from }) => (
              <th
                key={name}
                scope="col"
                style={{ width }}
                className={`px-3 py-2.5 text-sm font-normal text-grey first:pl-0 last:pr-0 md:first:pl-3 md:last:pr-3 ${right ? "text-right" : "text-left"} ${HIDE[from] ?? ""}`}
              >
                {quiet ? <span className="sr-only">{name}</span> : name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id} className={`border-b border-line ${item.id === current ? "bg-picked" : ""}`}>
              {columns.map(({ name, right, from, cell }, i) => {
                const Cell = i === 0 ? "th" : "td";
                return (
                  <Cell
                    key={name}
                    scope={i === 0 ? "row" : undefined}
                    className={`px-3 py-[13px] font-normal tabular-nums first:pl-0 last:pr-0 md:first:pl-3 md:last:pr-3 ${right ? "text-right" : "text-left"} ${HIDE[from] ?? ""}`}
                  >
                    {cell(item)}
                  </Cell>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
