import React, { useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { RefreshCw, Save, SlidersHorizontal } from 'lucide-react';
import { api } from '../api/client';
import { Badge } from '../components/ui/Badge';
import { ChartCard } from '../components/ui/ChartCard';
import { KpiCard } from '../components/ui/KpiCard';
import { ErrorState } from '../components/ui/ErrorState';
import { fmtCurrency, fmtPct } from '../utils/format';

const DEFAULT_PARAMS = {
  eu_price_change_pct: 5.0,
  eu_price_elasticity: -1.35,
  referral_bounty_usd: 45.0,
  referral_min_paid_days: 60,
  onboarding_rollout_pct: 100.0,
  payment_retry_recovery_pct: 45.0,
};

export function ScenarioSimulator({ onAuditLogged, onParamsChange }) {
  const [params, setParams] = useState(DEFAULT_PARAMS);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState('');
  const [error, setError] = useState('');

  async function runSim(nextParams, logAudit = false) {
    setError('');
    try {
      const data = await api.runSimulation(nextParams, logAudit);
      setResult(data);
      if (logAudit) {
        setSavedMsg('Scenario snapshot logged to Evidence & Audit Trail.');
        if (data.audit_event) {
          onAuditLogged?.(data.audit_event);
        }
      }
    } catch (err) {
      setError(err.message || 'Simulation failed.');
    } finally {
      setLoading(false);
      setSaving(false);
    }
  }

  useEffect(() => {
    onParamsChange?.(params);
    const timer = setTimeout(() => {
      runSim(params, false);
    }, 140);
    return () => clearTimeout(timer);
  }, [params, onParamsChange]);

  function updateField(key, value) {
    setSavedMsg('');
    setParams((prev) => ({ ...prev, [key]: value }));
  }

  function applyObservedPreset() {
    setSavedMsg('');
    setParams({
      eu_price_change_pct: 15.0,
      eu_price_elasticity: -1.35,
      referral_bounty_usd: 45.0,
      referral_min_paid_days: 0,
      onboarding_rollout_pct: 83.0,
      payment_retry_recovery_pct: 0.0,
    });
  }

  const comparisonData = result
    ? [
        {
          label: 'Q2 Observed',
          value: result.observed_baseline.q2_net_revenue,
          type: 'Observed',
        },
        {
          label: 'Q3 Observed',
          value: result.observed_baseline.q3_net_revenue,
          type: 'Observed',
        },
        {
          label: 'Q3 Modeled Net Rev',
          value: result.modeled_outcome.q3_net_revenue,
          type: 'Modeled Estimate',
        },
        {
          label: 'Q3 Modeled Net Contrib.',
          value: result.modeled_outcome.q3_net_contribution,
          type: 'Modeled Estimate',
        },
      ]
    : [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <header className="page-header">
        <div>
          <h1 className="page-title">Scenario Simulator</h1>
          <p className="page-subtitle">
            Interactive counterfactual modeling comparing estimated outcomes against observed Q2/Q3 baselines.
          </p>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
          <button type="button" className="btn" onClick={applyObservedPreset}>
            <RefreshCw size={14} aria-hidden="true" />
            Observed Policy Baseline
          </button>
          <button type="button" className="btn" onClick={() => setParams(DEFAULT_PARAMS)}>
            Recommended Policy Mix
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={saving}
            onClick={() => {
              setSaving(true);
              runSim(params, true);
            }}
          >
            <Save size={14} aria-hidden="true" />
            {saving ? 'Logging…' : 'Log Scenario to Audit'}
          </button>
        </div>
      </header>

      <div className="callout warning" role="note">
        <strong>MODELED ESTIMATES vs OBSERVED DATA:</strong> Values labeled{' '}
        <Badge tone="info">MODELED ESTIMATE</Badge> are counterfactual projections under the chosen elasticity and
        qualification parameters—not observed historical results.
      </div>

      {savedMsg && (
        <div className="callout positive" role="status">
          {savedMsg}
        </div>
      )}
      {error && <ErrorState message={error} onRetry={() => runSim(params, false)} />}

      <ChartCard
        title="Policy & Pricing Parameters"
        description="Adjust European price changes, partner bounty qualification rules, onboarding coverage, and smart dunning recovery."
      >
        <div className="form-grid">
          <div className="field">
            <label htmlFor="sim-eu-price">
              European Price Adjustment: <span className="mono-num">{params.eu_price_change_pct > 0 ? `+${params.eu_price_change_pct}` : params.eu_price_change_pct}%</span>
            </label>
            <div className="range-row">
              <input
                id="sim-eu-price"
                type="range"
                min={-15}
                max={25}
                step={1}
                className="range-control"
                value={params.eu_price_change_pct}
                onChange={(e) => updateField('eu_price_change_pct', Number(e.target.value))}
              />
            </div>
            <span className="field-hint">Observed Sep 1 policy: +15%. Recommended test: 0% to +5%.</span>
          </div>

          <div className="field">
            <label htmlFor="sim-elasticity">
              EU Churn / Demand Elasticity: <span className="mono-num">{params.eu_price_elasticity.toFixed(2)}</span>
            </label>
            <input
              id="sim-elasticity"
              type="range"
              min={-3.0}
              max={0.0}
              step={0.05}
              className="range-control"
              value={params.eu_price_elasticity}
              onChange={(e) => updateField('eu_price_elasticity', Number(e.target.value))}
            />
            <span className="field-hint">More negative values model stronger churn sensitivity to price hikes.</span>
          </div>

          <div className="field">
            <label htmlFor="sim-bounty">
              Partner Referral Bounty: <span className="mono-num">${params.referral_bounty_usd}</span>
            </label>
            <input
              id="sim-bounty"
              type="range"
              min={0}
              max={100}
              step={5}
              className="range-control"
              value={params.referral_bounty_usd}
              onChange={(e) => updateField('referral_bounty_usd', Number(e.target.value))}
            />
            <span className="field-hint">Observed Aug 1 policy: $45 per workspace created ($0 stops payouts).</span>
          </div>

          <div className="field">
            <label htmlFor="sim-tenure">
              Referral Minimum Paid Tenure: <span className="mono-num">{params.referral_min_paid_days} days</span>
            </label>
            <input
              id="sim-tenure"
              type="range"
              min={0}
              max={90}
              step={15}
              className="range-control"
              value={params.referral_min_paid_days}
              onChange={(e) => updateField('referral_min_paid_days', Number(e.target.value))}
            />
            <span className="field-hint">0 days pays on raw sign-up; 60+ days filters out unpaid/free workspaces.</span>
          </div>

          <div className="field">
            <label htmlFor="sim-onboarding">
              New Onboarding Rollout: <span className="mono-num">{params.onboarding_rollout_pct}%</span>
            </label>
            <input
              id="sim-onboarding"
              type="range"
              min={0}
              max={100}
              step={5}
              className="range-control"
              value={params.onboarding_rollout_pct}
              onChange={(e) => updateField('onboarding_rollout_pct', Number(e.target.value))}
            />
            <span className="field-hint">Share of Q3 cohorts routed through the new onboarding flow.</span>
          </div>

          <div className="field">
            <label htmlFor="sim-dunning">
              Payment Failure Recovery (Smart Dunning): <span className="mono-num">{params.payment_retry_recovery_pct}%</span>
            </label>
            <input
              id="sim-dunning"
              type="range"
              min={0}
              max={75}
              step={5}
              className="range-control"
              value={params.payment_retry_recovery_pct}
              onChange={(e) => updateField('payment_retry_recovery_pct', Number(e.target.value))}
            />
            <span className="field-hint">Share of failed invoice attempts recovered via pre-billing SCA &amp; retries.</span>
          </div>
        </div>
      </ChartCard>

      {!loading && result && (
        <>
          <section className="kpi-grid" aria-label="Observed vs Modeled Outcomes">
            <KpiCard
              label="Observed Q3 Net Revenue"
              value={fmtCurrency(result.observed_baseline.q3_net_revenue)}
              deltaText={`OBSERVED (${fmtPct(result.observed_baseline.q3_vs_q2_revenue_pct, true)} vs Q2)`}
              deltaTone="neutral"
              subtitle={`Net contrib: ${fmtCurrency(result.observed_baseline.q3_net_contribution)}`}
            />
            <KpiCard
              label="Modeled Q3 Net Revenue"
              value={fmtCurrency(result.modeled_outcome.q3_net_revenue)}
              deltaText={`MODELED ESTIMATE (${fmtCurrency(result.modeled_outcome.delta_vs_observed_q3_usd, true)})`}
              deltaTone={result.modeled_outcome.delta_vs_observed_q3_usd >= 0 ? 'positive' : 'negative'}
              subtitle={`vs Q2 observed: ${fmtPct(result.modeled_outcome.delta_vs_observed_q2_pct, true)}`}
              icon={SlidersHorizontal}
            />
            <KpiCard
              label="Modeled Net Contribution"
              value={fmtCurrency(result.modeled_outcome.q3_net_contribution)}
              deltaText={`EST. GAIN ${fmtCurrency(result.modeled_outcome.net_contribution_gain_usd, true)}`}
              deltaTone={result.modeled_outcome.net_contribution_gain_usd >= 0 ? 'positive' : 'negative'}
              subtitle={`Est. payouts: ${fmtCurrency(result.modeled_outcome.q3_referral_payouts)}`}
            />
            <KpiCard
              label="Modeled Q3 30d Retention"
              value={fmtPct(result.modeled_outcome.q3_retention_30d_pct)}
              deltaText="MODELED ESTIMATE"
              deltaTone="info"
              subtitle={`Observed Q3: ${fmtPct(result.observed_baseline.q3_retention_30d_pct)}`}
            />
          </section>

          <div className="grid-2">
            <ChartCard
              title="Observed Baselines vs Modeled Q3 Estimates"
              description="Direct comparison separating historical actuals from modeled scenario outcomes."
            >
              <div style={{ inlineSize: '100%', blockSize: 280 }}>
                <ResponsiveContainer>
                  <BarChart data={comparisonData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#475569' }} />
                    <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 12, fill: '#475569' }} />
                    <Tooltip formatter={(val) => fmtCurrency(val)} />
                    <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                      {comparisonData.map((entry) => (
                        <Cell
                          key={entry.label}
                          fill={entry.type === 'Observed' ? '#64748b' : '#1d4ed8'}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Modeled Counterfactual Driver Impact"
              description="Contribution of each policy lever relative to observed Q3 Net Contribution."
            >
              <div style={{ inlineSize: '100%', blockSize: 280 }}>
                <ResponsiveContainer>
                  <BarChart data={result.driver_breakdown} layout="vertical" margin={{ top: 10, right: 20, left: 24, bottom: 5 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 12, fill: '#475569' }} />
                    <YAxis type="category" dataKey="driver" width={170} tick={{ fontSize: 11, fill: '#475569' }} />
                    <Tooltip formatter={(val) => fmtCurrency(val, true)} />
                    <Bar dataKey="impact_usd" radius={[0, 4, 4, 0]}>
                      {result.driver_breakdown.map((d) => (
                        <Cell key={d.driver} fill={d.impact_usd >= 0 ? '#047857' : '#b91c1c'} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>
          </div>
        </>
      )}
    </div>
  );
}
