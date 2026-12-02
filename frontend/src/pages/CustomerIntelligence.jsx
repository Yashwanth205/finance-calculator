import React, { useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ChartCard } from '../components/ui/ChartCard';
import { DataTable } from '../components/ui/DataTable';
import { Badge } from '../components/ui/Badge';
import { fmtCurrency, fmtPct } from '../utils/format';

export function CustomerIntelligence({ data }) {
  const [segmentTab, setSegmentTab] = useState('countries');
  const { by_country, by_plan, by_channel, cancellation_reasons } = data;

  const countryCols = [
    { key: 'country', label: 'Country', sortable: true, type: 'text' },
    { key: 'region', label: 'Region', sortable: true, type: 'text' },
    { key: 'signups_q2', label: 'Q2 Sign-ups', sortable: true, type: 'number', render: (v) => v.toLocaleString() },
    { key: 'signups_q3', label: 'Q3 Sign-ups', sortable: true, type: 'number', render: (v) => v.toLocaleString() },
    { key: 'retention_30d_q3_pct', label: 'Q3 30d Ret.', sortable: true, type: 'number', render: (v) => fmtPct(v) },
    { key: 'net_revenue_q2', label: 'Q2 Net Rev', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
    { key: 'net_revenue_q3', label: 'Q3 Net Rev', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
    {
      key: 'revenue_delta_pct',
      label: 'Rev Delta',
      sortable: true,
      type: 'number',
      render: (v) => <Badge tone={v >= 0 ? 'positive' : 'negative'}>{fmtPct(v, true)}</Badge>,
    },
    { key: 'cancellation_rate_pct', label: 'Cancel Rate', sortable: true, type: 'number', render: (v) => fmtPct(v) },
  ];

  const planCols = [
    { key: 'plan_tier', label: 'Plan Tier', sortable: true, type: 'text' },
    { key: 'workspaces_q2', label: 'Q2 Workspaces', sortable: true, type: 'number', render: (v) => v.toLocaleString() },
    { key: 'workspaces_q3', label: 'Q3 Workspaces', sortable: true, type: 'number', render: (v) => v.toLocaleString() },
    { key: 'net_revenue_q2', label: 'Q2 Net Rev', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
    { key: 'net_revenue_q3', label: 'Q3 Net Rev', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
    {
      key: 'revenue_delta_pct',
      label: 'Rev Delta',
      sortable: true,
      type: 'number',
      render: (v) => <Badge tone={v >= 0 ? 'positive' : 'negative'}>{fmtPct(v, true)}</Badge>,
    },
    { key: 'cancellation_rate_pct', label: 'Cancel Rate', sortable: true, type: 'number', render: (v) => fmtPct(v) },
    { key: 'q3_arpa', label: 'Q3 ARPA', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
  ];

  const channelCols = [
    { key: 'channel', label: 'Acquisition Channel', sortable: true, type: 'text' },
    { key: 'workspaces', label: 'Workspaces', sortable: true, type: 'number', render: (v) => v.toLocaleString() },
    { key: 'retention_30d_pct', label: '30d Retention', sortable: true, type: 'number', render: (v) => fmtPct(v) },
    { key: 'paid_conversion_pct', label: 'Paid Conv.', sortable: true, type: 'number', render: (v) => fmtPct(v) },
    { key: 'net_revenue', label: 'Net Revenue', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
    { key: 'payout_cost', label: 'Partner Payouts', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
    {
      key: 'net_contribution',
      label: 'Net Contribution',
      sortable: true,
      type: 'number',
      render: (v) => <Badge tone={v >= 0 ? 'positive' : 'negative'}>{fmtCurrency(v, true)}</Badge>,
    },
    { key: 'revenue_per_signup', label: 'Rev / Signup', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
  ];

  const cancelCols = [
    { key: 'reason', label: 'Cancellation Reason', sortable: true, type: 'text' },
    { key: 'q2_count', label: 'Q2 Count', sortable: true, type: 'number', render: (v) => v.toLocaleString() },
    { key: 'q3_count', label: 'Q3 Count', sortable: true, type: 'number', render: (v) => v.toLocaleString() },
    { key: 'europe_share_pct', label: 'Europe Share', sortable: true, type: 'number', render: (v) => fmtPct(v) },
    { key: 'total', label: 'Total', sortable: true, type: 'number', render: (v) => v.toLocaleString() },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <header className="page-header">
        <div>
          <h1 className="page-title">Customer Intelligence</h1>
          <p className="page-subtitle">
            Country, subscription plan, acquisition channel, and cancellation driver segmentation.
          </p>
        </div>
        <div className="subtabs" role="group" aria-label="Customer segment views">
          <button type="button" className="subtab-btn" aria-pressed={segmentTab === 'countries'} onClick={() => setSegmentTab('countries')}>
            By Country
          </button>
          <button type="button" className="subtab-btn" aria-pressed={segmentTab === 'plans'} onClick={() => setSegmentTab('plans')}>
            By Plan Tier
          </button>
          <button type="button" className="subtab-btn" aria-pressed={segmentTab === 'channels'} onClick={() => setSegmentTab('channels')}>
            By Channel
          </button>
          <button type="button" className="subtab-btn" aria-pressed={segmentTab === 'cancellations'} onClick={() => setSegmentTab('cancellations')}>
            Cancellations
          </button>
        </div>
      </header>

      {segmentTab === 'countries' && (
        <>
          <ChartCard title="Q2 vs Q3 Net Revenue by Country" description="Highlights European market contraction versus resilient North America / APAC cohorts.">
            <div style={{ inlineSize: '100%', blockSize: 300 }}>
              <ResponsiveContainer>
                <BarChart data={by_country}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="country" tick={{ fontSize: 12, fill: '#475569' }} />
                  <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 12, fill: '#475569' }} />
                  <Tooltip formatter={(val) => fmtCurrency(val)} />
                  <Legend />
                  <Bar dataKey="net_revenue_q2" name="Q2 Net Revenue" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="net_revenue_q3" name="Q3 Net Revenue" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
          <DataTable caption="Country Performance & Churn Breakdown" columns={countryCols} rows={by_country} initialSortKey="net_revenue_q3" />
        </>
      )}

      {segmentTab === 'plans' && (
        <>
          <ChartCard title="Q2 vs Q3 Net Revenue by Subscription Plan" description="Shows Starter mix shift versus Business tier contraction.">
            <div style={{ inlineSize: '100%', blockSize: 280 }}>
              <ResponsiveContainer>
                <BarChart data={by_plan}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="plan_tier" tick={{ fontSize: 12, fill: '#475569' }} />
                  <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 12, fill: '#475569' }} />
                  <Tooltip formatter={(val) => fmtCurrency(val)} />
                  <Legend />
                  <Bar dataKey="net_revenue_q2" name="Q2 Net Revenue" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="net_revenue_q3" name="Q3 Net Revenue" fill="#0f1b33" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
          <DataTable caption="Subscription Plan Metrics" columns={planCols} rows={by_plan} initialSortKey="net_revenue_q3" />
        </>
      )}

      {segmentTab === 'channels' && (
        <>
          <ChartCard title="Acquisition Channel Net Contribution vs Payout Cost" description="Compares paid conversion and unit contribution across organic, paid search, outbound, and partner referral.">
            <div style={{ inlineSize: '100%', blockSize: 280 }}>
              <ResponsiveContainer>
                <BarChart data={by_channel}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="channel" tick={{ fontSize: 12, fill: '#475569' }} />
                  <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 12, fill: '#475569' }} />
                  <Tooltip formatter={(val) => fmtCurrency(val)} />
                  <Legend />
                  <Bar dataKey="net_revenue" name="Net Revenue" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="payout_cost" name="Partner Payouts" fill="#b91c1c" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="net_contribution" name="Net Contribution" fill="#047857" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
          <DataTable caption="Customer Segment Unit Economics by Channel" columns={channelCols} rows={by_channel} initialSortKey="net_contribution" />
        </>
      )}

      {segmentTab === 'cancellations' && (
        <>
          <ChartCard title="Cancellation Drivers: Q2 vs Q3" description="Shows the Q3 surge in price-increase cancellations concentrated in European markets.">
            <div style={{ inlineSize: '100%', blockSize: 280 }}>
              <ResponsiveContainer>
                <BarChart data={cancellation_reasons}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="reason" tick={{ fontSize: 12, fill: '#475569' }} />
                  <YAxis tick={{ fontSize: 12, fill: '#475569' }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="q2_count" name="Q2 Cancellations" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="q3_count" name="Q3 Cancellations" fill="#b91c1c" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
          <DataTable caption="Recorded Cancellation Reasons" columns={cancelCols} rows={cancellation_reasons} initialSortKey="total" />
        </>
      )}
    </div>
  );
}
