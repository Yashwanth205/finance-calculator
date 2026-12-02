import React, { useCallback, useEffect, useState } from 'react';
import { ShieldCheck, Upload, RefreshCw } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { Badge } from '../components/ui/Badge';
import { ChartCard } from '../components/ui/ChartCard';
import { DataTable } from '../components/ui/DataTable';
import { ErrorState } from '../components/ui/ErrorState';

const ROLE_OPTIONS = [
  { value: 'admin', label: 'Admin' },
  { value: 'analyst', label: 'Analyst' },
  { value: 'vp_finance', label: 'VP Finance / Manager' },
];

export function AdminUsersPage({ dataset, datasetsList, onOpenImport, onResetSynthetic, onActivateDataset, resetting }) {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [pendingUserIds, setPendingUserIds] = useState({});
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadUsers = useCallback(async () => {
    setError('');
    setLoading(true);
    try {
      const res = await api.listUsers();
      setUsers(res.users || []);
    } catch (err) {
      setError(err.message || 'Unable to load users.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  async function handleRoleChange(targetUser, nextRole) {
    if (pendingUserIds[targetUser.user_id] || targetUser.role === nextRole) return;
    setError('');
    setNotice('');
    const prevUsers = users;

    // Optimistic update
    setPendingUserIds((p) => ({ ...p, [targetUser.user_id]: true }));
    setUsers((list) =>
      list.map((u) =>
        u.user_id === targetUser.user_id
          ? {
              ...u,
              role: nextRole,
              role_label: ROLE_OPTIONS.find((r) => r.value === nextRole)?.label || nextRole,
            }
          : u
      )
    );

    try {
      const res = await api.updateUserRole(targetUser.user_id, nextRole);
      setUsers((list) => list.map((u) => (u.user_id === targetUser.user_id ? res.user : u)));
      setNotice(`Updated ${targetUser.email} to ${res.user.role_label}.`);
    } catch (err) {
      setUsers(prevUsers);
      setError(err.message || 'Failed to update role.');
    } finally {
      setPendingUserIds((p) => {
        const copy = { ...p };
        delete copy[targetUser.user_id];
        return copy;
      });
    }
  }

  async function handleToggleActive(targetUser) {
    if (pendingUserIds[targetUser.user_id]) return;
    setError('');
    setNotice('');
    const prevUsers = users;
    const nextActive = !targetUser.is_active;

    setPendingUserIds((p) => ({ ...p, [targetUser.user_id]: true }));
    setUsers((list) =>
      list.map((u) => (u.user_id === targetUser.user_id ? { ...u, is_active: nextActive } : u))
    );

    try {
      const res = await api.updateUserStatus(targetUser.user_id, nextActive);
      setUsers((list) => list.map((u) => (u.user_id === targetUser.user_id ? res.user : u)));
      setNotice(`${res.user.email} is now ${res.user.is_active ? 'active' : 'deactivated'}.`);
    } catch (err) {
      setUsers(prevUsers);
      setError(err.message || 'Failed to update account status.');
    } finally {
      setPendingUserIds((p) => {
        const copy = { ...p };
        delete copy[targetUser.user_id];
        return copy;
      });
    }
  }

  const userColumns = [
    { key: 'full_name', label: 'Name', sortable: true, type: 'text' },
    { key: 'email', label: 'Email', sortable: true, type: 'text' },
    {
      key: 'role',
      label: 'Role',
      sortable: true,
      type: 'text',
      render: (_, row) => {
        const isSelf = row.user_id === currentUser?.user_id;
        return (
          <select
            aria-label={`Role for ${row.email}`}
            className="select-control"
            style={{ minBlockSize: '34px', padding: '0.25rem 0.5rem', minInlineSize: '175px' }}
            value={row.role}
            disabled={Boolean(pendingUserIds[row.user_id]) || isSelf}
            onChange={(e) => handleRoleChange(row, e.target.value)}
          >
            {ROLE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        );
      },
    },
    {
      key: 'is_active',
      label: 'Status',
      sortable: true,
      type: 'text',
      render: (v) => <Badge tone={v ? 'positive' : 'negative'}>{v ? 'Active' : 'Disabled'}</Badge>,
    },
    {
      key: 'actions',
      label: 'Access Control',
      sortable: false,
      type: 'text',
      render: (_, row) => {
        const isSelf = row.user_id === currentUser?.user_id;
        return (
          <button
            type="button"
            className="btn"
            disabled={Boolean(pendingUserIds[row.user_id]) || isSelf}
            onClick={() => handleToggleActive(row)}
          >
            {isSelf ? 'Current Admin' : row.is_active ? 'Deactivate' : 'Activate'}
          </button>
        );
      },
    },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <header className="page-header">
        <div>
          <h1 className="page-title">Admin: Users, Roles &amp; Datasets</h1>
          <p className="page-subtitle">
            Manage RBAC user assignments and active CSV/Parquet data sources in SQLite.
          </p>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
          <button type="button" className="btn btn-primary" onClick={onOpenImport}>
            <Upload size={15} aria-hidden="true" />
            Import CSV / Parquet
          </button>
          <button type="button" className="btn" onClick={onResetSynthetic} disabled={resetting}>
            <RefreshCw size={15} aria-hidden="true" />
            {resetting ? 'Restoring…' : 'Reset Synthetic Demo'}
          </button>
        </div>
      </header>

      {error && <ErrorState message={error} onRetry={loadUsers} />}
      {notice && (
        <div className="callout positive" role="status">
          <ShieldCheck size={15} style={{ verticalAlign: 'text-bottom', marginInlineEnd: '0.35rem' }} aria-hidden="true" />
          {notice}
        </div>
      )}

      {loading ? (
        <div className="card" role="status">Loading user directory…</div>
      ) : (
        <DataTable
          caption="User Accounts & Role Assignments"
          columns={userColumns}
          rows={users}
          initialSortKey="full_name"
          initialSortDir="ascending"
        />
      )}

      <ChartCard
        title="Stored Datasets in SQLite"
        description="Switch active datasets without losing historical decision records or audit logs."
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
          {(datasetsList || []).map((ds) => (
            <div
              key={ds.dataset_id}
              className="card"
              style={{ padding: '0.9rem', background: ds.is_active ? '#eff6ff' : '#f8fafc', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}
            >
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                  <strong>{ds.name}</strong>
                  <Badge tone={ds.is_synthetic ? 'warning' : 'info'}>
                    {ds.is_synthetic ? 'Synthetic Demo' : 'Uploaded'}
                  </Badge>
                  {ds.is_active && <Badge tone="positive">Active</Badge>}
                </div>
                <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBlockStart: '0.2rem' }}>
                  {ds.row_counts?.workspaces?.toLocaleString() ?? 0} workspaces ·{' '}
                  {ds.row_counts?.invoices?.toLocaleString() ?? 0} invoices · Created {ds.created_at.slice(0, 19).replace('T', ' ')} UTC
                </div>
              </div>
              {!ds.is_active && (
                <button type="button" className="btn" onClick={() => onActivateDataset(ds.dataset_id)}>
                  Activate Dataset
                </button>
              )}
            </div>
          ))}
          {(!datasetsList || datasetsList.length === 0) && dataset && (
            <p style={{ margin: 0, color: 'var(--text-secondary)' }}>Active: {dataset.name}</p>
          )}
        </div>
      </ChartCard>
    </div>
  );
}
