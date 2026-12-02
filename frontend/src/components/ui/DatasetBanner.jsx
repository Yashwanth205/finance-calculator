import React from 'react';
import { AlertTriangle, Database, RefreshCw, Upload } from 'lucide-react';
import { Badge } from './Badge';

export function DatasetBanner({ dataset, canManageDatasets, onOpenImport, onResetSynthetic, resetting }) {
  if (!dataset) return null;
  const isSynthetic = Boolean(dataset.is_synthetic);

  return (
    <div className={`dataset-banner ${isSynthetic ? '' : 'uploaded'}`} role="region" aria-label="Active dataset notice">
      <div className="dataset-banner-info">
        {isSynthetic ? (
          <AlertTriangle size={18} aria-hidden="true" />
        ) : (
          <Database size={18} aria-hidden="true" />
        )}
        <div>
          <strong>{isSynthetic ? 'SYNTHETIC DEMONSTRATION DATA' : 'IMPORTED DATASET'}:</strong>{' '}
          <span>{dataset.name}</span>{' '}
          <Badge tone={isSynthetic ? 'warning' : 'info'}>
            {dataset.row_counts?.workspaces?.toLocaleString() ?? 0} workspaces ·{' '}
            {dataset.row_counts?.invoices?.toLocaleString() ?? 0} invoices
          </Badge>
        </div>
      </div>
      {canManageDatasets && (
        <div className="dataset-banner-actions">
          <button type="button" className="btn" onClick={onOpenImport}>
            <Upload size={14} aria-hidden="true" />
            Import CSV / Parquet
          </button>
          {!isSynthetic && (
            <button type="button" className="btn" onClick={onResetSynthetic} disabled={resetting}>
              <RefreshCw size={14} aria-hidden="true" />
              {resetting ? 'Restoring…' : 'Restore Synthetic Demo'}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
