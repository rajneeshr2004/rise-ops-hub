import { useEffect, useState } from 'react';
import './AuthGate.css';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
const TOKEN_KEY = 'rise_admin_access_token';

export default function AuthGate({ children }) {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) || '');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [adminName, setAdminName] = useState('');
  const [checking, setChecking] = useState(Boolean(token));
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;

    if (!token) {
      setChecking(false);
      return () => { active = false; };
    }

    setChecking(true);
    fetch(`${API_BASE}/api/auth/me`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async (response) => {
        const body = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(body.detail || 'Your administrator session has expired.');
        return body;
      })
      .then((body) => {
        if (active) {
          setAdminName(body.username || 'Administrator');
          setError('');
        }
      })
      .catch((requestError) => {
        if (active) {
          sessionStorage.removeItem(TOKEN_KEY);
          setToken('');
          setAdminName('');
          setError(requestError.message || 'Please sign in again.');
        }
      })
      .finally(() => {
        if (active) setChecking(false);
      });

    return () => { active = false; };
  }, [token]);

  async function handleLogin(event) {
    event.preventDefault();
    setSubmitting(true);
    setError('');

    try {
      const response = await fetch(`${API_BASE}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(body.detail || `Login failed (${response.status}).`);

      sessionStorage.setItem(TOKEN_KEY, body.access_token);
      setPassword('');
      setAdminName(body.username || username);
      setToken(body.access_token);
    } catch (requestError) {
      setError(requestError.message || 'Unable to sign in. Check the backend connection.');
    } finally {
      setSubmitting(false);
    }
  }

  function handleLogout() {
    sessionStorage.removeItem(TOKEN_KEY);
    setToken('');
    setAdminName('');
    setPassword('');
    setError('You have been signed out.');
  }

  if (checking) {
    return <div className="auth-loading"><div className="auth-spinner" />Checking administrator session…</div>;
  }

  if (!token) {
    return (
      <main className="auth-page">
        <section className="auth-card">
          <div className="auth-brand"><span className="auth-brand-mark">r<span>.</span></span><div><strong>rise / ops</strong><small>STUDENT-MENTOR HUB</small></div></div>
          <div className="auth-eyebrow">SECURE WORKSPACE</div>
          <h1>Administrator sign in</h1>
          <p className="auth-intro">Sign in to access the RISE operations dashboard.</p>
          <form onSubmit={handleLogin} className="auth-form">
            <label>Username<input autoComplete="username" value={username} onChange={(event) => setUsername(event.target.value)} required /></label>
            <label>Password<input type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} required /></label>
            {error && <div className="auth-error" role="alert">{error}</div>}
            <button type="submit" disabled={submitting}>{submitting ? 'Signing in…' : 'Sign in to workspace'}</button>
          </form>
          <div className="auth-footnote">Independent portfolio prototype · Administrator access only</div>
        </section>
      </main>
    );
  }

  return (
    <div className="authenticated-shell">
      <div className="auth-session-bar">
        <span>Signed in as <strong>{adminName || 'Administrator'}</strong></span>
        <button type="button" onClick={handleLogout}>Log out</button>
      </div>
      {children}
    </div>
  );
}
