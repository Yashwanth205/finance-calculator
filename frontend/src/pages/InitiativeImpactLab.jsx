import React from 'react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { CheckCircle2, FlaskConical, ShieldAlert } from 'lucide-react';
import { Badge, recommendationTone } from '../components/ui/Badge';
import { ChartCard } from '../components/ui/ChartCard';
import { fmtCurrency, fmtPct, fmtPp } from '../utils/format';

function pValueLabel(p) {
  if (p < 0.0001) return 'p < 0.0001';
  return `p = ${p.toFixed(4)}`;
}

export function InitiativeImpactLab({ data }) {
  const { initiatives } = data;
  const onboarding = initiatives.find((i) => i.initiative_key === 'onboarding_flow');
  const euPrice = initiatives.find((i) => i.initiative_key === 'eu_price_increase');
  const referral = initiatives.find((i) => i.initiative_key === 'partner_referral');

  const onboardingChartData = onboarding
    ? [
        {
          metric: '30d Retention (%)',
          Control: onboarding.experiment_metrics.retention_30d.control_pct,
          Treatment: onboarding.experiment_metrics.retention_30d.treatment_pct,
        },
        {
          metric: 'Paid Conversion (%)',
          Control: onboarding.experiment_metrics.paid_conversion.control_pct,
          Treatment: onboarding.experiment_metrics.paid_conversion.treatment_pct,
        },
      ]
    : [];

  const euDidChartData = euPrice
    ? [
        {
          period: 'Pre (Jul–Aug)',
          Europe: euPrice.did_metrics.monthly_cancellation_rate.eu_pre_pct,
          'Non-Europe': euPrice.did_metrics.monthly_cancellation_rate.non_eu_pre_pct,
        },
        {
          period: 'Post (Sep)',
          Europe: euPrice.did_metrics.monthly_cancellation_rate.eu_post_pct,
          'Non-Europe': euPrice.did_metrics.monthly_cancellation_rate.non_eu_post_pct,
        },
      ]
    : [];

  const referralChartData = referral
    ? [
        {
          metric: 'Paid Conv. (%)',
          'Non-Referred': referral.comparison_metrics.paid_conversion.non_referred_pct,
          Referred: referral.comparison_metrics.paid_conversion.referred_pct,
        },
        {
          metric: '30d Retention (%)',
          'Non-Referred': referral.comparison_metrics.retention_30d.non_referred_pct,
          Referred: referral.comparison_metrics.retention_30d.referred_pct,
        },
      ]
    : [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <header className="page-header">
        <div>
          <h1 className="page-title">Initiative Impact Lab</h1>
          <p className="page-subtitle">
            Statistical causal evaluation, uncertainty bounds, and computed Keep / Change / Stop verdicts.
          </p>
        </div>
      </header>

      {/* Summary Verdict Cards */}
      <div className="grid-3">
        {initiatives.map((item) => (
          <article key={item.initiative_key} className="card" style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
              <span style={{ fontSize: '0.78rem', fontWeight: 600, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                Computed Verdict
              </span>
              <Badge tone={recommendationTone(item.recommendation)}>{item.recommendation}</Badge>
            </div>
            <h2 className="card-title">{item.name}</h2>
            <p style={{ margin: 0, fontSize: '0.86rem', color: 'var(--text-secondary)' }}>{item.headline}</p>
            <p style={{ margin: 0, fontSize: '0.78rem', color: 'var(--text-muted)' }}>{item.launch_context}</p>
          </article>
        ))}
      </div>

      {/* 1. Onboarding Experiment */}
      {onboarding && (
        <ChartCard
          title="1. New Onboarding Flow — Randomized Controlled Experiment (UK & CA)"
          description={onboarding.statistical_method}
          actions={<Badge tone={recommendationTone(onboarding.recommendation)}>{onboarding.recommendation}</Badge>}
        >
          <div className="grid-2">
            <div style={{ inlineSize: '100%', blockSize: 250 }}>
              <ResponsiveContainer>
                <BarChart data={onboardingChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="metric" tick={{ fontSize: 12, fill: '#475569' }} />
                  <YAxis unit="%" tick={{ fontSize: 12, fill: '#475569' }} />
                  <Tooltip formatter={(v) => fmtPct(v)} />
                  <Legend />
                  <Bar dataKey="Control" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Treatment" fill="#047857" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', fontSize: '0.86rem' }}>
              <div className="card" style={{ padding: '0.85rem', background: '#f8fafc' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <strong>30-Day Retention Lift (RCT)</strong>
                  <Badge tone={onboarding.experiment_metrics.retention_30d.statistically_significant ? 'positive' : 'neutral'}>
                    {pValueLabel(onboarding.experiment_metrics.retention_30d.p_value)}
                  </Badge>
                </div>
                <div className="mono-num" style={{ marginBlockStart: '0.35rem' }}>
                  {fmtPct(onboarding.experiment_metrics.retention_30d.control_pct)} -&gt;{' '}
                  {fmtPct(onboarding.experiment_metrics.retention_30d.treatment_pct)} (
                  {fmtPp(onboarding.experiment_metrics.retention_30d.lift_pp)}, 95% CI [
                  {onboarding.experiment_metrics.retention_30d.lift_ci_pp[0]}, {onboarding.experiment_metrics.retention_30d.lift_ci_pp[1]}] pp)
                </div>
              </div>

              <div className="card" style={{ padding: '0.85rem', background: '#f8fafc' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <strong>Paid Conversion Lift (RCT)</strong>
                  <Badge tone={onboarding.experiment_metrics.paid_conversion.statistically_significant ? 'positive' : 'warning'}>
                    {pValueLabel(onboarding.experiment_metrics.paid_conversion.p_value)}
                  </Badge>
                </div>
                <div className="mono-num" style={{ marginBlockStart: '0.35rem' }}>
                  {fmtPct(onboarding.experiment_metrics.paid_conversion.control_pct)} -&gt;{' '}
                  {fmtPct(onboarding.experiment_metrics.paid_conversion.treatment_pct)} (
                  {fmtPp(onboarding.experiment_metrics.paid_conversion.lift_pp)})
                </div>
              </div>

              <div className="callout">
                <strong>Sample &amp; Balance:</strong> n = {onboarding.experiment_metrics.sample_size_control} control /{' '}
                {onboarding.experiment_metrics.sample_size_treatment} treatment (country balance{' '}
                {pValueLabel(onboarding.experiment_metrics.balance_check_p_value)}). {onboarding.uncertainty}
              </div>
            </div>
          </div>
        </ChartCard>
      )}

      {/* 2. European +15% Price Increase */}
      {euPrice && (
        <ChartCard
          title="2. European +15% Price Increase — Difference-in-Differences (Sep 1)"
          description={euPrice.statistical_method}
          actions={<Badge tone={recommendationTone(euPrice.recommendation)}>{euPrice.recommendation}</Badge>}
        >
          <div className="grid-2">
            <div style={{ inlineSize: '100%', blockSize: 250 }}>
              <ResponsiveContainer>
                <BarChart data={euDidChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="period" tick={{ fontSize: 12, fill: '#475569' }} />
                  <YAxis unit="%" tick={{ fontSize: 12, fill: '#475569' }} />
                  <Tooltip formatter={(v) => fmtPct(v)} />
                  <Legend />
                  <Bar dataKey="Europe" fill="#b91c1c" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Non-Europe" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', fontSize: '0.86rem' }}>
              <div className="card" style={{ padding: '0.85rem', background: '#f8fafc' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <strong>Monthly Cancellation Rate DiD</strong>
                  <Badge tone={euPrice.did_metrics.monthly_cancellation_rate.statistically_significant ? 'negative' : 'neutral'}>
                    {pValueLabel(euPrice.did_metrics.monthly_cancellation_rate.p_value)}
                  </Badge>
                </div>
                <div className="mono-num" style={{ marginBlockStart: '0.35rem' }}>
                  EU: {fmtPct(euPrice.did_metrics.monthly_cancellation_rate.eu_pre_pct)} -&gt;{' '}
                  {fmtPct(euPrice.did_metrics.monthly_cancellation_rate.eu_post_pct)} | DiD:{' '}
                  {fmtPp(euPrice.did_metrics.monthly_cancellation_rate.did_pp)} (95% CI [
                  {euPrice.did_metrics.monthly_cancellation_rate.did_ci_pp[0]}, {euPrice.did_metrics.monthly_cancellation_rate.did_ci_pp[1]}] pp)
                </div>
              </div>

              <div className="card" style={{ padding: '0.85rem', background: '#f8fafc' }}>
                <strong>Payment Failures &amp; Refunds (DiD)</strong>
                <div className="mono-num" style={{ marginBlockStart: '0.35rem' }}>
                  Failures DiD: {fmtPp(euPrice.did_metrics.payment_failure_rate.did_pp)} ({pValueLabel(euPrice.did_metrics.payment_failure_rate.p_value)}) · Refunds DiD:{' '}
                  {fmtPp(euPrice.did_metrics.refund_rate.did_pp)} ({pValueLabel(euPrice.did_metrics.refund_rate.p_value)})
                </div>
                <div className="mono-num" style={{ marginBlockStart: '0.25rem', color: 'var(--text-secondary)' }}>
                  EU Aug-&gt;Sep Net Rev: {fmtPct(euPrice.did_metrics.revenue_comparison.eu_mom_pct, true)} vs Non-EU:{' '}
                  {fmtPct(euPrice.did_metrics.revenue_comparison.non_eu_mom_pct, true)}
                </div>
              </div>

              <div className="callout warning">
                <strong>Uncertainty &amp; Assumptions:</strong> {euPrice.uncertainty}
              </div>
            </div>
          </div>
        </ChartCard>
      )}

      {/* 3. Partner Referral Programme */}
      {referral && (
        <ChartCard
          title="3. Partner Referral Programme — Unit Economics & Conversion Comparison (Aug 1+)"
          description={referral.statistical_method}
          actions={<Badge tone={recommendationTone(referral.recommendation)}>{referral.recommendation}</Badge>}
        >
          <div className="grid-2">
            <div style={{ inlineSize: '100%', blockSize: 250 }}>
              <ResponsiveContainer>
                <BarChart data={referralChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="metric" tick={{ fontSize: 12, fill: '#475569' }} />
                  <YAxis unit="%" tick={{ fontSize: 12, fill: '#475569' }} />
                  <Tooltip formatter={(v) => fmtPct(v)} />
                  <Legend />
                  <Bar dataKey="Non-Referred" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Referred" fill="#b45309" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', fontSize: '0.86rem' }}>
              <div className="card" style={{ padding: '0.85rem', background: '#f8fafc' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <strong>Paid Conversion (Referred vs Non-Referred)</strong>
                  <Badge tone={referral.comparison_metrics.paid_conversion.statistically_significant ? 'negative' : 'neutral'}>
                    {pValueLabel(referral.comparison_metrics.paid_conversion.p_value)}
                  </Badge>
                </div>
                <div className="mono-num" style={{ marginBlockStart: '0.35rem' }}>
                  Non-Referred: {fmtPct(referral.comparison_metrics.paid_conversion.non_referred_pct)} vs Referred:{' '}
                  {fmtPct(referral.comparison_metrics.paid_conversion.referred_pct)} (
                  {fmtPp(referral.comparison_metrics.paid_conversion.diff_pp)})
                </div>
              </div>

              <div className="card" style={{ padding: '0.85rem', background: '#f8fafc' }}>
                <strong>Q3 Unit Economics (n = {referral.comparison_metrics.referred_signups.toLocaleString()} referred workspaces)</strong>
                <div className="mono-num" style={{ marginBlockStart: '0.35rem' }}>
                  Payouts: {fmtCurrency(referral.comparison_metrics.unit_economics.total_payouts_usd)} · Referred Rev:{' '}
                  {fmtCurrency(referral.comparison_metrics.unit_economics.referred_q3_net_revenue_usd)} · Net Contribution:{' '}
                  {fmtCurrency(referral.comparison_metrics.unit_economics.net_contribution_usd, true)}
                </div>
                <div className="mono-num" style={{ marginBlockStart: '0.25rem', color: 'var(--text-secondary)' }}>
                  Effective CAC / Paid: {fmtCurrency(referral.comparison_metrics.unit_economics.effective_cac_per_paid_usd)} · ROI Multiple:{' '}
                  {referral.comparison_metrics.unit_economics.roi_multiple}x (Welch t-test {pValueLabel(referral.comparison_metrics.unit_economics.welch_t_p_value)})
                </div>
              </div>

              <div className="callout negative">
                <ShieldAlert size={15} style={{ verticalAlign: 'text-bottom', marginInlineEnd: '0.35rem' }} aria-hidden="true" />
                <strong>Uncertainty:</strong> {referral.uncertainty}
              </div>
            </div>
          </div>
        </ChartCard>
      )}
    </div>
  );
}
