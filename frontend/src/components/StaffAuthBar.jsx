import React, { useEffect, useId, useRef, useState } from 'react';
import { AlertTriangle, CheckCircle, Eye, EyeOff, KeyRound, LogIn, LogOut, ShieldCheck } from 'lucide-react';
import { api } from '../api/client';

export function StaffLoginCard({ onLoginSuccess, notice }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!username.trim() || !password) {
      setError('Please enter both username and password.');
      return;
    }

    setLoading(true);
    try {
      const data = await api.login(username.trim(), password);
      setPassword('');
      onLoginSuccess(data);
    } catch (err) {
      setError(err.message || 'Login failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card" style={{ maxWidth: '460px', margin: '1rem auto' }}>
      <h2 className="card-title">
        <ShieldCheck size={20} color="#38bdf8" />
        Staff Portal Sign In
      </h2>
      <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginBottom: '1.25rem' }}>
        Sign in with your Chancellor Electronics staff credentials to access inventory mutations, sales recording,
        IMEI management, and role-permitted tools.
      </p>

      {notice && (
        <div className="alert-banner warning" role="status" aria-live="polite" style={{ marginBottom: '1rem' }}>
          <AlertTriangle size={15} />
          <span>{notice}</span>
        </div>
      )}

      {error && (
        <div className="alert-banner error" role="status" aria-live="polite" style={{ marginBottom: '1rem' }}>
          <AlertTriangle size={15} />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label className="form-label" htmlFor="login-username">Username</label>
          <input
            id="login-username"
            name="username"
            type="text"
            autoComplete="username"
            autoCapitalize="none"
            autoCorrect="off"
            spellCheck={false}
            required
            className="input-control full"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            placeholder="Enter staff username"
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="login-password">Password</label>
          <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
            <input
              id="login-password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              required
              className="input-control full"
              style={{ paddingRight: '2.6rem' }}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password"
            />
            <button
              type="button"
              className="password-toggle-btn"
              aria-pressed={showPassword}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              onClick={() => setShowPassword((v) => !v)}
            >
              {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
          </div>
        </div>

        <button type="submit" className="btn-primary" disabled={loading}>
          <LogIn size={16} />
          {loading ? 'Signing in...' : 'Sign In'}
        </button>
      </form>
    </div>
  );
}

export function StaffProfileBar({ user, onLogout }) {
  const [pwdOpen, setPwdOpen] = useState(false);
  const [currentPwd, setCurrentPwd] = useState('');
  const [newPwd, setNewPwd] = useState('');
  const [pwdMsg, setPwdMsg] = useState(null);
  const [saving, setSaving] = useState(false);

  const dlgRef = useRef(null);
  const titleId = useId();

  useEffect(() => {
    const dlg = dlgRef.current;
    if (!dlg) return;
    if (pwdOpen && !dlg.open) dlg.showModal();
    else if (!pwdOpen && dlg.open) dlg.close();
  }, [pwdOpen]);

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setPwdMsg(null);
    if (newPwd.length < 8) {
      setPwdMsg({ type: 'error', text: 'New password must be at least 8 characters.' });
      return;
    }
    setSaving(true);
    try {
      await api.changePassword(currentPwd, newPwd);
      setPwdMsg({ type: 'success', text: 'Password updated successfully.' });
      setCurrentPwd('');
      setNewPwd('');
    } catch (err) {
      setPwdMsg({ type: 'error', text: err.message });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="staff-profile-bar">
      <div className="filter-group">
        <ShieldCheck size={18} color="#38bdf8" />
        <div>
          <span style={{ fontWeight: 700, color: '#f8fafc' }}>{user.full_name}</span>
          <span style={{ color: 'var(--text-muted)', marginLeft: '0.5rem', fontSize: '0.85rem' }}>
            @{user.username}
          </span>
        </div>
        <span className="badge badge-cpid">{user.role}</span>
      </div>

      <div className="filter-group">
        <button
          type="button"
          className="quick-btn"
          onClick={() => {
            setPwdMsg(null);
            setPwdOpen(true);
          }}
        >
          <KeyRound size={13} /> Change Password
        </button>
        <button type="button" className="quick-btn danger-pill" onClick={onLogout}>
          <LogOut size={13} /> Logout
        </button>
      </div>

      <dialog
        ref={dlgRef}
        className="glass-dialog"
        aria-labelledby={titleId}
        onCancel={(e) => {
          e.preventDefault();
          setPwdOpen(false);
        }}
      >
        <form className="glass-dialog-body" onSubmit={handleChangePassword}>
          <h2 id={titleId} className="glass-dialog-title">Change Password</h2>
          {pwdMsg && (
            <div className={`alert-banner ${pwdMsg.type}`} role="status" aria-live="polite" style={{ marginBottom: '1rem' }}>
              {pwdMsg.type === 'success' ? <CheckCircle size={15} /> : <AlertTriangle size={15} />}
              <span>{pwdMsg.text}</span>
            </div>
          )}
          <div className="form-group">
            <label className="form-label" htmlFor="cur-pwd">Current Password</label>
            <input
              id="cur-pwd"
              type="password"
              autoComplete="current-password"
              required
              className="input-control full"
              value={currentPwd}
              onChange={(e) => setCurrentPwd(e.target.value)}
            />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="new-pwd">New Password (min 8 chars)</label>
            <input
              id="new-pwd"
              type="password"
              autoComplete="new-password"
              minLength={8}
              required
              className="input-control full"
              value={newPwd}
              onChange={(e) => setNewPwd(e.target.value)}
            />
          </div>
          <div className="glass-dialog-actions">
            <button type="button" className="btn-secondary" onClick={() => setPwdOpen(false)}>Close</button>
            <button type="submit" className="btn-primary" style={{ width: 'auto' }} disabled={saving}>
              {saving ? 'Updating...' : 'Update Password'}
            </button>
          </div>
        </form>
      </dialog>
    </div>
  );
}
