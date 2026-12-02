import React, { useEffect, useId, useRef, useState } from 'react';
import { X } from 'lucide-react';
import { api } from '../../api/client';

export function DatasetImportDialog({ open, onClose, onSuccess }) {
  const dialogRef = useRef(null);
  const titleId = useId();
  const [datasetName, setDatasetName] = useState('');
  const [notes, setNotes] = useState('');
  const [workspacesFile, setWorkspacesFile] = useState(null);
  const [invoicesFile, setInvoicesFile] = useState(null);
  const [referralsFile, setReferralsFile] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    if (!datasetName.trim() || !workspacesFile || !invoicesFile) {
      setError('Please provide a dataset name along with workspaces and invoices CSV or Parquet files.');
      return;
    }

    const formData = new FormData();
    formData.append('dataset_name', datasetName.trim());
    formData.append('notes', notes.trim() || 'Imported CSV/Parquet dataset');
    formData.append('workspaces_file', workspacesFile);
    formData.append('invoices_file', invoicesFile);
    if (referralsFile) {
      formData.append('referrals_file', referralsFile);
    }

    setSubmitting(true);
    try {
      await api.importDataset(formData);
      setDatasetName('');
      setNotes('');
      setWorkspacesFile(null);
      setInvoicesFile(null);
      setReferralsFile(null);
      onSuccess();
      onClose();
    } catch (err) {
      setError(err.message || 'Dataset import failed.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className="app-dialog"
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
    >
      <div className="card-header" style={{ marginBlockEnd: '1rem' }}>
        <div>
          <h1 id={titleId} className="card-title" style={{ fontSize: '1.15rem' }}>
            Import CSV or Parquet Dataset
          </h1>
          <p className="card-desc">
            Upload real workspaces, invoices, and optional referral payouts (.csv or .parquet) into SQLite.
          </p>
        </div>
        <button type="button" className="btn" onClick={onClose} aria-label="Close import dialog">
          <X size={16} aria-hidden="true" />
        </button>
      </div>

      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
        <div className="field">
          <label htmlFor="imp-name">Dataset Name *</label>
          <input
            id="imp-name"
            name="dataset_name"
            className="input-control"
            type="text"
            required
            value={datasetName}
            onChange={(e) => setDatasetName(e.target.value)}
            placeholder="e.g. Production SaaS Ledger Q2-Q3"
          />
        </div>

        <div className="field">
          <label htmlFor="imp-ws">Workspaces File (.csv / .parquet) *</label>
          <input
            id="imp-ws"
            name="workspaces_file"
            className="input-control"
            type="file"
            accept=".csv,.parquet,.pq"
            required
            onChange={(e) => setWorkspacesFile(e.target.files?.[0] || null)}
          />
          <span className="field-hint">
            Required columns: workspace_id, signup_date, quarter, country, region, acquisition_channel, onboarding_variant, retained_30d, converted_paid, plan_tier, is_cancelled
          </span>
        </div>

        <div className="field">
          <label htmlFor="imp-inv">Invoices File (.csv / .parquet) *</label>
          <input
            id="imp-inv"
            name="invoices_file"
            className="input-control"
            type="file"
            accept=".csv,.parquet,.pq"
            required
            onChange={(e) => setInvoicesFile(e.target.files?.[0] || null)}
          />
          <span className="field-hint">
            Required columns: invoice_id, workspace_id, billing_date, billing_month, quarter, country, region, plan_tier, list_price, discount_amount, gross_billed, refund_amount, payment_failed_amount, net_revenue, status
          </span>
        </div>

        <div className="field">
          <label htmlFor="imp-ref">Referral Payouts File (.csv / .parquet, optional)</label>
          <input
            id="imp-ref"
            name="referrals_file"
            className="input-control"
            type="file"
            accept=".csv,.parquet,.pq"
            onChange={(e) => setReferralsFile(e.target.files?.[0] || null)}
          />
        </div>

        <div className="field">
          <label htmlFor="imp-notes">Import Notes</label>
          <textarea
            id="imp-notes"
            name="notes"
            className="textarea-control"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Source provenance or filtering notes"
          />
        </div>

        {error && (
          <div className="callout negative" role="alert">
            {error}
          </div>
        )}

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.6rem', marginBlockStart: '0.5rem' }}>
          <button type="button" className="btn" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? 'Importing…' : 'Import & Activate Dataset'}
          </button>
        </div>
      </form>
    </dialog>
  );
}
