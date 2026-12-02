import React, { useState } from 'react';
import { Activity, Eye, EyeOff, KeyRound, UserPlus } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { Badge } from '../components/ui/Badge';

const DEMO_ACCOUNTS = [
  { label: 'Admin', email: 'admin@revintel.local', pass: 'AdminDemo123!', tone: 'info' },
  { label: 'Analyst', email: 'analyst@revintel.local', pass: 'AnalystDemo123!', tone: 'positive' },
  { label: 'VP Finance', email: 'vpfinance@revintel.local', pass: 'FinanceDemo123!', tone: 'warning' },
];

export function AuthPage({ mode, onSwitchMode }) {
  const { login, register } = useAuth();
  const isRegister = mode === 'register';

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [touched, setTouched] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const emailInvalid = touched.email && (!email.includes('@') || !email.split('@')[1]?.includes('.'));
  const nameInvalid = isRegister && touched.fullName && fullName.trim().length < 2;
  const passInvalid = isRegister && touched.password && password.length < 8;

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    setTouched({ email: true, password: true, fullName: true });

    if (isRegister && fullName.trim().length < 2) {
      setError('Please enter your full name (at least 2 characters).');
      return;
    }
    if (!email.includes('@')) {
      setError('Please enter a valid email address.');
      return;
    }
    if (isRegister && password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }

    setSubmitting(true);
    try {
      if (isRegister) {
        await register(fullName.trim(), email.trim(), password);
      } else {
        await login(email.trim(), password);
      }
    } catch (err) {
      setError(err.message || (isRegister ? 'Registration failed.' : 'Sign in failed.'));
    } finally {
      setSubmitting(false);
    }
  }

  function fillDemo(account) {
    setError('');
    if (isRegister) onSwitchMode('login');
    setEmail(account.email);
    setPassword(account.pass);
    setTouched({});
  }

  return (
    <div className="auth-shell">
      <section className="auth-hero" aria-label="Platform Overview">
        <div className="brand-block" style={{ borderBlockEndColor: 'var(--navy-700)' }}>
          <div className="brand-mark" aria-hidden="true">
            <Activity size={20} />
          </div>
          <div>
            <p className="brand-title">Revenue Intelligence</p>
            <p className="brand-subtitle">Forensics &amp; Decision Command Center</p>
          </div>
        </div>
        <h2 style={{ fontSize: '1.35rem', margin: '0 0 0.75rem', color: '#ffffff' }}>
          Role-Governed SaaS Revenue Forensics
        </h2>
        <p style={{ margin: '0 0 1.25rem', color: 'var(--navy-text)', fontSize: '0.92rem' }}>
          Authenticate to inspect Q2–Q3 revenue bridges, evaluate statistical experiments, simulate policy scenarios,
          and record auditable executive decisions.
        </p>

        <div className="auth-role-list">
          <div className="auth-role-item">
            <strong>Admin</strong>
            <span>Manage users, roles, and CSV/Parquet datasets.</span>
          </div>
          <div className="auth-role-item">
            <strong>Analyst</strong>
            <span>Access analytics, run scenario simulations, and propose decisions.</span>
          </div>
          <div className="auth-role-item">
            <strong>VP Finance / Manager</strong>
            <span>Review, mark in review, and approve management decisions.</span>
          </div>
        </div>
      </section>

      <main className="auth-card-wrap">
        <div className="card auth-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', marginBlockEnd: '1rem' }}>
            <div>
              <h1 className="page-title" style={{ fontSize: '1.35rem' }}>
                {isRegister ? 'Create Account' : 'Sign In'}
              </h1>
              <p className="page-subtitle" style={{ fontSize: '0.86rem' }}>
                {isRegister
                  ? 'New self-registered accounts start with Analyst access.'
                  : 'Use your organization email and password to continue.'}
              </p>
            </div>
            <Badge tone="info">{isRegister ? 'Register' : 'Secure Auth'}</Badge>
          </div>

          <form onSubmit={handleSubmit} noValidate style={{ display: 'flex', flexDirection: 'column', gap: '0.95rem' }}>
            {isRegister && (
              <div className="field">
                <label htmlFor="auth-fullname">Full Name *</label>
                <input
                  id="auth-fullname"
                  name="full_name"
                  type="text"
                  autoComplete="name"
                  required
                  aria-invalid={nameInvalid ? 'true' : undefined}
                  aria-describedby="auth-fullname-hint"
                  className="input-control"
                  value={fullName}
                  onBlur={() => setTouched((t) => ({ ...t, fullName: true }))}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="e.g. Jordan Lee"
                />
                <span id="auth-fullname-hint" className="field-hint">
                  Recorded on decisions and audit log entries you create.
                </span>
              </div>
            )}

            <div className="field">
              <label htmlFor="auth-email">Work Email *</label>
              <input
                id="auth-email"
                name="email"
                type="email"
                autoComplete="username"
                autoCorrect="off"
                autoCapitalize="none"
                spellCheck={false}
                required
                aria-invalid={emailInvalid ? 'true' : undefined}
                className="input-control"
                value={email}
                onBlur={() => setTouched((t) => ({ ...t, email: true }))}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@company.com"
              />
            </div>

            <div className="field">
              <label htmlFor="auth-password">Password *</label>
              <div className="password-row">
                <input
                  id="auth-password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete={isRegister ? 'new-password' : 'current-password'}
                  required
                  minLength={isRegister ? 8 : 1}
                  aria-invalid={passInvalid ? 'true' : undefined}
                  aria-describedby={isRegister ? 'auth-pass-hint' : undefined}
                  className="input-control"
                  value={password}
                  onBlur={() => setTouched((t) => ({ ...t, password: true }))}
                  onChange={(e) => setPassword(e.target.value)}
                />
                <button
                  type="button"
                  className="btn"
                  aria-pressed={showPassword}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  onClick={() => setShowPassword((v) => !v)}
                >
                  {showPassword ? <EyeOff size={16} aria-hidden="true" /> : <Eye size={16} aria-hidden="true" />}
                </button>
              </div>
              {isRegister && (
                <span id="auth-pass-hint" className="field-hint">
                  Minimum 8 characters. Hashed with scrypt on the server.
                </span>
              )}
            </div>

            {error && (
              <div className="callout negative" role="alert">
                {error}
              </div>
            )}

            <button type="submit" className="btn btn-primary" disabled={submitting} style={{ minBlockSize: '42px' }}>
              {isRegister ? <UserPlus size={16} aria-hidden="true" /> : <KeyRound size={16} aria-hidden="true" />}
              {submitting ? (isRegister ? 'Creating Account…' : 'Signing In…') : isRegister ? 'Register Account' : 'Sign In'}
            </button>
          </form>

          {!isRegister && (
            <div className="demo-accounts-box">
              <p style={{ margin: '0 0 0.45rem', fontSize: '0.78rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
                Seeded Local Demo Accounts (click to autofill):
              </p>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem' }}>
                {DEMO_ACCOUNTS.map((acc) => (
                  <button key={acc.email} type="button" className="btn" onClick={() => fillDemo(acc)}>
                    <Badge tone={acc.tone}>{acc.label}</Badge>
                    <span className="mono-num" style={{ fontSize: '0.75rem' }}>{acc.email}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          <div style={{ marginBlockStart: '1.1rem', paddingBlockStart: '0.9rem', borderBlockStart: '1px solid var(--border-subtle)', fontSize: '0.86rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <span style={{ color: 'var(--text-secondary)' }}>
              {isRegister ? 'Already have an account?' : 'Need an Analyst account?'}
            </span>
            <button
              type="button"
              className="btn"
              onClick={() => {
                setError('');
                onSwitchMode(isRegister ? 'login' : 'register');
              }}
            >
              {isRegister ? 'Back to Sign In' : 'Create Account'}
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}
