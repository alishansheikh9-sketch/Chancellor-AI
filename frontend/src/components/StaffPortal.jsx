import React, { useState } from 'react';
import { AlertTriangle } from 'lucide-react';
import { StaffLoginCard, StaffProfileBar } from './StaffAuthBar';
import { RecordSaleCard, SalesHistorySection, StockAdjustCard } from './SaleAndStockSection';
import {
  DealersReadOnlySection,
  ExchangesSection,
  ImeiManagementSection,
  StaffAdminSection,
} from './ImeiExchangeDealerSection';
import AgentAssistantSection from './AgentAssistantSection';

const SUB_TABS = [
  { id: 'agent', label: 'Agent Assistant', roles: ['ADMIN', 'MANAGER', 'STAFF', 'VIEWER'] },
  { id: 'sale', label: 'Record Sale & Stock', roles: ['ADMIN', 'MANAGER', 'STAFF'] },
  { id: 'sales-history', label: 'Sales History', roles: ['ADMIN', 'MANAGER', 'STAFF'] },
  { id: 'imei', label: 'IMEI Management', roles: ['ADMIN', 'MANAGER', 'STAFF'] },
  { id: 'exchanges', label: 'Exchanges & Returns', roles: ['ADMIN', 'MANAGER', 'STAFF'] },
  { id: 'dealers', label: 'Dealers (Read-Only)', roles: ['ADMIN', 'MANAGER'] },
  { id: 'users', label: 'Staff Management', roles: ['ADMIN'] },
];

export default function StaffPortal({
  user,
  authNotice,
  products,
  onLoginSuccess,
  onLogout,
  onRefreshInventory,
}) {
  const [subTab, setSubTab] = useState('sale');

  if (!user) {
    return <StaffLoginCard onLoginSuccess={onLoginSuccess} notice={authNotice} />;
  }

  const allowedTabs = SUB_TABS.filter((t) => t.roles.includes(user.role));
  const activeSubTab = allowedTabs.some((t) => t.id === subTab)
    ? subTab
    : allowedTabs[0]?.id || 'readonly';

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <StaffProfileBar user={user} onLogout={onLogout} />

      {user.role === 'VIEWER' ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div className="card">
            <div className="alert-banner warning" role="status" style={{ marginBottom: 0 }}>
              <AlertTriangle size={16} />
              <span>
                Your account role is <strong>VIEWER</strong> (read-only). You can run read-only Agent queries, inspect Live Inventory, and use the AI Customer Assistant.
              </span>
            </div>
          </div>
          <AgentAssistantSection userRole={user.role} onRefreshInventory={onRefreshInventory} />
        </div>
      ) : (
        <>
          <div className="subtabs-nav" role="tablist" aria-label="Staff Operations">
            {allowedTabs.map((t) => (
              <button
                key={t.id}
                type="button"
                role="tab"
                aria-selected={activeSubTab === t.id}
                className="quick-btn subtab-btn"
                onClick={() => setSubTab(t.id)}
              >
                {t.label}
              </button>
            ))}
          </div>

          {activeSubTab === 'agent' && (
            <AgentAssistantSection userRole={user.role} onRefreshInventory={onRefreshInventory} />
          )}

          {activeSubTab === 'sale' && (
            <div className="staff-grid">
              <RecordSaleCard products={products} onSaleCompleted={onRefreshInventory} />
              <StockAdjustCard products={products} onStockUpdated={onRefreshInventory} />
            </div>
          )}

          {activeSubTab === 'sales-history' && <SalesHistorySection userRole={user.role} />}

          {activeSubTab === 'imei' && (
            <ImeiManagementSection products={products} userRole={user.role} />
          )}

          {activeSubTab === 'exchanges' && (
            <ExchangesSection products={products} onExchangeCompleted={onRefreshInventory} />
          )}

          {activeSubTab === 'dealers' && <DealersReadOnlySection />}

          {activeSubTab === 'users' && <StaffAdminSection />}
        </>
      )}
    </div>
  );
}
