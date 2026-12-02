import React, { useCallback, useEffect, useState } from 'react';
import { Menu } from 'lucide-react';
import { api } from './api/client';
import { useAuth } from './context/AuthContext';
import { Sidebar, NAV_ITEMS } from './components/Layout/Sidebar';
import { DatasetImportDialog } from './components/Layout/DatasetImportDialog';
import { ProtectedRoute } from './components/Layout/ProtectedRoute';
import { DatasetBanner } from './components/ui/DatasetBanner';
import { ErrorState } from './components/ui/ErrorState';
import { AuthPage } from './pages/AuthPage';
import { AiAssistantWidget } from './components/Assistant/AiAssistantWidget';
import { ExecutiveDashboard } from './pages/ExecutiveDashboard';
import { RevenueForensics } from './pages/RevenueForensics';
import { CustomerIntelligence } from './pages/CustomerIntelligence';
import { InitiativeImpactLab } from './pages/InitiativeImpactLab';
import { ScenarioSimulator } from './pages/ScenarioSimulator';
import { EvidenceDecisionCenter } from './pages/EvidenceDecisionCenter';
import { AdminUsersPage } from './pages/AdminUsersPage';

const EMPTY_BUNDLE = {
  overview: null,
  forensics: null,
  customers: null,
  initiatives: null,
  evidence: null,
  datasetsList: [],
};

export default function App() {
  const { user, isAuthenticated, authLoading, permissions, logout } = useAuth();
  const [authMode, setAuthMode] = useState('login');
  const [activePage, setActivePage] = useState('executive');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const [resetting, setResetting] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [bundle, setBundle] = useState(EMPTY_BUNDLE);
  const [scenarioParams, setScenarioParams] = useState(null);

  const loadAll = useCallback(async () => {
    setError('');
    setLoading(true);
    try {
      const [overview, forensics, customers, initiatives, evidence, datasetsRes] = await Promise.all([
        api.getOverview(),
        api.getForensics(),
        api.getCustomers(),
        api.getInitiatives(),
        api.getEvidence(),
        api.listDatasets(),
      ]);
      setBundle({
        overview,
        forensics,
        customers,
        initiatives,
        evidence,
        datasetsList: datasetsRes.datasets || [],
      });
    } catch (err) {
      setError(err.message || 'Unable to reach Revenue Intelligence API.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (isAuthenticated) {
      loadAll();
    } else {
      setBundle(EMPTY_BUNDLE);
      setActivePage('executive');
    }
  }, [isAuthenticated, loadAll]);

  useEffect(() => {
    if (!isAuthenticated) {
      document.title = `${authMode === 'register' ? 'Create Account' : 'Sign In'} | Revenue Intelligence`;
      return;
    }
    const activeItem = NAV_ITEMS.find((n) => n.id === activePage);
    document.title = `${activeItem ? activeItem.label : 'Dashboard'} | Revenue Intelligence`;
  }, [activePage, isAuthenticated, authMode]);

  const handleEvidenceUpdate = useCallback((updater) => {
    setBundle((prev) => {
      if (!prev.evidence) return prev;
      return {
        ...prev,
        evidence: typeof updater === 'function' ? updater(prev.evidence) : updater,
      };
    });
  }, []);

  const handleAuditEvent = useCallback((auditEvent) => {
    if (!auditEvent) return;
    setBundle((prev) => {
      if (!prev.evidence) return prev;
      return {
        ...prev,
        evidence: {
          ...prev.evidence,
          audit_logs: [auditEvent, ...prev.evidence.audit_logs].slice(0, 50),
        },
      };
    });
  }, []);

  async function handleResetSynthetic() {
    setResetting(true);
    try {
      await api.resetSyntheticDemo();
      await loadAll();
    } catch (err) {
      setError(err.message || 'Failed to restore synthetic demonstration dataset.');
    } finally {
      setResetting(false);
    }
  }

  async function handleActivateDataset(datasetId) {
    setError('');
    try {
      await api.activateDataset(datasetId);
      await loadAll();
    } catch (err) {
      setError(err.message || 'Failed to switch dataset.');
    }
  }

  if (authLoading) {
    return (
      <div className="auth-card-wrap" style={{ minBlockSize: '100dvh' }}>
        <div className="card" role="status">
          Verifying session…
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <AuthPage mode={authMode} onSwitchMode={setAuthMode} />;
  }

  const activeDataset = bundle.overview?.dataset || null;

  return (
    <div className="app-shell">
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>

      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        onOpenImport={() => setImportOpen(true)}
        user={user}
        permissions={permissions}
        onLogout={logout}
      />

      <div className="workspace-column">
        <div className="mobile-bar">
          <strong>Revenue Intelligence</strong>
          <button
            type="button"
            className="mobile-menu-btn"
            aria-expanded={sidebarOpen}
            onClick={() => setSidebarOpen((v) => !v)}
          >
            <Menu size={16} aria-hidden="true" />
            <span>Menu</span>
          </button>
        </div>

        <main id="main-content" className="main-content" tabIndex={-1}>
          <DatasetBanner
            dataset={activeDataset}
            canManageDatasets={permissions.canManageDatasets}
            onOpenImport={() => setImportOpen(true)}
            onResetSynthetic={handleResetSynthetic}
            resetting={resetting}
          />

          {error && <ErrorState message={error} onRetry={loadAll} />}

          {loading && !bundle.overview ? (
            <div className="card" role="status">
              Loading analytical datasets and statistical models…
            </div>
          ) : (
            <ProtectedRoute>
              {activePage === 'executive' && bundle.overview && <ExecutiveDashboard data={bundle.overview} />}
              {activePage === 'forensics' && bundle.forensics && <RevenueForensics data={bundle.forensics} />}
              {activePage === 'customers' && bundle.customers && <CustomerIntelligence data={bundle.customers} />}
              {activePage === 'initiatives' && bundle.initiatives && <InitiativeImpactLab data={bundle.initiatives} />}
              {activePage === 'simulator' && (
                <ProtectedRoute allowedRoles={['analyst', 'admin']}>
                  <ScenarioSimulator onAuditLogged={handleAuditEvent} onParamsChange={setScenarioParams} />
                </ProtectedRoute>
              )}
              {activePage === 'evidence' && bundle.evidence && (
                <EvidenceDecisionCenter
                  data={bundle.evidence}
                  onEvidenceUpdate={handleEvidenceUpdate}
                  onAuditEvent={handleAuditEvent}
                />
              )}
              {activePage === 'admin' && (
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminUsersPage
                    dataset={activeDataset}
                    datasetsList={bundle.datasetsList}
                    onOpenImport={() => setImportOpen(true)}
                    onResetSynthetic={handleResetSynthetic}
                    onActivateDataset={handleActivateDataset}
                    resetting={resetting}
                  />
                </ProtectedRoute>
              )}
            </ProtectedRoute>
          )}
        </main>
      </div>

      {permissions.canManageDatasets && (
        <DatasetImportDialog
          open={importOpen}
          onClose={() => setImportOpen(false)}
          onSuccess={loadAll}
        />
      )}

      <AiAssistantWidget activeModule={activePage} scenarioParams={scenarioParams} />
    </div>
  );
}
