/**
 * A table in the dashboard's style. columns: { name, width, right, quiet, cell(item) }. The first column names the row.
 * quiet: the column's name is only read aloud.
 * current is the id of the row that is open beside the table.
 */
export default function ItemTable({ label, columns, items, current }) {
  return (
    <div className="relative overflow-x-auto rounded-[18px] border border-line bg-white">
      <table aria-label={label} className="w-full min-w-[620px]">
        <thead>
          <tr className="border-b border-line">
            {columns.map(({ name, width, right, quiet }) => (
              <th
                key={name}
                scope="col"
                style={{ width }}
                className={`px-3.5 py-[13px] text-[15px] font-semibold text-grey ${right ? "text-right" : "text-left"}`}
              >
                {quiet ? <span className="sr-only">{name}</span> : name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr
              key={item.id}
              className={`border-b border-line last:border-b-0 ${item.id === current ? "bg-picked" : ""}`}
            >
              {columns.map(({ name, right, cell }, i) => {
                const Cell = i === 0 ? "th" : "td";
                return (
                  <Cell
                    key={name}
                    scope={i === 0 ? "row" : undefined}
                    className={`px-3.5 py-[11px] font-normal ${right ? "text-right" : "text-left"}`}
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
