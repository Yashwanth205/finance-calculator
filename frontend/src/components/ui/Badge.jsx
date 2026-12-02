import React from 'react';

export function Badge({ tone = 'neutral', children }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

export function recommendationTone(action) {
  if (action === 'KEEP') return 'positive';
  if (action === 'STOP') return 'negative';
  if (action === 'CHANGE') return 'warning';
  return 'neutral';
}
