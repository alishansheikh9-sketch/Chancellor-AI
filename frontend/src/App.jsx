import React, { useState, useEffect, useRef } from 'react';
import {
  MessageSquare,
  Package,
  ShieldCheck,
  Search,
  Send,
  RefreshCw,
  CheckCircle,
  AlertTriangle,
  ShoppingBag,
  Sliders
} from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000';

export default function App() {
  const [activeTab, setActiveTab] = useState('chat'); // 'chat' | 'inventory' | 'staff'
  const [health, setHealth] = useState({ status: 'checking', products: 0 });

  // Chat State
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content:
        'Assalam-o-Alaikum! Welcome to Chancellor Electronics, Saddar Karachi.\nHow can I help you today? Feel free to ask about live prices, PTA status, battery health, or availability.',
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    },
  ]);
  const [inputQuery, setInputQuery] = useState('');
  const [isAsking, setIsAsking] = useState(false);
  const chatBottomRef = useRef(null);

  // Inventory State
  const [products, setProducts] = useState([]);
  const [loadingProducts, setLoadingProducts] = useState(false);
  const [brandFilter, setBrandFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [inStockOnly, setInStockOnly] = useState(false);
  const [searchFilter, setSearchFilter] = useState('');

  // Staff Portal State
  const [imeiInput, setImeiInput] = useState('');
  const [apiKeyInput, setApiKeyInput] = useState('chancellor-staff-key-2026');
  const [imeiResult, setImeiResult] = useState(null);
  const [imeiLoading, setImeiLoading] = useState(false);

  const [stockProductId, setStockProductId] = useState(1);
  const [stockChange, setStockChange] = useState(1);
  const [stockReason, setStockReason] = useState('Restock shipment');
  const [stockResult, setStockResult] = useState(null);
  const [stockLoading, setStockLoading] = useState(false);

  // Check backend health on mount
  useEffect(() => {
    checkHealth();
    fetchInventory();
  }, []);

  useEffect(() => {
    chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const checkHealth = async () => {
    try {
      const res = await fetch(`${API_BASE}/`);
      if (res.ok) {
        const data = await res.json();
        setHealth({ status: 'online', products: data.products });
      } else {
        setHealth({ status: 'offline', products: 0 });
      }
    } catch {
      setHealth({ status: 'offline', products: 0 });
    }
  };

  const fetchInventory = async () => {
    setLoadingProducts(true);
    try {
      let url = `${API_BASE}/inventory?`;
      if (brandFilter) url += `brand=${encodeURIComponent(brandFilter)}&`;
      if (categoryFilter) url += `category=${encodeURIComponent(categoryFilter)}&`;
      if (inStockOnly) url += `in_stock=true&`;

      const res = await fetch(url);
      if (res.ok) {
        const data = await res.json();
        setProducts(data.products || []);
      }
    } catch (err) {
      console.error('Failed to fetch inventory:', err);
    } finally {
      setLoadingProducts(false);
    }
  };

  const handleSendMessage = async (queryText) => {
    const q = queryText || inputQuery;
    if (!q.trim() || isAsking) return;

    const userMsg = {
      role: 'user',
      content: q,
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInputQuery('');
    setIsAsking(true);

    try {
      const res = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: q }),
      });

      if (res.ok) {
        const data = await res.json();
        setMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: data.answer,
            time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          },
        ]);
      } else {
        throw new Error('API returned error');
      }
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: 'Maazrat! Could not connect to the backend server. Please verify FastAPI is running on port 8000.',
          time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
    } finally {
      setIsAsking(false);
    }
  };

  const handleImeiCheck = async (e) => {
    e.preventDefault();
    if (!imeiInput.trim()) return;
    setImeiLoading(true);
    setImeiResult(null);

    try {
      const res = await fetch(`${API_BASE}/imei/check`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-API-Key': apiKeyInput,
        },
        body: JSON.stringify({ imei_number: imeiInput.trim() }),
      });

      const data = await res.json();
      if (res.ok) {
        setImeiResult({ success: true, ...data });
      } else {
        setImeiResult({ success: false, error: data.detail || 'Access Denied / Not Found' });
      }
    } catch (err) {
      setImeiResult({ success: false, error: err.message });
    } finally {
      setImeiLoading(false);
    }
  };

  const handleStockUpdate = async (e) => {
    e.preventDefault();
    setStockLoading(true);
    setStockResult(null);

    try {
      const res = await fetch(`${API_BASE}/inventory/stock`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          product_id: Number(stockProductId),
          change: Number(stockChange),
          reason: stockReason,
        }),
      });

      const data = await res.json();
      if (res.ok) {
        setStockResult({ success: true, ...data });
        fetchInventory(); // refresh list
      } else {
        setStockResult({ success: false, error: data.detail || 'Update Failed' });
      }
    } catch (err) {
      setStockResult({ success: false, error: err.message });
    } finally {
      setStockLoading(false);
    }
  };

  const filteredProducts = products.filter((p) => {
    if (!searchFilter) return true;
    const term = searchFilter.toLowerCase();
    return (
      p.brand.toLowerCase().includes(term) ||
      p.model.toLowerCase().includes(term) ||
      (p.variant && p.variant.toLowerCase().includes(term))
    );
  });

  return (
    <div className="app-container">
      {/* App Header */}
      <header className="app-header">
        <div className="brand-wrapper">
          <div className="brand-logo">C</div>
          <div>
            <h1 className="brand-title">Chancellor AI</h1>
            <p className="brand-sub">Chancellor Electronics • Saddar Mobile Market, Karachi</p>
          </div>
        </div>

        <div className="filter-group">
          <div className={`status-badge ${health.status === 'online' ? '' : 'error'}`}>
            <span className="status-dot"></span>
            <span>
              {health.status === 'online'
                ? `Backend Online (${health.products} products)`
                : 'Backend Disconnected'}
            </span>
          </div>
          <button
            onClick={() => {
              checkHealth();
              fetchInventory();
            }}
            className="quick-btn"
            title="Refresh status"
          >
            <RefreshCw size={14} />
          </button>
        </div>
      </header>

      {/* Modern-web-guidance compliant tablist */}
      <nav className="tabs-nav" role="tablist" aria-label="Chancellor AI Management Sections">
        <button
          type="button"
          role="tab"
          id="chat-tab"
          aria-selected={activeTab === 'chat'}
          className="tab-btn"
          onClick={() => setActiveTab('chat')}
        >
          <MessageSquare size={16} />
          AI Customer Assistant
        </button>
        <button
          type="button"
          role="tab"
          id="inventory-tab"
          aria-selected={activeTab === 'inventory'}
          className="tab-btn"
          onClick={() => {
            setActiveTab('inventory');
            fetchInventory();
          }}
        >
          <Package size={16} />
          Live Inventory ({products.length})
        </button>
        <button
          type="button"
          role="tab"
          id="staff-tab"
          aria-selected={activeTab === 'staff'}
          className="tab-btn"
          onClick={() => setActiveTab('staff')}
        >
          <ShieldCheck size={16} />
          Staff Portal & IMEI
        </button>
      </nav>

      {/* Tab Panels */}
      {/* 1. CHAT TAB */}
      <div
        role="tabpanel"
        id="chat-panel"
        aria-labelledby="chat-tab"
        className="tab-panel"
        hidden={activeTab !== 'chat'}
      >
        <div className="chat-container">
          <div className="chat-messages">
            {messages.map((m, idx) => (
              <div key={idx} className={`message-bubble ${m.role}`}>
                <div className="message-header">
                  <span>{m.role === 'user' ? 'Customer' : 'Chancellor AI'}</span>
                  <span>{m.time}</span>
                </div>
                <div style={{ whiteSpace: 'pre-wrap' }}>{m.content}</div>
              </div>
            ))}
            {isAsking && (
              <div className="message-bubble assistant">
                <div className="message-header">Chancellor AI</div>
                <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                  <span>Retrieving from inventory & reasoning...</span>
                </div>
              </div>
            )}
            <div ref={chatBottomRef} />
          </div>

          {/* Quick Prompts */}
          <div className="quick-prompts">
            <span style={{ fontSize: '0.75rem', color: '#64748b', alignSelf: 'center' }}>Try:</span>
            {[
              'iPhone 15 Pro Max price?',
              'Used iPhone 14 Pro battery health?',
              'Samsung phones under 50,000?',
              'Do you have out-of-stock items?',
              'Compare S24 Ultra & S23 Ultra',
              'Non-PTA vs JV iPhone 13 difference?',
            ].map((qp, i) => (
              <button key={i} className="quick-btn" onClick={() => handleSendMessage(qp)}>
                {qp}
              </button>
            ))}
          </div>

          {/* Input Bar */}
          <form
            className="chat-input-bar"
            onSubmit={(e) => {
              e.preventDefault();
              handleSendMessage();
            }}
          >
            <input
              type="text"
              className="chat-input"
              placeholder="Ask about prices, warranty, condition, battery health, PTA status..."
              value={inputQuery}
              onChange={(e) => setInputQuery(e.target.value)}
            />
            <button type="submit" className="chat-send-btn" disabled={isAsking || !inputQuery.trim()}>
              <Send size={16} />
              Ask
            </button>
          </form>
        </div>
      </div>

      {/* 2. INVENTORY TAB */}
      <div
        role="tabpanel"
        id="inventory-panel"
        aria-labelledby="inventory-tab"
        className="tab-panel"
        hidden={activeTab !== 'inventory'}
      >
        <div className="inventory-controls">
          <div className="filter-group">
            <div style={{ position: 'relative' }}>
              <input
                type="text"
                placeholder="Search model, brand..."
                className="input-control"
                value={searchFilter}
                onChange={(e) => setSearchFilter(e.target.value)}
                style={{ paddingLeft: '2rem' }}
              />
              <Search size={14} style={{ position: 'absolute', left: '0.7rem', top: '0.7rem', color: '#64748b' }} />
            </div>

            <select
              className="select-control"
              value={brandFilter}
              onChange={(e) => {
                setBrandFilter(e.target.value);
              }}
            >
              <option value="">All Brands</option>
              <option value="Apple">Apple</option>
              <option value="Samsung">Samsung</option>
              <option value="Google">Google</option>
              <option value="Xiaomi">Xiaomi</option>
              <option value="Redmi">Redmi</option>
              <option value="Anker">Anker</option>
            </select>

            <select
              className="select-control"
              value={categoryFilter}
              onChange={(e) => {
                setCategoryFilter(e.target.value);
              }}
            >
              <option value="">All Categories</option>
              <option value="Mobile">Mobile Phones</option>
              <option value="Earbuds">Earbuds & Audio</option>
              <option value="Smartwatch">Smartwatches</option>
              <option value="Charger">Chargers</option>
              <option value="Power Bank">Power Banks</option>
            </select>

            <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.875rem', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={inStockOnly}
                onChange={(e) => {
                  setInStockOnly(e.target.checked);
                }}
              />
              In Stock Only
            </label>

            <button onClick={fetchInventory} className="quick-btn" title="Apply Filters">
              <Sliders size={14} /> Filter
            </button>
          </div>

          <div style={{ fontSize: '0.85rem', color: '#94a3b8' }}>
            Showing {filteredProducts.length} of {products.length} items
          </div>
        </div>

        {/* Accessible Table Wrapper (modern-web-guidance compliance) */}
        <div tabIndex={0} role="region" aria-label="Products Inventory Table" className="table-wrapper">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Brand & Model</th>
                <th>Variant & Color</th>
                <th>Condition</th>
                <th>Battery</th>
                <th>PTA Status</th>
                <th>Warranty</th>
                <th>Price (PKR)</th>
                <th>Stock</th>
              </tr>
            </thead>
            <tbody>
              {filteredProducts.map((p) => {
                let ptaClass = 'badge-pta';
                if (p.pta_status === 'Non-PTA') ptaClass = 'badge-nonpta';
                else if (p.pta_status === 'CPID Approved') ptaClass = 'badge-cpid';
                else if (p.pta_status === 'JV (Gevey)') ptaClass = 'badge-jv';

                return (
                  <tr key={p.id}>
                    <td>#{p.id}</td>
                    <td style={{ fontWeight: 600, color: '#f1f5f9' }}>
                      {p.brand} {p.model}
                    </td>
                    <td>
                      {p.variant} • {p.color}
                    </td>
                    <td>{p.condition}</td>
                    <td>
                      {p.battery_health && p.battery_health !== 'N/A' ? (
                        <span style={{ color: '#38bdf8', fontWeight: 600 }}>{p.battery_health}</span>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td>
                      {p.pta_status && p.pta_status !== 'N/A' ? (
                        <span className={`badge ${ptaClass}`}>{p.pta_status}</span>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td style={{ fontSize: '0.8rem' }}>{p.warranty}</td>
                    <td style={{ fontWeight: 700, color: '#34d399' }}>Rs. {p.price?.toLocaleString()}</td>
                    <td>
                      {p.stock === 0 ? (
                        <span className="badge badge-stock-zero">Out of Stock</span>
                      ) : (
                        <span className="badge badge-stock-ok">{p.stock} units</span>
                      )}
                    </td>
                  </tr>
                );
              })}
              {filteredProducts.length === 0 && (
                <tr>
                  <td colSpan={9} style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>
                    {loadingProducts ? 'Loading inventory data...' : 'No products found matching filters.'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* 3. STAFF TAB */}
      <div
        role="tabpanel"
        id="staff-panel"
        aria-labelledby="staff-tab"
        className="tab-panel"
        hidden={activeTab !== 'staff'}
      >
        <div className="staff-grid">
          {/* IMEI Lookup */}
          <div className="card">
            <h2 className="card-title">
              <ShieldCheck size={20} color="#38bdf8" />
              Restricted IMEI Lookup
            </h2>
            <p style={{ fontSize: '0.8rem', color: '#94a3b8', marginBottom: '1rem' }}>
              Compliant with Phase 5 privacy architecture — IMEI queries require staff authentication and are never
              exposed to RAG / public chat.
            </p>

            <form onSubmit={handleImeiCheck}>
              <div className="form-group">
                <label className="form-label">Staff API Key</label>
                <input
                  type="password"
                  className="input-control"
                  style={{ width: '100%' }}
                  value={apiKeyInput}
                  onChange={(e) => setApiKeyInput(e.target.value)}
                  placeholder="Enter X-API-Key..."
                />
              </div>

              <div className="form-group">
                <label className="form-label">IMEI Number (15 Digits)</label>
                <input
                  type="text"
                  className="input-control"
                  style={{ width: '100%' }}
                  value={imeiInput}
                  onChange={(e) => setImeiInput(e.target.value)}
                  placeholder="e.g. 352099001761481"
                />
              </div>

              <button type="submit" className="btn-primary" disabled={imeiLoading || !imeiInput}>
                {imeiLoading ? 'Checking...' : 'Check IMEI Status'}
              </button>
            </form>

            {imeiResult && (
              <div className="result-box">
                {imeiResult.success ? (
                  <div>
                    <div style={{ color: '#34d399', fontWeight: 600 }}>Status: {imeiResult.status.toUpperCase()}</div>
                    <div>Product: {imeiResult.product || 'Unassigned'}</div>
                    <div style={{ color: '#94a3b8', fontSize: '0.75rem' }}>IMEI: {imeiResult.imei_number}</div>
                  </div>
                ) : (
                  <div style={{ color: '#f87171' }}>
                    <AlertTriangle size={14} style={{ display: 'inline', marginRight: '4px' }} />
                    {imeiResult.error}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Quick Stock Management */}
          <div className="card">
            <h2 className="card-title">
              <ShoppingBag size={20} color="#34d399" />
              Quick Stock Update
            </h2>
            <p style={{ fontSize: '0.8rem', color: '#94a3b8', marginBottom: '1rem' }}>
              Adjust shop inventory with automated audit trail logging in SQLite/SQL Server.
            </p>

            <form onSubmit={handleStockUpdate}>
              <div className="form-group">
                <label className="form-label">Select Product</label>
                <select
                  className="select-control"
                  style={{ width: '100%' }}
                  value={stockProductId}
                  onChange={(e) => setStockProductId(e.target.value)}
                >
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>
                      #{p.id} - {p.brand} {p.model} ({p.variant}) [Current: {p.stock}]
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Stock Change (+N to add, -N to deduct)</label>
                <input
                  type="number"
                  className="input-control"
                  style={{ width: '100%' }}
                  value={stockChange}
                  onChange={(e) => setStockChange(e.target.value)}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Audit Reason</label>
                <input
                  type="text"
                  className="input-control"
                  style={{ width: '100%' }}
                  value={stockReason}
                  onChange={(e) => setStockReason(e.target.value)}
                  placeholder="e.g. Supplier delivery, Sold offline, Return"
                />
              </div>

              <button type="submit" className="btn-primary" disabled={stockLoading}>
                {stockLoading ? 'Updating...' : 'Update Stock & Log'}
              </button>
            </form>

            {stockResult && (
              <div className="result-box">
                {stockResult.success ? (
                  <div style={{ color: '#34d399' }}>
                    <CheckCircle size={14} style={{ display: 'inline', marginRight: '4px' }} />
                    Stock updated! New balance: <strong>{stockResult.new_stock} units</strong>.
                  </div>
                ) : (
                  <div style={{ color: '#f87171' }}>
                    <AlertTriangle size={14} style={{ display: 'inline', marginRight: '4px' }} />
                    {stockResult.error}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
