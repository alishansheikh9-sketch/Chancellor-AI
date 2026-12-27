import React, { useState, useEffect, useCallback } from 'react';
import { MessageSquare, Package, Shield, Sparkles } from 'lucide-react';
import {
  api,
  getStoredToken,
  setStoredToken,
  setUnauthorizedHandler,
} from './api/client';
import ChatPanel from './components/ChatPanel';
import InventoryPanel from './components/InventoryPanel';
import StaffPortal from './components/StaffPortal';

export function App() {
  const [activeTab, setActiveTab] = useState('chat');
  const [backendStatus, setBackendStatus] = useState(null);
  const [modelStatus, setModelStatus] = useState(null);

  const [user, setUser] = useState(null);
  const [authNotice, setAuthNotice] = useState('');

  const [products, setProducts] = useState([]);
  const [allProducts, setAllProducts] = useState([]);
  const [loadingProducts, setLoadingProducts] = useState(false);
  const [inventoryError, setInventoryError] = useState('');
  const [filters, setFilters] = useState({
    brand: '',
    category: '',
    inStock: false,
  });

  const handleLogout = useCallback((reason = '') => {
    setStoredToken('');
    setUser(null);
    if (reason) setAuthNotice(reason);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      handleLogout('Session expired or unauthorized. Please sign in again.');
    });
    return () => setUnauthorizedHandler(null);
  }, [handleLogout]);

  const loadHealthAndModel = useCallback(async () => {
    try {
      const [health, model] = await Promise.allSettled([
        api.health(),
        api.modelStatus(),
      ]);
      if (health.status === 'fulfilled') {
        setBackendStatus(health.value);
      } else {
        setBackendStatus({ status: 'unavailable' });
      }
      if (model.status === 'fulfilled') {
        setModelStatus(model.value);
      }
    } catch {
      setBackendStatus({ status: 'unavailable' });
    }
  }, []);

  const restoreSession = useCallback(async () => {
    const token = getStoredToken();
    if (!token) return;
    try {
      const profile = await api.me();
      setUser(profile);
      setAuthNotice('');
    } catch {
      setStoredToken('');
      setUser(null);
    }
  }, []);

  const loadInventory = useCallback(async () => {
    setLoadingProducts(true);
    setInventoryError('');
    try {
      const hasFilters = Boolean(filters.brand || filters.category || filters.inStock);
      const [filteredData, unfilteredData] = await Promise.all([
        api.listInventory(filters),
        hasFilters ? api.listInventory({}) : Promise.resolve(null),
      ]);
      const filteredItems = Array.isArray(filteredData)
        ? filteredData
        : Array.isArray(filteredData?.products)
          ? filteredData.products
          : [];
      const fullItems = unfilteredData
        ? (Array.isArray(unfilteredData)
            ? unfilteredData
            : Array.isArray(unfilteredData?.products)
              ? unfilteredData.products
              : filteredItems)
        : filteredItems;
      setProducts(filteredItems);
      setAllProducts(fullItems);
    } catch (err) {
      setInventoryError(err.message || 'Failed to load inventory.');
    } finally {
      setLoadingProducts(false);
    }
  }, [filters]);

  useEffect(() => {
    loadHealthAndModel();
    restoreSession();
  }, [loadHealthAndModel, restoreSession]);

  useEffect(() => {
    if (activeTab === 'inventory' || activeTab === 'staff') {
      loadInventory();
    }
  }, [activeTab, loadInventory]);

  const handleLoginSuccess = async (loginResponse) => {
    setAuthNotice('');
    try {
      const profile = await api.me();
      setUser(profile);
    } catch {
      setUser({
        username: loginResponse.username,
        role: loginResponse.role,
        full_name: loginResponse.full_name,
      });
    }
    loadInventory();
  };

  const healthBadgeText = (() => {
    if (!backendStatus) return 'Checking System...';
    if (backendStatus.status === 'unavailable') return 'Backend Offline';
    const productCount =
      backendStatus.database?.products_count ??
      backendStatus.products_count ??
      products.length;
    const base =
      backendStatus.status === 'healthy' || backendStatus.status === 'ok'
        ? `DB Online (${productCount} Items)`
        : `System ${backendStatus.status}`;
    if (modelStatus?.active_model) {
      return `${base} · ${modelStatus.active_model}`;
    }
    return base;
  })();

  const isHealthy =
    backendStatus &&
    (backendStatus.status === 'healthy' || backendStatus.status === 'ok');

  return (
    <div className="app-container">
      <header className="app-header">
        <div className="brand-title">
          <Sparkles size={26} color="#38bdf8" aria-hidden="true" />
          <h1>Chancellor AI</h1>
          <span className="brand-badge">Chancellor Electronics</span>
        </div>

        <nav className="tabs-nav" role="tablist" aria-label="Primary Navigation">
          <button
            type="button"
            role="tab"
            id="tab-chat"
            aria-selected={activeTab === 'chat'}
            aria-controls="panel-chat"
            className="tab-btn"
            onClick={() => setActiveTab('chat')}
          >
            <MessageSquare
              size={16}
              style={{ display: 'inline', marginRight: '6px', verticalAlign: '-3px' }}
              aria-hidden="true"
            />
            AI Assistant
          </button>
          <button
            type="button"
            role="tab"
            id="tab-inventory"
            aria-selected={activeTab === 'inventory'}
            aria-controls="panel-inventory"
            className="tab-btn"
            onClick={() => setActiveTab('inventory')}
          >
            <Package
              size={16}
              style={{ display: 'inline', marginRight: '6px', verticalAlign: '-3px' }}
              aria-hidden="true"
            />
            Live Inventory
          </button>
          <button
            type="button"
            role="tab"
            id="tab-staff"
            aria-selected={activeTab === 'staff'}
            aria-controls="panel-staff"
            className="tab-btn"
            onClick={() => setActiveTab('staff')}
          >
            <Shield
              size={16}
              style={{ display: 'inline', marginRight: '6px', verticalAlign: '-3px' }}
              aria-hidden="true"
            />
            Staff Portal{user ? ` (${user.role})` : ''}
          </button>
        </nav>

        <div className="status-indicator">
          <span
            className="status-dot"
            style={{ backgroundColor: isHealthy ? '#10b981' : '#ef4444' }}
            aria-hidden="true"
          />
          <span>{healthBadgeText}</span>
        </div>
      </header>

      <main className="main-content">
        {activeTab === 'chat' && (
          <section
            id="panel-chat"
            role="tabpanel"
            aria-labelledby="tab-chat"
            style={{ flex: 1, display: 'flex', flexDirection: 'column', minHeight: 0 }}
          >
            <ChatPanel />
          </section>
        )}

        {activeTab === 'inventory' && (
          <section
            id="panel-inventory"
            role="tabpanel"
            aria-labelledby="tab-inventory"
          >
            <InventoryPanel
              products={products}
              loading={loadingProducts}
              error={inventoryError}
              userRole={user?.role ?? null}
              onRefresh={loadInventory}
              filters={filters}
              onFiltersChange={setFilters}
            />
          </section>
        )}

        {activeTab === 'staff' && (
          <section
            id="panel-staff"
            role="tabpanel"
            aria-labelledby="tab-staff"
          >
            <StaffPortal
              user={user}
              authNotice={authNotice}
              products={allProducts}
              onLoginSuccess={handleLoginSuccess}
              onLogout={() => handleLogout('Signed out successfully.')}
              onRefreshInventory={loadInventory}
            />
          </section>
        )}
      </main>
    </div>
  );
}

export default App;
