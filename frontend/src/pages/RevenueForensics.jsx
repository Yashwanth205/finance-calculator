import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertCircle, CheckCircle2, FileWarning, TrendingDown } from 'lucide-react';
import { KpiCard } from '../components/ui/KpiCard';
import { ChartCard } from '../components/ui/ChartCard';
import { DataTable } from '../components/ui/DataTable';
import { Badge } from '../components/ui/Badge';
import { fmtCurrency, fmtCurrencyExact, fmtPct } from '../utils/format';

function bridgeBarColor(kind) {
  if (kind === 'baseline' || kind === 'total') return '#0f1b33';
  if (kind === 'positive') return '#047857';
  if (kind === 'negative') return '#b91c1c';
  return '#b45309';
}

export function RevenueForensics({ data }) {
  const { summary, price_mix_subcomponents, cancellation_detail, waterfall, leakage_by_month, regional_sep_comparison, unexplained_notes } = data;

  const chartData = waterfall.map((item) => ({
    ...item,
    base: item.range_low,
    delta_bar: item.kind === 'baseline' || item.kind === 'total' ? item.range_high : item.range_high - item.range_low,
  }));

  const leakageCols = [
    { key: 'month', label: 'Month', sortable: true, type: 'text' },
    { key: 'quarter', label: 'Quarter', sortable: true, type: 'text' },
    { key: 'list_billed', label: 'List Billed', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
    { key: 'discounts', label: 'Discounts', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
    { key: 'refunds', label: 'Refunds', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
    { key: 'payment_failures', label: 'Payment Failures', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
    { key: 'net_revenue', label: 'Net Revenue', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
    { key: 'referral_payouts', label: 'Partner Payouts', sortable: true, type: 'number', render: (v) => fmtCurrency(v) },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <header className="page-header">
        <div>
          <h1 className="page-title">Revenue Forensics</h1>
          <p className="page-subtitle">
            Exact additive bridge decomposing Q2 to Q3 Net Revenue with explicit unexplained variance reconciliation.
          </p>
        </div>
        <Badge tone={summary.reconciled ? 'positive' : 'negative'}>
          {summary.reconciled ? (
            <>
              <CheckCircle2 size={14} aria-hidden="true" /> Reconciled to Q3 Net Revenue
            </>
          ) : (
            'Reconciliation mismatch'
          )}
        </Badge>
      </header>

      <section className="kpi-grid" aria-label="Forensic Bridge Summary">
        <KpiCard
          label="Q2 -> Q3 Net Variance"
          value={fmtCurrencyExact(summary.net_change, true)}
          deltaText={fmtPct(summary.net_change_pct, true)}
          deltaTone="negative"
          subtitle={`From ${fmtCurrency(summary.q2_net_revenue)} to ${fmtCurrency(summary.q3_net_revenue)}`}
          icon={TrendingDown}
        />
        <KpiCard
          label="EU Price Lift vs Mix/Discount"
          value={fmtCurrencyExact(price_mix_subcomponents.total_price_and_mix, true)}
          deltaText={`EU +15% lift: ${fmtCurrency(price_mix_subcomponents.eu_price_hike_lift, true)}`}
          deltaTone="warning"
          subtitle={`Mix: ${fmtCurrency(price_mix_subcomponents.plan_tier_mix_shift, true)} · Disc: ${fmtCurrency(price_mix_subcomponents.discount_erosion, true)}`}
          icon={AlertCircle}
        />
        <KpiCard
          label="EU Price-Hike Cancellations"
          value={cancellation_detail.eu_price_hike_cancellations.toLocaleString()}
          deltaText={`${fmtCurrency(-cancellation_detail.eu_price_hike_lost_revenue)} lost MRR`}
          deltaTone="negative"
          subtitle={`Out of ${cancellation_detail.q3_cancelled_accounts} total Q3 cancellations`}
          icon={FileWarning}
        />
        <KpiCard
          label="Explicit Unexplained Remainder"
          value={fmtCurrencyExact(summary.unexplained_remainder, true)}
          deltaText={`${fmtPct(summary.unexplained_pct_of_q2, true)} of Q2`}
          deltaTone="neutral"
          subtitle="Never hidden inside driver buckets"
        />
      </section>

      <ChartCard
        title="Q2 -> Q3 Net Revenue Bridge (Waterfall)"
        description="Green bars indicate positive contributions; red bars indicate contraction drivers; amber marks the explicit unexplained remainder."
      >
        <div style={{ inlineSize: '100%', blockSize: 340 }}>
          <ResponsiveContainer>
            <BarChart data={chartData} margin={{ top: 14, right: 20, left: 10, bottom: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis
                dataKey="step"
                tick={{ fontSize: 11, fill: '#475569' }}
                interval={0}
                angle={-12}
                textAnchor="end"
                height={55}
              />
              <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 12, fill: '#475569' }} />
              <Tooltip
                formatter={(_, __, props) => [fmtCurrencyExact(props.payload.amount, true), props.payload.step]}
              />
              <Bar dataKey="base" stackId="wf" fill="transparent" isAnimationActive={false} />
              <Bar dataKey="delta_bar" stackId="wf" radius={[4, 4, 4, 4]}>
                {chartData.map((entry) => (
                  <Cell key={entry.step} fill={bridgeBarColor(entry.kind)} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="callout warning" style={{ marginBlockStart: '1rem' }}>
          <strong>Unexplained Remainder Note:</strong> {unexplained_notes}
        </div>
      </ChartCard>

      <div className="grid-2">
        <ChartCard
          title="September Shock: Europe vs Non-Europe"
          description="Month-over-month net revenue, refunds, and payment failure jump following the Sep 1 +15% EU hike."
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
            {regional_sep_comparison.map((row) => (
              <div key={row.region_group} className="card" style={{ padding: '0.95rem', background: '#f8fafc' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                  <strong>{row.region_group}</strong>
                  <Badge tone={row.mom_delta_pct >= 0 ? 'positive' : 'negative'}>
                    Aug -&gt; Sep: {fmtPct(row.mom_delta_pct, true)}
                  </Badge>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: '0.75rem', marginBlockStart: '0.65rem', fontSize: '0.83rem' }}>
                  <div>
                    <div style={{ color: 'var(--text-muted)' }}>Net Rev (Aug / Sep)</div>
                    <div className="mono-num">{fmtCurrency(row.aug_net_revenue)} / {fmtCurrency(row.sep_net_revenue)}</div>
                  </div>
                  <div>
                    <div style={{ color: 'var(--text-muted)' }}>Refunds (Aug / Sep)</div>
                    <div className="mono-num">{fmtCurrency(row.aug_refunds)} / {fmtCurrency(row.sep_refunds)}</div>
                  </div>
                  <div>
                    <div style={{ color: 'var(--text-muted)' }}>Failed Cards (Aug / Sep)</div>
                    <div className="mono-num">{fmtCurrency(row.aug_payment_failures)} / {fmtCurrency(row.sep_payment_failures)}</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </ChartCard>

        <ChartCard
          title="Monthly Leakage Stack"
          description="Discounts, refunds, and failed payments eroding list billing across Q2 and Q3."
        >
          <div style={{ inlineSize: '100%', blockSize: 270 }}>
            <ResponsiveContainer>
              <BarChart data={leakage_by_month} margin={{ top: 10, right: 16, left: 4, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 12, fill: '#475569' }} />
                <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 12, fill: '#475569' }} />
                <Tooltip formatter={(val) => fmtCurrency(val)} />
                <Legend />
                <Bar dataKey="discounts" stackId="leak" name="Discounts" fill="#f59e0b" />
                <Bar dataKey="refunds" stackId="leak" name="Refunds" fill="#ef4444" />
                <Bar dataKey="payment_failures" stackId="leak" name="Payment Failures" fill="#7c3aed" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      <DataTable
        caption="Monthly Billing & Leakage Ledger (USD)"
        columns={leakageCols}
        rows={leakage_by_month}
        initialSortKey="month"
        initialSortDir="ascending"
      />
    </div>
  );
}
