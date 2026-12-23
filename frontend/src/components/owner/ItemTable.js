/** A table in the dashboard's style. columns: { name, width, right, cell(item) }. The first column names the row. */
export default function ItemTable({ label, columns, items }) {
  return (
    <div className="overflow-x-auto rounded-md border border-line bg-white">
      <table aria-label={label} className="w-full min-w-[760px]">
        <thead>
          <tr className="border-b-2 border-ink">
            {columns.map(({ name, width, right }) => (
              <th key={name} scope="col" style={{ width }} className={`px-3.5 py-3 font-semibold ${right ? "text-right" : "text-left"}`}>
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id} className="border-b border-line align-top last:border-b-0">
              {columns.map(({ name, right, cell }, i) => {
                const Cell = i === 0 ? "th" : "td";
                return (
                  <Cell
                    key={name}
                    scope={i === 0 ? "row" : undefined}
                    className={`px-3.5 py-3 ${i === 0 ? "font-semibold" : ""} ${right ? "text-right" : "text-left"}`}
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
