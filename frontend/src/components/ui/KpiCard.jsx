import React from 'react';
import { Badge } from './Badge';

export function KpiCard({ label, value, deltaText, deltaTone = 'neutral', subtitle, icon: Icon }) {
  return (
    <article className="card kpi-card">
      <div className="kpi-label-row">
        <span>{label}</span>
        {Icon && <Icon size={16} aria-hidden="true" />}
      </div>
      <p className="kpi-value mono-num">{value}</p>
      <div className="kpi-meta">
        {deltaText && <Badge tone={deltaTone}>{deltaText}</Badge>}
        {subtitle && <span>{subtitle}</span>}
      </div>
    </article>
  );
}
