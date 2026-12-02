import React from 'react';
import { ShieldAlert } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

export function ProtectedRoute({ allowedRoles, children }) {
  const { user, isAuthenticated } = useAuth();

  if (!isAuthenticated) {
    return null;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <section className="card callout negative" role="alert">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <ShieldAlert size={18} aria-hidden="true" />
          <div>
            <strong>Access Restricted (403)</strong>
            <p style={{ margin: '0.2rem 0 0' }}>
              Your current role ({user.role_label}) does not have permission to open this module.
            </p>
          </div>
        </div>
      </section>
    );
  }

  return children;
}
