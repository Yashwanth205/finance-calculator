import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { DollarSign, TrendingDown, TrendingUp, UserCheck, UserPlus, Wallet } from 'lucide-react';
import { KpiCard } from '../components/ui/KpiCard';
import { ChartCard } from '../components/ui/ChartCard';
import { DataTable } from '../components/ui/DataTable';
import { Badge } from '../components/ui/Badge';
import { fmtCurrency, fmtPct, fmtPp } from '../utils/format';

export function ExecutiveDashboard({ data }) {
  const { kpis, quarterly_comparison, monthly_series } = data;

  const monthlyColumns = [
    { key: 'month', label: 'Month', sortable: true, type: 'text' },
    { key: 'quarter', label: 'Quarter', sortable: true, type: 'text' },
    { key: 'net_revenue', label: 'Net Revenue', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
    { key: 'signups', label: 'Sign-ups', sortable: true, type: 'number', render: (v) => v.toLocaleString() },
    { key: 'retention_30d_pct', label: '30d Retention', sortable: true, type: 'number', render: (v) => fmtPct(v) },
    { key: 'paid_conversion_pct', label: 'Paid Conv.', sortable: true, type: 'number', render: (v) => fmtPct(v) },
    { key: 'referral_payouts', label: 'Partner Payouts', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
    {
      key: 'milestone',
      label: 'Initiative Milestone',
      sortable: false,
      type: 'text',
      render: (v) => (v ? <Badge tone="info">{v}</Badge> : '—'),
    },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <header className="page-header">
        <div>
          <h1 className="page-title">Executive Dashboard</h1>
          <p className="page-subtitle">
            Q2 vs Q3 2025 performance overview reconciling top-of-funnel growth against net revenue contraction.
          </p>
        </div>
      </header>

      <section className="kpi-grid" aria-label="Key Performance Indicators">
        <KpiCard
          label="Q3 Net Revenue"
          value={fmtCurrency(kpis.net_revenue.q3)}
          deltaText={`${fmtPct(kpis.net_revenue.delta_pct, true)} vs Q2`}
          deltaTone={kpis.net_revenue.delta_pct >= 0 ? 'positive' : 'negative'}
          subtitle={`Q2: ${fmtCurrency(kpis.net_revenue.q2)}`}
          icon={kpis.net_revenue.delta_pct >= 0 ? TrendingUp : TrendingDown}
        />
        <KpiCard
          label="Q3 Sign-ups"
          value={kpis.signups.q3.toLocaleString()}
          deltaText={`${fmtPct(kpis.signups.delta_pct, true)} vs Q2`}
          deltaTone={kpis.signups.delta_pct >= 0 ? 'positive' : 'negative'}
          subtitle={`Q2: ${kpis.signups.q2.toLocaleString()}`}
          icon={UserPlus}
        />
        <KpiCard
          label="30-Day Retention"
          value={fmtPct(kpis.retention_30d_pct.q3)}
          deltaText={`${fmtPp(kpis.retention_30d_pct.delta_pp)} vs Q2`}
          deltaTone={kpis.retention_30d_pct.delta_pp >= 0 ? 'positive' : 'negative'}
          subtitle={`Q2: ${fmtPct(kpis.retention_30d_pct.q2)}`}
          icon={UserCheck}
        />
        <KpiCard
          label="Paid Conversion Rate"
          value={fmtPct(kpis.paid_conversion_pct.q3)}
          deltaText={`${fmtPp(kpis.paid_conversion_pct.delta_pp)} vs Q2`}
          deltaTone={kpis.paid_conversion_pct.delta_pp >= 0 ? 'positive' : 'negative'}
          subtitle={`Q2: ${fmtPct(kpis.paid_conversion_pct.q2)}`}
          icon={DollarSign}
        />
        <KpiCard
          label="Net Contribution (Post-Bounty)"
          value={fmtCurrency(kpis.net_contribution.q3)}
          deltaText={`${fmtPct(kpis.net_contribution.delta_pct, true)} vs Q2`}
          deltaTone={kpis.net_contribution.delta_pct >= 0 ? 'positive' : 'negative'}
          subtitle={`Q3 payouts: ${fmtCurrency(kpis.net_contribution.payouts_q3)}`}
          icon={Wallet}
        />
      </section>

      <div className="grid-2">
        <ChartCard
          title="Monthly Net Revenue vs Gross Billed"
          description="Tracks gross invoicing vs realized net revenue after discounts, refunds, and failed payments."
        >
          <div style={{ inlineSize: '100%', blockSize: 300 }}>
            <ResponsiveContainer>
              <ComposedChart data={monthly_series} margin={{ top: 10, right: 16, left: 4, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 12, fill: '#475569' }} />
                <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 12, fill: '#475569' }} />
                <Tooltip formatter={(val) => fmtCurrency(val)} />
                <Legend />
                <Bar dataKey="gross_billed" name="Gross Billed" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="net_revenue" name="Net Revenue" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                <Line type="monotone" dataKey="net_contribution" name="Net Contribution" stroke="#047857" strokeWidth={2.5} dot={{ r: 4 }} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard
          title="Sign-up Volume & 30-Day Retention Trend"
          description="Demonstrates top-of-funnel expansion and retention lift alongside paid conversion dilution."
        >
          <div style={{ inlineSize: '100%', blockSize: 300 }}>
            <ResponsiveContainer>
              <ComposedChart data={monthly_series} margin={{ top: 10, right: 16, left: 4, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 12, fill: '#475569' }} />
                <YAxis yAxisId="left" tick={{ fontSize: 12, fill: '#475569' }} />
                <YAxis yAxisId="right" orientation="right" unit="%" domain={[0, 70]} tick={{ fontSize: 12, fill: '#475569' }} />
                <Tooltip />
                <Legend />
                <Bar yAxisId="left" dataKey="signups" name="Sign-ups" fill="#cbd5e1" radius={[4, 4, 0, 0]} />
                <Line yAxisId="right" type="monotone" dataKey="retention_30d_pct" name="30d Retention (%)" stroke="#047857" strokeWidth={2.5} dot={{ r: 4 }} />
                <Line yAxisId="right" type="monotone" dataKey="paid_conversion_pct" name="Paid Conversion (%)" stroke="#b45309" strokeWidth={2} strokeDasharray="4 4" dot={{ r: 3 }} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      <ChartCard
        title="Q2 vs Q3 Quarterly Financial Comparison"
        description="Side-by-side quarterly totals including gross billed, net revenue, and partner referral payouts."
      >
        <div style={{ inlineSize: '100%', blockSize: 260 }}>
          <ResponsiveContainer>
            <BarChart data={quarterly_comparison} margin={{ top: 10, right: 20, left: 8, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="quarter" tick={{ fontSize: 12, fill: '#475569' }} />
              <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 12, fill: '#475569' }} />
              <Tooltip formatter={(val) => fmtCurrency(val)} />
              <Legend />
              <Bar dataKey="gross_billed" name="Gross Billed" fill="#94a3b8" radius={[4, 4, 0, 0]} />
              <Bar dataKey="net_revenue" name="Net Revenue" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
              <Bar dataKey="net_contribution" name="Net Contribution" fill="#047857" radius={[4, 4, 0, 0]} />
              <Bar dataKey="referral_payouts" name="Referral Payouts" fill="#b91c1c" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </ChartCard>

      <DataTable
        caption="Monthly Performance & Initiative Timeline (Apr – Sep 2025)"
        columns={monthlyColumns}
        rows={monthly_series}
        initialSortKey="month"
        initialSortDir="ascending"
      />
    </div>
  );
}
