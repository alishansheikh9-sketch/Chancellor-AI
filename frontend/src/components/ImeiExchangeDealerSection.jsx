import React, { useEffect, useState } from 'react';
import { AlertTriangle, ArrowLeftRight, Building2, CheckCircle, RefreshCw, ShieldCheck, UserPlus } from 'lucide-react';
import { api } from '../api/client';

export function ImeiManagementSection({ products, userRole }) {
  const canSeeHistory = userRole === 'ADMIN' || userRole === 'MANAGER';

  const [lookupImei, setLookupImei] = useState('');
  const [lookupResult, setLookupResult] = useState(null);
  const [lookupError, setLookupError] = useState('');
  const [lookupLoading, setLookupLoading] = useState(false);

  const [regProductId, setRegProductId] = useState(products[0]?.id || 1);
  const [regImei, setRegImei] = useState('');
  const [regStatus, setRegStatus] = useState('available');
  const [regResult, setRegResult] = useState(null);
  const [regError, setRegError] = useState('');
  const [regLoading, setRegLoading] = useState(false);

  const [history, setHistory] = useState([]);
  const [historyFilter, setHistoryFilter] = useState('');
  const [historyError, setHistoryError] = useState('');

  const loadHistory = async () => {
    if (!canSeeHistory) return;
    setHistoryError('');
    try {
      const data = await api.imeiHistory(historyFilter);
      setHistory(data.records || []);
    } catch (err) {
      setHistoryError(err.message);
    }
  };

  useEffect(() => {
    loadHistory();
  }, [userRole, historyFilter]);

  const handleLookup = async (e) => {
    e.preventDefault();
    setLookupError('');
    setLookupResult(null);
    if (!/^\d{15,17}$/.test(lookupImei.trim())) {
      setLookupError('IMEI must be 15 to 17 digits.');
      return;
    }
    setLookupLoading(true);
    try {
      const res = await api.checkImei(lookupImei.trim());
      setLookupResult(res);
    } catch (err) {
      setLookupError(err.message);
    } finally {
      setLookupLoading(false);
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setRegError('');
    setRegResult(null);
    if (!/^\d{15,17}$/.test(regImei.trim())) {
      setRegError('IMEI must be 15 to 17 digits.');
      return;
    }
    setRegLoading(true);
    try {
      const res = await api.registerImei({
        product_id: Number(regProductId),
        imei_number: regImei.trim(),
        status: regStatus,
      });
      setRegResult(res);
      setRegImei('');
      await loadHistory();
    } catch (err) {
      setRegError(err.message);
    } finally {
      setRegLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <div className="staff-grid">
        {/* IMEI Lookup */}
        <div className="card">
          <h2 className="card-title">
            <ShieldCheck size={20} color="#38bdf8" />
            IMEI Lookup
          </h2>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Backend enforces role-based masking (full IMEI for ADMIN only; masked for MANAGER/STAFF).
          </p>
          {lookupError && (
            <div className="alert-banner error" role="status" aria-live="polite" style={{ marginBottom: '0.8rem' }}>
              <AlertTriangle size={14} /> <span>{lookupError}</span>
            </div>
          )}
          <form onSubmit={handleLookup}>
            <div className="form-group">
              <label className="form-label" htmlFor="imei-lookup-in">IMEI Number (15–17 digits)</label>
              <input
                id="imei-lookup-in"
                type="text"
                inputMode="numeric"
                className="input-control full"
                value={lookupImei}
                onChange={(e) => setLookupImei(e.target.value)}
                placeholder="e.g. 990000000001001"
              />
            </div>
            <button type="submit" className="btn-primary" disabled={lookupLoading || !lookupImei.trim()}>
              {lookupLoading ? 'Checking...' : 'Check IMEI Status'}
            </button>
          </form>
          {lookupResult && (
            <div className="result-box" role="status" aria-live="polite">
              <div style={{ fontWeight: 700, color: lookupResult.status === 'not_found' ? '#f59e0b' : '#34d399' }}>
                Status: {lookupResult.status.toUpperCase()}
              </div>
              <div>IMEI: {lookupResult.imei_number}</div>
              <div>Product: {lookupResult.product || 'Unassigned'}</div>
              {lookupResult.sale_id && <div>Linked Sale: #{lookupResult.sale_id}</div>}
            </div>
          )}
        </div>

        {/* IMEI Registration */}
        <div className="card">
          <h2 className="card-title">
            <ShieldCheck size={20} color="#34d399" />
            Register New IMEI
          </h2>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Associate a device IMEI with a product. Duplicate IMEIs are rejected by the backend.
          </p>
          {regError && (
            <div className="alert-banner error" role="status" aria-live="polite" style={{ marginBottom: '0.8rem' }}>
              <AlertTriangle size={14} /> <span>{regError}</span>
            </div>
          )}
          <form onSubmit={handleRegister}>
            <div className="form-group">
              <label className="form-label" htmlFor="imei-reg-prod">Product</label>
              <select
                id="imei-reg-prod"
                className="select-control full"
                value={regProductId}
                onChange={(e) => setRegProductId(e.target.value)}
              >
                {products.map((p) => (
                  <option key={p.id} value={p.id}>
                    #{p.id} — {p.brand} {p.model} ({p.variant || 'Std'})
                  </option>
                ))}
              </select>
            </div>
            <div className="form-grid-2">
              <div className="form-group">
                <label className="form-label" htmlFor="imei-reg-num">IMEI Number *</label>
                <input
                  id="imei-reg-num"
                  type="text"
                  inputMode="numeric"
                  required
                  className="input-control full"
                  value={regImei}
                  onChange={(e) => setRegImei(e.target.value)}
                  placeholder="15-17 digits"
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="imei-reg-st">Initial Status</label>
                <select
                  id="imei-reg-st"
                  className="select-control full"
                  value={regStatus}
                  onChange={(e) => setRegStatus(e.target.value)}
                >
                  <option value="available">Available</option>
                  <option value="reserved">Reserved</option>
                </select>
              </div>
            </div>
            <button type="submit" className="btn-primary" disabled={regLoading}>
              {regLoading ? 'Registering...' : 'Register IMEI'}
            </button>
          </form>
          {regResult && (
            <div className="result-box" role="status" aria-live="polite">
              <div style={{ color: '#34d399', fontWeight: 700 }}>
                <CheckCircle size={14} style={{ display: 'inline', marginRight: '5px' }} />
                Registered IMEI #{regResult.id}
              </div>
              <div>{regResult.imei_number} • {regResult.product} ({regResult.status})</div>
            </div>
          )}
        </div>
      </div>

      {/* IMEI History (ADMIN / MANAGER) */}
      {canSeeHistory && (
        <div className="card">
          <div className="inventory-controls" style={{ marginBottom: '1rem' }}>
            <h3 className="card-title">IMEI Registry History ({history.length})</h3>
            <div className="filter-group">
              <select
                aria-label="Filter IMEI status"
                className="select-control"
                value={historyFilter}
                onChange={(e) => setHistoryFilter(e.target.value)}
              >
                <option value="">All Statuses</option>
                <option value="available">Available</option>
                <option value="reserved">Reserved</option>
                <option value="sold">Sold</option>
                <option value="returned">Returned</option>
              </select>
              <button type="button" className="quick-btn" onClick={loadHistory}>
                <RefreshCw size={13} /> Refresh
              </button>
            </div>
          </div>
          {historyError && (
            <div className="alert-banner error" role="status" aria-live="polite">
              <AlertTriangle size={14} /> <span>{historyError}</span>
            </div>
          )}
          <div tabIndex={0} role="region" aria-label="IMEI History Table" className="table-wrapper" style={{ maxBlockSize: '340px' }}>
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Product ID</th>
                  <th>IMEI</th>
                  <th>Status</th>
                  <th>Sale ID</th>
                  <th>Registered</th>
                </tr>
              </thead>
              <tbody>
                {history.map((r) => (
                  <tr key={r.id}>
                    <td>#{r.id}</td>
                    <td>#{r.product_id}</td>
                    <td>{r.imei_number}</td>
                    <td><span className="badge badge-cpid">{r.status}</span></td>
                    <td>{r.sale_id ? `#${r.sale_id}` : '—'}</td>
                    <td style={{ fontSize: '0.78rem' }}>{r.registered_at ? new Date(r.registered_at).toLocaleString() : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

export function ExchangesSection({ products, onExchangeCompleted }) {
  const [oldProductId, setOldProductId] = useState(products[0]?.id || 1);
  const [oldImei, setOldImei] = useState('');
  const [oldTradeValue, setOldTradeValue] = useState('');
  const [newProductId, setNewProductId] = useState(products[1]?.id || products[0]?.id || 1);
  const [newImei, setNewImei] = useState('');
  const [newSalePrice, setNewSalePrice] = useState(String(products[1]?.price || 0));
  const [paymentMethod, setPaymentMethod] = useState('cash');
  const [customerName, setCustomerName] = useState('');
  const [notes, setNotes] = useState('');

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const [exchanges, setExchanges] = useState([]);

  const loadExchanges = async () => {
    try {
      const data = await api.listExchanges();
      setExchanges(data.exchanges || []);
    } catch {
      // Ignore initial load error if unauthenticated
    }
  };

  useEffect(() => {
    loadExchanges();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setResult(null);
    setSubmitting(true);
    try {
      const res = await api.createExchange({
        old_product_id: Number(oldProductId),
        old_imei: oldImei.trim() || null,
        old_trade_value: Number(oldTradeValue),
        new_product_id: Number(newProductId),
        new_imei: newImei.trim() || null,
        new_sale_price: Number(newSalePrice),
        payment_method: paymentMethod,
        customer_name: customerName.trim() || null,
        notes: notes.trim() || null,
      });
      setResult(res);
      setOldImei('');
      setNewImei('');
      await loadExchanges();
      await onExchangeCompleted();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="staff-grid">
      <div className="card">
        <h2 className="card-title">
          <ArrowLeftRight size={20} color="#38bdf8" />
          Record Exchange / Return
        </h2>
        <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
          Backend computes net difference and atomically updates old/new stock and IMEIs.
        </p>
        {error && (
          <div className="alert-banner error" role="status" aria-live="polite" style={{ marginBottom: '1rem' }}>
            <AlertTriangle size={14} /> <span>{error}</span>
          </div>
        )}
        <form onSubmit={handleSubmit}>
          <div className="form-grid-2">
            <div className="form-group">
              <label className="form-label" htmlFor="exc-old-p">Old Device (Returned) *</label>
              <select id="exc-old-p" className="select-control full" value={oldProductId} onChange={(e) => setOldProductId(e.target.value)}>
                {products.map((p) => (
                  <option key={p.id} value={p.id}>#{p.id} {p.brand} {p.model}</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="exc-old-val">Old Trade-In Value (PKR) *</label>
              <input id="exc-old-val" type="number" min="0" required className="input-control full" value={oldTradeValue} onChange={(e) => setOldTradeValue(e.target.value)} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="exc-old-imei">Old IMEI (Optional)</label>
              <input id="exc-old-imei" type="text" className="input-control full" value={oldImei} onChange={(e) => setOldImei(e.target.value)} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="exc-pay">Payment Method</label>
              <select id="exc-pay" className="select-control full" value={paymentMethod} onChange={(e) => setPaymentMethod(e.target.value)}>
                <option value="cash">Cash</option>
                <option value="bank_transfer">Bank Transfer</option>
                <option value="card">Card</option>
                <option value="easypaisa">Easypaisa</option>
                <option value="jazzcash">JazzCash</option>
              </select>
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="exc-new-p">New Device (Sold) *</label>
              <select
                id="exc-new-p"
                className="select-control full"
                value={newProductId}
                onChange={(e) => {
                  setNewProductId(e.target.value);
                  const found = products.find((x) => String(x.id) === String(e.target.value));
                  if (found) setNewSalePrice(String(found.price));
                }}
              >
                {products.map((p) => (
                  <option key={p.id} value={p.id}>#{p.id} {p.brand} {p.model} [Stock: {p.stock}]</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="exc-new-val">New Sale Price (PKR) *</label>
              <input id="exc-new-val" type="number" min="0" required className="input-control full" value={newSalePrice} onChange={(e) => setNewSalePrice(e.target.value)} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="exc-new-imei">New IMEI (Optional)</label>
              <input id="exc-new-imei" type="text" className="input-control full" value={newImei} onChange={(e) => setNewImei(e.target.value)} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="exc-cust">Customer Name</label>
              <input id="exc-cust" type="text" className="input-control full" value={customerName} onChange={(e) => setCustomerName(e.target.value)} />
            </div>
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="exc-notes">Notes</label>
            <input id="exc-notes" type="text" className="input-control full" value={notes} onChange={(e) => setNotes(e.target.value)} />
          </div>
          <button type="submit" className="btn-primary" disabled={submitting}>
            {submitting ? 'Recording Exchange...' : 'Submit Exchange'}
          </button>
        </form>
        {result && (
          <div className="result-box" role="status" aria-live="polite">
            <div style={{ color: '#34d399', fontWeight: 700 }}>
              Exchange {result.reference_code} Recorded!
            </div>
            <div>
              Difference: <strong>Rs. {Math.abs(result.difference_amount).toLocaleString()} PKR</strong> ({result.payment_direction.replace('_', ' ')})
            </div>
          </div>
        )}
      </div>

      <div className="card">
        <div className="inventory-controls" style={{ marginBottom: '1rem' }}>
          <h2 className="card-title">Exchange History ({exchanges.length})</h2>
          <button type="button" className="quick-btn" onClick={loadExchanges}>
            <RefreshCw size={13} /> Refresh
          </button>
        </div>
        <div tabIndex={0} role="region" aria-label="Exchange History" className="table-wrapper" style={{ maxBlockSize: '420px' }}>
          <table>
            <thead>
              <tr>
                <th>Ref</th>
                <th>Old → New</th>
                <th>Diff (PKR)</th>
                <th>Date</th>
              </tr>
            </thead>
            <tbody>
              {exchanges.map((ex) => (
                <tr key={ex.exchange_id}>
                  <td>{ex.reference_code}</td>
                  <td>#{ex.old_product_id} → #{ex.new_product_id}</td>
                  <td style={{ fontWeight: 600 }}>Rs. {Number(ex.difference_amount).toLocaleString()}</td>
                  <td style={{ fontSize: '0.78rem' }}>{ex.created_at ? new Date(ex.created_at).toLocaleString() : '—'}</td>
                </tr>
              ))}
              {exchanges.length === 0 && (
                <tr>
                  <td colSpan={4} style={{ textAlign: 'center', padding: '1.5rem', color: 'var(--text-muted)' }}>
                    No exchanges recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function DealersReadOnlySection() {
  const [dealers, setDealers] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await api.listDealers();
      setDealers(data.dealers || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="card">
      <div className="inventory-controls" style={{ marginBottom: '1rem' }}>
        <div>
          <h2 className="card-title">
            <Building2 size={20} color="#38bdf8" />
            Dealer Ledger Overview (Read-Only)
          </h2>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
            Connected to <code>GET /admin/dealers</code>. Adding purchases or recording dealer payments is deferred in backend Phase 12.
          </p>
        </div>
        <button type="button" className="quick-btn" onClick={load} disabled={loading}>
          <RefreshCw size={13} /> Refresh
        </button>
      </div>
      {error && (
        <div className="alert-banner error" role="status" aria-live="polite" style={{ marginBottom: '1rem' }}>
          <AlertTriangle size={14} /> <span>{error}</span>
        </div>
      )}
      <div tabIndex={0} role="region" aria-label="Dealer Ledger Overview" className="table-wrapper">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Dealer Name</th>
              <th>Market Area</th>
              <th>Purchases (PKR)</th>
              <th>Payments (PKR)</th>
              <th>Outstanding Balance</th>
            </tr>
          </thead>
          <tbody>
            {dealers.map((d) => (
              <tr key={d.id}>
                <td>#{d.id}</td>
                <td style={{ fontWeight: 600 }}>{d.name}</td>
                <td>{d.market_area}</td>
                <td>Rs. {Number(d.total_purchases_pkr).toLocaleString()}</td>
                <td>Rs. {Number(d.total_payments_pkr).toLocaleString()}</td>
                <td style={{ fontWeight: 700, color: d.outstanding_balance_pkr > 0 ? '#f59e0b' : '#34d399' }}>
                  Rs. {Number(d.outstanding_balance_pkr).toLocaleString()}
                </td>
              </tr>
            ))}
            {dealers.length === 0 && (
              <tr>
                <td colSpan={6} style={{ textAlign: 'center', padding: '1.5rem', color: 'var(--text-muted)' }}>
                  {loading ? 'Loading dealers...' : 'No dealers found.'}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function StaffAdminSection() {
  const [users, setUsers] = useState([]);
  const [username, setUsername] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState('STAFF');
  const [msg, setMsg] = useState(null);
  const [loading, setLoading] = useState(false);

  const loadUsers = async () => {
    try {
      const list = await api.listUsers();
      setUsers(Array.isArray(list) ? list : []);
    } catch (err) {
      setMsg({ type: 'error', text: err.message });
    }
  };

  useEffect(() => {
    loadUsers();
  }, []);

  const handleRegister = async (e) => {
    e.preventDefault();
    setMsg(null);
    setLoading(true);
    try {
      const created = await api.registerStaff({
        username: username.trim(),
        full_name: fullName.trim(),
        password,
        role,
      });
      setMsg({ type: 'success', text: `Created ${created.role} user @${created.username}.` });
      setUsername('');
      setFullName('');
      setPassword('');
      await loadUsers();
    } catch (err) {
      setMsg({ type: 'error', text: err.message });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="staff-grid">
      <div className="card">
        <h2 className="card-title">
          <UserPlus size={20} color="#34d399" />
          Register Staff Account (ADMIN)
        </h2>
        {msg && (
          <div className={`alert-banner ${msg.type}`} role="status" aria-live="polite" style={{ marginBottom: '1rem' }}>
            {msg.type === 'success' ? <CheckCircle size={14} /> : <AlertTriangle size={14} />}
            <span>{msg.text}</span>
          </div>
        )}
        <form onSubmit={handleRegister}>
          <div className="form-group">
            <label className="form-label" htmlFor="reg-u">Username *</label>
            <input id="reg-u" minLength={3} required className="input-control full" value={username} onChange={(e) => setUsername(e.target.value)} />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="reg-fn">Full Name *</label>
            <input id="reg-fn" minLength={2} required className="input-control full" value={fullName} onChange={(e) => setFullName(e.target.value)} />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="reg-pw">Password (min 8 chars) *</label>
            <input id="reg-pw" type="password" minLength={8} required className="input-control full" value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="reg-role">Role</label>
            <select id="reg-role" className="select-control full" value={role} onChange={(e) => setRole(e.target.value)}>
              <option value="STAFF">STAFF</option>
              <option value="MANAGER">MANAGER</option>
              <option value="VIEWER">VIEWER</option>
              <option value="ADMIN">ADMIN</option>
            </select>
          </div>
          <button type="submit" className="btn-primary" disabled={loading}>
            {loading ? 'Creating...' : 'Create Staff Account'}
          </button>
        </form>
      </div>

      <div className="card">
        <h2 className="card-title">Staff Directory ({users.length})</h2>
        <div tabIndex={0} role="region" aria-label="Staff Users Table" className="table-wrapper">
          <table style={{ fontSize: '0.84rem' }}>
            <thead>
              <tr>
                <th>User</th>
                <th>Name</th>
                <th>Role</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id}>
                  <td><strong>@{u.username}</strong> <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>#{u.id}</span></td>
                  <td>{u.full_name}</td>
                  <td><span className="badge badge-cpid">{u.role}</span></td>
                  <td>{u.is_active ? 'Active' : 'Inactive'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
