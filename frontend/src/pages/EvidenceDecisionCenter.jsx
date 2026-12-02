import React, { useState } from 'react';
import { Check, Download, FileText, Lock, Plus } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { Badge, recommendationTone } from '../components/ui/Badge';
import { ChartCard } from '../components/ui/ChartCard';
import { DataTable } from '../components/ui/DataTable';

function statusTone(status) {
  if (status === 'APPROVED') return 'positive';
  if (status === 'IN_REVIEW') return 'warning';
  if (status === 'OVERRIDDEN') return 'info';
  return 'neutral';
}

export function EvidenceDecisionCenter({ data, onEvidenceUpdate, onAuditEvent }) {
  const { user, permissions } = useAuth();
  const [initiativeKey, setInitiativeKey] = useState('custom');
  const [initiativeName, setInitiativeName] = useState('');
  const [recommendedAction, setRecommendedAction] = useState('CHANGE');
  const [rationale, setRationale] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [pendingById, setPendingById] = useState({});
  const [actionError, setActionError] = useState('');
  const [formError, setFormError] = useState('');
  const [exporting, setExporting] = useState(false);

  const { calculation_lineage, decisions, audit_logs } = data;

  async function handleStatusUpdate(decisionId, nextStatus) {
    if (pendingById[decisionId] || !permissions.canReviewApproveDecisions) {
      return;
    }

    setActionError('');
    const prevDecisions = decisions;
    const prevAudits = audit_logs;
    const actorLabel = `${user.full_name} (${user.role_label})`;
    const optimisticTs = new Date().toISOString();

    // 1. Prevent duplicate submissions and update UI optimistically
    setPendingById((prev) => ({ ...prev, [decisionId]: nextStatus }));
    onEvidenceUpdate((prevEvidence) => ({
      ...prevEvidence,
      decisions: prevEvidence.decisions.map((dec) =>
        dec.decision_id === decisionId
          ? {
              ...dec,
              decision_status: nextStatus,
              updated_at: optimisticTs,
              updated_by: actorLabel,
            }
          : dec
      ),
    }));

    try {
      // 2. Lightweight targeted PATCH (no analytics recomputation)
      const res = await api.updateDecision(decisionId, { decision_status: nextStatus });
      onEvidenceUpdate((prevEvidence) => ({
        ...prevEvidence,
        decisions: prevEvidence.decisions.map((dec) =>
          dec.decision_id === decisionId ? res.decision : dec
        ),
        audit_logs: res.audit_event
          ? [res.audit_event, ...prevEvidence.audit_logs].slice(0, 50)
          : prevEvidence.audit_logs,
      }));
    } catch (err) {
      // 3. Rollback optimistic state on API error
      onEvidenceUpdate((prevEvidence) => ({
        ...prevEvidence,
        decisions: prevDecisions,
        audit_logs: prevAudits,
      }));
      setActionError(err.message || 'Failed to update decision status. Reverted changes.');
    } finally {
      setPendingById((prev) => {
        const next = { ...prev };
        delete next[decisionId];
        return next;
      });
    }
  }

  async function handleCreateDecision(e) {
    e.preventDefault();
    if (submitting || !permissions.canProposeDecisions) return;
    setFormError('');
    if (initiativeName.trim().length < 3 || rationale.trim().length < 10) {
      setFormError('Please provide an initiative name (3+ chars) and rationale (10+ chars).');
      return;
    }
    setSubmitting(true);
    try {
      const res = await api.createDecision({
        initiative_key: initiativeKey,
        initiative_name: initiativeName.trim(),
        recommended_action: recommendedAction,
        decision_status: 'PROPOSED',
        owner: user.full_name,
        rationale: rationale.trim(),
      });
      setInitiativeName('');
      setRationale('');
      onEvidenceUpdate((prevEvidence) => ({
        ...prevEvidence,
        decisions: [res.decision, ...prevEvidence.decisions],
        audit_logs: res.audit_event
          ? [res.audit_event, ...prevEvidence.audit_logs].slice(0, 50)
          : prevEvidence.audit_logs,
      }));
    } catch (err) {
      setFormError(err.message || 'Failed to save decision proposal.');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleExport(format) {
    if (exporting) return;
    setExporting(true);
    setActionError('');
    try {
      const content = await api.exportReport(format);
      const blob = new Blob(
        [format === 'json' ? JSON.stringify(content, null, 2) : content],
        { type: format === 'json' ? 'application/json' : 'text/markdown;charset=utf-8' }
      );
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = format === 'json' ? 'revenue_intelligence_report.json' : 'revenue_intelligence_report.md';
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      onAuditEvent?.({
        audit_id: `local_${Date.now()}`,
        created_at: new Date().toISOString(),
        event_type: 'report_exported',
        actor: `${user.full_name} (${user.role_label})`,
        summary: `Exported executive report (${format})`,
      });
    } catch (err) {
      setActionError(err.message || 'Failed to export report.');
    } finally {
      setExporting(false);
    }
  }

  const lineageCols = [
    { key: 'metric', label: 'Metric / Analysis', sortable: true, type: 'text' },
    { key: 'source_tables', label: 'Source Tables', sortable: false, type: 'text', render: (v) => v.join(', ') },
    { key: 'formula', label: 'Formula / Test Specification', sortable: false, type: 'text' },
    { key: 'engine', label: 'Engine', sortable: true, type: 'text', render: (v) => <Badge tone="info">{v}</Badge> },
    { key: 'traceability_notes', label: 'Traceability & Caveats', sortable: false, type: 'text' },
  ];

  const auditCols = [
    { key: 'created_at', label: 'Timestamp (UTC)', sortable: true, type: 'text', render: (v) => v.slice(0, 19).replace('T', ' ') },
    { key: 'event_type', label: 'Event', sortable: true, type: 'text', render: (v) => <Badge tone="neutral">{v}</Badge> },
    { key: 'actor', label: 'Actor', sortable: true, type: 'text' },
    { key: 'summary', label: 'Summary', sortable: false, type: 'text' },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <header className="page-header">
        <div>
          <h1 className="page-title">Evidence &amp; Decision Center</h1>
          <p className="page-subtitle">
            Source traceability, calculation lineage, role-governed SQLite decision register, and audit logs.
          </p>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
          <button type="button" className="btn btn-primary" onClick={() => handleExport('markdown')} disabled={exporting}>
            <Download size={15} aria-hidden="true" />
            Export Report (.md)
          </button>
          <button type="button" className="btn" onClick={() => handleExport('json')} disabled={exporting}>
            <FileText size={15} aria-hidden="true" />
            Export JSON
          </button>
        </div>
      </header>

      {actionError && (
        <div className="callout negative" role="alert">
          {actionError}
        </div>
      )}

      {/* Decision Register */}
      <ChartCard
        title="Executive Decision Register (SQLite Persistent)"
        description={
          permissions.canReviewApproveDecisions
            ? 'You are signed in as VP Finance / Manager and can review or approve proposals.'
            : 'Approval and review transitions require the VP Finance / Manager role.'
        }
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
          {decisions.map((dec) => {
            const pendingTarget = pendingById[dec.decision_id];
            const isBusy = Boolean(pendingTarget);

            return (
              <article key={dec.decision_id} className="card" style={{ padding: '1rem', background: '#f8fafc' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.75rem', flexWrap: 'wrap' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                    <strong>{dec.initiative_name}</strong>
                    <Badge tone={recommendationTone(dec.recommended_action)}>{dec.recommended_action}</Badge>
                    <Badge tone={statusTone(dec.decision_status)}>{dec.decision_status}</Badge>
                  </div>

                  {permissions.canReviewApproveDecisions ? (
                    <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                      {dec.decision_status !== 'APPROVED' && (
                        <button
                          type="button"
                          className="btn"
                          disabled={isBusy}
                          onClick={() => handleStatusUpdate(dec.decision_id, 'APPROVED')}
                        >
                          <Check size={14} aria-hidden="true" />
                          {pendingTarget === 'APPROVED' ? 'Approving…' : 'Approve'}
                        </button>
                      )}
                      {dec.decision_status !== 'IN_REVIEW' && (
                        <button
                          type="button"
                          className="btn"
                          disabled={isBusy}
                          onClick={() => handleStatusUpdate(dec.decision_id, 'IN_REVIEW')}
                        >
                          {pendingTarget === 'IN_REVIEW' ? 'Updating…' : 'Mark In Review'}
                        </button>
                      )}
                    </div>
                  ) : (
                    <Badge tone="neutral">
                      <Lock size={12} aria-hidden="true" /> VP Finance Approval Required
                    </Badge>
                  )}
                </div>

                <p style={{ margin: '0.5rem 0 0.35rem', fontSize: '0.88rem', color: 'var(--text-primary)' }}>
                  {dec.rationale}
                </p>
                <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                  Owner: <strong>{dec.owner}</strong>
                  {dec.updated_by && (
                    <>
                      {' '}· Last action by: <strong>{dec.updated_by}</strong>
                    </>
                  )}{' '}
                  · Updated: {dec.updated_at.slice(0, 19).replace('T', ' ')} UTC
                </div>
              </article>
            );
          })}
        </div>
      </ChartCard>

      {/* Propose New Decision Form (Analyst / Admin) */}
      {permissions.canProposeDecisions ? (
        <ChartCard
          title="Propose Management Decision"
          description={`Submitted as ${user.full_name} (${user.role_label}) with initial status PROPOSED.`}
        >
          <form onSubmit={handleCreateDecision} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div className="form-grid">
              <div className="field">
                <label htmlFor="dec-init-key">Initiative Scope</label>
                <select
                  id="dec-init-key"
                  name="initiative_key"
                  className="select-control"
                  value={initiativeKey}
                  onChange={(e) => setInitiativeKey(e.target.value)}
                >
                  <option value="onboarding_flow">New Onboarding Flow</option>
                  <option value="eu_price_increase">European Price Increase</option>
                  <option value="partner_referral">Partner Referral Programme</option>
                  <option value="custom">Cross-Cutting / Custom Action</option>
                </select>
              </div>

              <div className="field">
                <label htmlFor="dec-name">Proposal Title *</label>
                <input
                  id="dec-name"
                  name="initiative_name"
                  className="input-control"
                  type="text"
                  required
                  value={initiativeName}
                  onChange={(e) => setInitiativeName(e.target.value)}
                  placeholder="e.g. Deploy Smart Dunning & Grandfather EU Starter"
                />
              </div>

              <div className="field">
                <label htmlFor="dec-action">Recommended Action</label>
                <select
                  id="dec-action"
                  name="recommended_action"
                  className="select-control"
                  value={recommendedAction}
                  onChange={(e) => setRecommendedAction(e.target.value)}
                >
                  <option value="KEEP">KEEP</option>
                  <option value="CHANGE">CHANGE</option>
                  <option value="STOP">STOP</option>
                </select>
              </div>

              <div className="field">
                <label htmlFor="dec-proposer">Proposed By</label>
                <input
                  id="dec-proposer"
                  type="text"
                  readOnly
                  className="input-control"
                  value={`${user.full_name} (${user.role_label})`}
                />
              </div>
            </div>

            <div className="field">
              <label htmlFor="dec-rationale">Evidence-Backed Rationale *</label>
              <textarea
                id="dec-rationale"
                name="rationale"
                className="textarea-control"
                required
                value={rationale}
                onChange={(e) => setRationale(e.target.value)}
                placeholder="Cite bridge drivers, statistical test outcomes, or simulator sensitivity..."
              />
            </div>

            {formError && (
              <div className="callout negative" role="alert">
                {formError}
              </div>
            )}

            <div>
              <button type="submit" className="btn btn-primary" disabled={submitting}>
                <Plus size={15} aria-hidden="true" />
                {submitting ? 'Submitting Proposal…' : 'Propose Decision'}
              </button>
            </div>
          </form>
        </ChartCard>
      ) : (
        <div className="callout" role="note">
          Proposing new decisions is restricted to Analysts and Admins. As VP Finance / Manager, you review and approve proposals above.
        </div>
      )}

      <DataTable
        caption="Calculation Lineage & Source Traceability"
        columns={lineageCols}
        rows={calculation_lineage}
        initialSortKey="metric"
        initialSortDir="ascending"
      />

      <DataTable
        caption="Persistent System Audit Trail (Latest 50 Events)"
        columns={auditCols}
        rows={audit_logs}
        initialSortKey="created_at"
        initialSortDir="descending"
      />
    </div>
  );
}
