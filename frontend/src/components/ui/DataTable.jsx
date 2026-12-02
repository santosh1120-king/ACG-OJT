import { cn } from '../../lib/cn';

/**
 * A responsive table. `columns` are { key, header, render(row), className, hideBelow: 'sm'|'md'|'lg' }.
 * Rows with `onRowClick` are keyboard accessible. Wide tables scroll inside the card instead of the page.
 */
export default function DataTable({ columns, rows, rowKey = (row) => row.id, onRowClick, empty, caption, className }) {
  if (!rows.length && empty) return empty;
  const hide = { sm: 'hidden sm:table-cell', md: 'hidden md:table-cell', lg: 'hidden lg:table-cell' };
  return (
    <div className={cn('overflow-x-auto', className)}>
      <table className="w-full min-w-[32rem] border-collapse text-left text-secondary">
        {caption ? <caption className="sr-only">{caption}</caption> : null}
        <thead>
          <tr className="border-b border-line">
            {columns.map((column) => (
              <th key={column.key} scope="col" className={cn('whitespace-nowrap px-4 py-2.5 text-label uppercase text-ink-3', column.hideBelow && hide[column.hideBelow], column.className)}>
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((row) => (
            <tr
              key={rowKey(row)}
              tabIndex={onRowClick ? 0 : undefined}
              onClick={onRowClick ? () => onRowClick(row) : undefined}
              onKeyDown={onRowClick ? (event) => { if (event.key === 'Enter') onRowClick(row); } : undefined}
              className={cn(onRowClick && 'cursor-pointer transition-colors hover:bg-sunken/70 focus-visible:bg-sunken/70')}
            >
              {columns.map((column) => (
                <td key={column.key} className={cn('px-4 py-3 align-middle text-ink', column.hideBelow && hide[column.hideBelow], column.className)}>
                  {column.render ? column.render(row) : row[column.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
