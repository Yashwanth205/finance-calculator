import React from 'react';
import { AlertCircle } from 'lucide-react';

export function ErrorState({ message, onRetry }) {
  return (
    <div className="card callout negative" role="alert">
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', justifyContent: 'space-between', flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <AlertCircle size={18} aria-hidden="true" />
          <span>{message}</span>
        </div>
        {onRetry && (
          <button type="button" className="btn" onClick={onRetry}>
            Retry
          </button>
        )}
      </div>
    </div>
  );
}
