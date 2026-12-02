import React, { useId, useMemo, useState } from 'react';
import { ArrowUp } from 'lucide-react';

const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });

export function DataTable({ caption, columns, rows, initialSortKey = null, initialSortDir = 'descending' }) {
  const captionId = useId();
  const [sortKey, setSortKey] = useState(initialSortKey);
  const [sortDir, setSortDir] = useState(initialSortDir);
  const [statusMessage, setStatusMessage] = useState('');

  const sortedRows = useMemo(() => {
    if (!sortKey) return rows;
    const col = columns.find((c) => c.key === sortKey);
    if (!col) return rows;
    const factor = sortDir === 'ascending' ? 1 : -1;
    return [...rows].sort((a, b) => {
      const av = a[sortKey];
      const bv = b[sortKey];
      if (col.type === 'number') {
        return factor * ((Number(av) || 0) - (Number(bv) || 0));
      }
      return factor * collator.compare(String(av ?? ''), String(bv ?? ''));
    });
  }, [rows, columns, sortKey, sortDir]);

  function handleSort(col) {
    const nextDir = sortKey === col.key && sortDir === 'ascending' ? 'descending' : 'ascending';
    setSortKey(col.key);
    setSortDir(nextDir);
    setStatusMessage(`Sorted by ${col.label}, ${nextDir}, ${rows.length} rows`);
  }

  return (
    <div>
      <div className="visually-hidden" role="status" aria-live="polite">
        {statusMessage}
      </div>
      <div tabIndex={0} role="region" aria-labelledby={captionId} className="table-wrapper">
        <table className="data-table">
          <caption id={captionId}>{caption}</caption>
          <thead>
            <tr>
              {columns.map((col) => {
                const isSorted = sortKey === col.key;
                const alignClass = col.type === 'number' ? 'align-right' : '';
                if (!col.sortable) {
                  return (
                    <th key={col.key} scope="col" className={alignClass}>
                      {col.label}
                    </th>
                  );
                }
                return (
                  <th
                    key={col.key}
                    scope="col"
                    className={alignClass}
                    aria-sort={isSorted ? sortDir : undefined}
                  >
                    <button
                      type="button"
                      className={`sort-header-btn ${alignClass}`}
                      onClick={() => handleSort(col)}
                    >
                      <span>{col.label}</span>
                      <ArrowUp size={13} className="sort-indicator" aria-hidden="true" />
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {sortedRows.map((row, idx) => (
              <tr key={row.id || row[columns[0].key] || idx}>
                {columns.map((col, colIdx) => {
                  const content = col.render ? col.render(row[col.key], row) : row[col.key];
                  const cellClass = col.type === 'number' ? 'align-right mono-num' : '';
                  if (colIdx === 0) {
                    return (
                      <th key={col.key} scope="row">
                        {content}
                      </th>
                    );
                  }
                  return (
                    <td key={col.key} className={cellClass}>
                      {content}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
