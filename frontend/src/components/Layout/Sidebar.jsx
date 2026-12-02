import React from 'react';
import {
  Activity,
  BarChart3,
  FileCheck2,
  FlaskConical,
  GitCompareArrows,
  LogOut,
  Shield,
  SlidersHorizontal,
  Upload,
  Users,
  X,
} from 'lucide-react';
import { Badge } from '../ui/Badge';

export const NAV_ITEMS = [
  { id: 'executive', label: 'Executive Dashboard', icon: BarChart3, roles: ['admin', 'analyst', 'vp_finance'] },
  { id: 'forensics', label: 'Revenue Forensics', icon: GitCompareArrows, roles: ['admin', 'analyst', 'vp_finance'] },
  { id: 'customers', label: 'Customer Intelligence', icon: Users, roles: ['admin', 'analyst', 'vp_finance'] },
  { id: 'initiatives', label: 'Initiative Impact Lab', icon: FlaskConical, roles: ['admin', 'analyst', 'vp_finance'] },
  { id: 'simulator', label: 'Scenario Simulator', icon: SlidersHorizontal, roles: ['admin', 'analyst'] },
  { id: 'evidence', label: 'Evidence & Decisions', icon: FileCheck2, roles: ['admin', 'analyst', 'vp_finance'] },
  { id: 'admin', label: 'Users & Datasets', icon: Shield, roles: ['admin'] },
];

export function Sidebar({ activePage, onNavigate, isOpen, onClose, onOpenImport, user, permissions, onLogout }) {
  const visibleItems = NAV_ITEMS.filter((item) => !user || item.roles.includes(user.role));

  return (
    <aside className={`sidebar ${isOpen ? 'is-open' : ''}`} aria-label="Workspace navigation">
      <div className="brand-block">
        <div className="brand-mark" aria-hidden="true">
          <Activity size={20} />
        </div>
        <div style={{ flex: 1, minInlineSize: 0 }}>
          <p className="brand-title">Revenue Intelligence</p>
          <p className="brand-subtitle">Forensics &amp; Decision Center</p>
        </div>
        {isOpen && (
          <button
            type="button"
            className="mobile-menu-btn"
            onClick={onClose}
            aria-label="Close navigation menu"
          >
            <X size={16} aria-hidden="true" />
          </button>
        )}
      </div>

      <p className="nav-section-label">Command Modules</p>
      <nav aria-label="Primary">
        <ul className="nav-list">
          {visibleItems.map((item) => {
            const Icon = item.icon;
            const isCurrent = activePage === item.id;
            return (
              <li key={item.id}>
                <button
                  type="button"
                  className="nav-button"
                  aria-current={isCurrent ? 'page' : undefined}
                  onClick={() => {
                    onNavigate(item.id);
                    onClose();
                  }}
                >
                  <Icon size={17} aria-hidden="true" />
                  <span>{item.label}</span>
                </button>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="sidebar-footer">
        {user && (
          <div className="user-chip" aria-label="Signed in user">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.4rem' }}>
              <span className="user-chip-name">{user.full_name}</span>
              <Badge tone="info">{user.role_label}</Badge>
            </div>
            <span className="user-chip-email">{user.email}</span>
          </div>
        )}

        {permissions?.canManageDatasets && (
          <button type="button" className="sidebar-action-btn" onClick={onOpenImport}>
            <Upload size={15} aria-hidden="true" />
            <span>Import CSV / Parquet</span>
          </button>
        )}

        <button type="button" className="sidebar-action-btn" onClick={onLogout}>
          <LogOut size={15} aria-hidden="true" />
          <span>Sign Out</span>
        </button>
      </div>
    </aside>
  );
}
