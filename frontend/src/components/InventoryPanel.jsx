import React, { useEffect, useId, useRef, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle,
  Edit3,
  Eye,
  Plus,
  RefreshCw,
  Search,
  Trash2,
} from 'lucide-react';
import { api } from '../api/client';
import ConfirmDialog from './ConfirmDialog';

const EMPTY_FORM = {
  category: 'Mobile',
  brand: '',
  model: '',
  variant: '',
  color: '',
  condition: 'New (Box Pack)',
  battery_health: 'N/A',
  pta_status: 'PTA Approved',
  warranty: '1 Year Official',
  box_accessories: 'Box Pack Sealed',
  price: '',
  stock: '0',
  notes: '',
};

export default function InventoryPanel({
  products,
  loading,
  error,
  userRole,
  onRefresh,
  filters,
  onFiltersChange,
}) {
  const canManageProducts = userRole === 'ADMIN' || userRole === 'MANAGER';
  const [searchFilter, setSearchFilter] = useState('');
  const [detailProduct, setDetailProduct] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  // Add / Edit Product modal state
  const [formOpen, setFormOpen] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formError, setFormError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState(null);

  // Delete / Archive confirmation
  const [archiveTarget, setArchiveTarget] = useState(null);

  const formDialogRef = useRef(null);
  const detailDialogRef = useRef(null);
  const formTitleId = useId();
  const detailTitleId = useId();

  useEffect(() => {
    const dlg = formDialogRef.current;
    if (!dlg) return;
    if (formOpen && !dlg.open) dlg.showModal();
    else if (!formOpen && dlg.open) dlg.close();
  }, [formOpen]);

  useEffect(() => {
    const dlg = detailDialogRef.current;
    if (!dlg) return;
    if (detailProduct && !dlg.open) dlg.showModal();
    else if (!detailProduct && dlg.open) dlg.close();
  }, [detailProduct]);

  const openAddModal = () => {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setFormError('');
    setFormOpen(true);
  };

  const openEditModal = (p) => {
    setEditingId(p.id);
    setForm({
      category: p.category || 'Mobile',
      brand: p.brand || '',
      model: p.model || '',
      variant: p.variant || '',
      color: p.color || '',
      condition: p.condition || '',
      battery_health: p.battery_health || 'N/A',
      pta_status: p.pta_status || 'N/A',
      warranty: p.warranty || '',
      box_accessories: p.box_accessories || '',
      price: String(p.price ?? ''),
      stock: String(p.stock ?? '0'),
      notes: p.notes || '',
    });
    setFormError('');
    setFormOpen(true);
  };

  const handleInspectProduct = async (id) => {
    setDetailLoading(true);
    try {
      const data = await api.getProduct(id);
      setDetailProduct(data);
    } catch (err) {
      setFeedback({ type: 'error', text: err.message });
    } finally {
      setDetailLoading(false);
    }
  };

  const handleSaveProduct = async (e) => {
    e.preventDefault();
    setFormError('');

    const priceNum = Number(form.price);
    const stockNum = Number(form.stock);
    if (!form.brand.trim() || !form.model.trim() || !form.category.trim()) {
      setFormError('Category, Brand, and Model are required.');
      return;
    }
    if (Number.isNaN(priceNum) || priceNum < 0) {
      setFormError('Price must be 0 or greater.');
      return;
    }
    if (!Number.isInteger(stockNum) || stockNum < 0) {
      setFormError('Stock must be a whole number (0 or greater).');
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        ...form,
        brand: form.brand.trim(),
        model: form.model.trim(),
        category: form.category.trim(),
        price: priceNum,
        stock: stockNum,
      };
      if (editingId) {
        await api.updateProduct(editingId, payload);
        setFeedback({ type: 'success', text: `Updated ${payload.brand} ${payload.model}.` });
      } else {
        await api.createProduct(payload);
        setFeedback({ type: 'success', text: `Added ${payload.brand} ${payload.model} to inventory.` });
      }
      setFormOpen(false);
      await onRefresh();
    } catch (err) {
      setFormError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirmArchive = async () => {
    if (!archiveTarget) return;
    const target = archiveTarget;
    setArchiveTarget(null);
    try {
      const res = await api.deleteProduct(target.id);
      setFeedback({
        type: 'success',
        text: res.message || `Product #${target.id} ${res.status}.`,
      });
      await onRefresh();
    } catch (err) {
      setFeedback({ type: 'error', text: err.message });
    }
  };

  const filteredProducts = products.filter((p) => {
    if (!searchFilter.trim()) return true;
    const term = searchFilter.toLowerCase();
    return (
      p.brand.toLowerCase().includes(term) ||
      p.model.toLowerCase().includes(term) ||
      (p.variant && p.variant.toLowerCase().includes(term)) ||
      (p.pta_status && p.pta_status.toLowerCase().includes(term))
    );
  });

  return (
    <div>
      {feedback && (
        <div className={`alert-banner ${feedback.type}`} role="status" aria-live="polite" style={{ marginBottom: '1rem' }}>
          {feedback.type === 'success' ? <CheckCircle size={15} /> : <AlertTriangle size={15} />}
          <span>{feedback.text}</span>
        </div>
      )}

      {error && (
        <div className="alert-banner error" role="status" aria-live="polite" style={{ marginBottom: '1rem' }}>
          <AlertTriangle size={15} />
          <span>{error}</span>
        </div>
      )}

      <div className="inventory-controls">
        <search className="filter-group">
          <div style={{ position: 'relative' }}>
            <label htmlFor="inv-search" className="visually-hidden">Search inventory</label>
            <input
              id="inv-search"
              type="search"
              placeholder="Search model, brand, PTA..."
              className="input-control"
              value={searchFilter}
              onChange={(e) => setSearchFilter(e.target.value)}
              style={{ paddingLeft: '2.1rem' }}
            />
            <Search size={14} style={{ position: 'absolute', left: '0.75rem', top: '0.75rem', color: 'var(--text-muted)' }} />
          </div>

          <select
            aria-label="Filter by brand"
            className="select-control"
            value={filters.brand}
            onChange={(e) => onFiltersChange({ ...filters, brand: e.target.value })}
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
            aria-label="Filter by category"
            className="select-control"
            value={filters.category}
            onChange={(e) => onFiltersChange({ ...filters, category: e.target.value })}
          >
            <option value="">All Categories</option>
            <option value="Mobile">Mobile Phones</option>
            <option value="Earbuds">Earbuds &amp; Audio</option>
            <option value="Smartwatch">Smartwatches</option>
            <option value="Charger">Chargers</option>
            <option value="Power Bank">Power Banks</option>
          </select>

          <label style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontSize: '0.875rem', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={filters.inStock}
              onChange={(e) => onFiltersChange({ ...filters, inStock: e.target.checked })}
            />
            In Stock Only
          </label>

          <button type="button" onClick={onRefresh} className="quick-btn" disabled={loading}>
            <RefreshCw size={13} /> Refresh
          </button>
        </search>

        <div className="filter-group">
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
            Showing {filteredProducts.length} of {products.length} items
          </span>
          {canManageProducts && (
            <button type="button" className="btn-primary" style={{ width: 'auto', padding: '0.55rem 1rem' }} onClick={openAddModal}>
              <Plus size={15} /> Add Product
            </button>
          )}
        </div>
      </div>

      <div tabIndex={0} role="region" aria-label="Products Inventory Table" className="table-wrapper">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Brand &amp; Model</th>
              <th>Variant &amp; Color</th>
              <th>Condition</th>
              <th>Battery</th>
              <th>PTA Status</th>
              <th>Price (PKR)</th>
              <th>Stock</th>
              <th>Actions</th>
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
                  <td style={{ fontWeight: 600, color: '#f8fafc' }}>
                    {p.brand} {p.model}
                  </td>
                  <td>
                    {p.variant || 'Standard'} • {p.color || 'N/A'}
                  </td>
                  <td>{p.condition || 'N/A'}</td>
                  <td>
                    {p.battery_health && p.battery_health !== 'N/A' ? (
                      <span style={{ color: 'var(--accent)', fontWeight: 600 }}>{p.battery_health}</span>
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
                  <td style={{ fontWeight: 700, color: '#34d399' }}>
                    Rs. {Number(p.price || 0).toLocaleString()}
                  </td>
                  <td>
                    {p.stock === 0 ? (
                      <span className="badge badge-stock-zero">Out of Stock</span>
                    ) : (
                      <span className="badge badge-stock-ok">{p.stock} units</span>
                    )}
                  </td>
                  <td>
                    <div style={{ display: 'flex', gap: '0.4rem' }}>
                      <button
                        type="button"
                        className="icon-btn"
                        title="View Details"
                        disabled={detailLoading}
                        onClick={() => handleInspectProduct(p.id)}
                      >
                        <Eye size={14} />
                      </button>
                      {canManageProducts && (
                        <>
                          <button
                            type="button"
                            className="icon-btn"
                            title="Edit Product"
                            onClick={() => openEditModal(p)}
                          >
                            <Edit3 size={14} />
                          </button>
                          <button
                            type="button"
                            className="icon-btn danger"
                            title="Archive / Delete Product"
                            onClick={() => setArchiveTarget(p)}
                          >
                            <Trash2 size={14} />
                          </button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
            {filteredProducts.length === 0 && (
              <tr>
                <td colSpan={9} style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-muted)' }}>
                  {loading ? 'Loading inventory from SQLite...' : 'No products match your search or filters.'}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Product Detail Dialog */}
      <dialog
        ref={detailDialogRef}
        className="glass-dialog"
        aria-labelledby={detailTitleId}
        onCancel={(e) => {
          e.preventDefault();
          setDetailProduct(null);
        }}
      >
        {detailProduct && (
          <div className="glass-dialog-body">
            <h2 id={detailTitleId} className="glass-dialog-title">
              #{detailProduct.id} — {detailProduct.brand} {detailProduct.model}
            </h2>
            <div className="detail-grid">
              <div><strong>Category:</strong> {detailProduct.category}</div>
              <div><strong>Variant:</strong> {detailProduct.variant || 'Standard'}</div>
              <div><strong>Color:</strong> {detailProduct.color || 'N/A'}</div>
              <div><strong>Condition:</strong> {detailProduct.condition || 'N/A'}</div>
              <div><strong>Battery Health:</strong> {detailProduct.battery_health || 'N/A'}</div>
              <div><strong>PTA Status:</strong> {detailProduct.pta_status || 'N/A'}</div>
              <div><strong>Warranty:</strong> {detailProduct.warranty || 'N/A'}</div>
              <div><strong>Box/Accessories:</strong> {detailProduct.box_accessories || 'N/A'}</div>
              <div><strong>Price:</strong> Rs. {Number(detailProduct.price).toLocaleString()} PKR</div>
              <div><strong>Stock:</strong> {detailProduct.stock} unit(s)</div>
              <div style={{ gridColumn: '1 / -1' }}><strong>Notes:</strong> {detailProduct.notes || 'None'}</div>
            </div>
            <div className="glass-dialog-actions">
              <button type="button" className="btn-primary" style={{ width: 'auto' }} autoFocus onClick={() => setDetailProduct(null)}>
                Close
              </button>
            </div>
          </div>
        )}
      </dialog>

      {/* Add / Edit Product Dialog */}
      <dialog
        ref={formDialogRef}
        className="glass-dialog wide"
        aria-labelledby={formTitleId}
        onCancel={(e) => {
          e.preventDefault();
          setFormOpen(false);
        }}
      >
        <form className="glass-dialog-body" onSubmit={handleSaveProduct}>
          <h2 id={formTitleId} className="glass-dialog-title">
            {editingId ? `Edit Product #${editingId}` : 'Add New Product'}
          </h2>
          {formError && (
            <div className="alert-banner error" role="status" aria-live="polite" style={{ marginBottom: '1rem' }}>
              <AlertTriangle size={15} />
              <span>{formError}</span>
            </div>
          )}
          <div className="form-grid-2">
            <div className="form-group">
              <label className="form-label" htmlFor="p-cat">Category *</label>
              <select id="p-cat" className="select-control full" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                <option value="Mobile">Mobile</option>
                <option value="Earbuds">Earbuds</option>
                <option value="Smartwatch">Smartwatch</option>
                <option value="Charger">Charger</option>
                <option value="Power Bank">Power Bank</option>
              </select>
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="p-brand">Brand *</label>
              <input id="p-brand" className="input-control full" required value={form.brand} onChange={(e) => setForm({ ...form, brand: e.target.value })} placeholder="e.g. Apple, Samsung" />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="p-model">Model *</label>
              <input id="p-model" className="input-control full" required value={form.model} onChange={(e) => setForm({ ...form, model: e.target.value })} placeholder="e.g. iPhone 15 Pro" />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="p-var">Variant / Storage</label>
              <input id="p-var" className="input-control full" value={form.variant} onChange={(e) => setForm({ ...form, variant: e.target.value })} placeholder="e.g. 256GB" />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="p-color">Color</label>
              <input id="p-color" className="input-control full" value={form.color} onChange={(e) => setForm({ ...form, color: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="p-cond">Condition</label>
              <input id="p-cond" className="input-control full" value={form.condition} onChange={(e) => setForm({ ...form, condition: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="p-bat">Battery Health</label>
              <input id="p-bat" className="input-control full" value={form.battery_health} onChange={(e) => setForm({ ...form, battery_health: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="p-pta">PTA Status</label>
              <select id="p-pta" className="select-control full" value={form.pta_status} onChange={(e) => setForm({ ...form, pta_status: e.target.value })}>
                <option value="PTA Approved">PTA Approved</option>
                <option value="Non-PTA">Non-PTA</option>
                <option value="JV (Gevey)">JV (Gevey)</option>
                <option value="CPID Approved">CPID Approved</option>
                <option value="N/A">N/A</option>
              </select>
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="p-price">Price (PKR) *</label>
              <input id="p-price" type="number" min="0" step="1" required className="input-control full" value={form.price} onChange={(e) => setForm({ ...form, price: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="p-stock">Stock *</label>
              <input id="p-stock" type="number" min="0" step="1" required className="input-control full" value={form.stock} onChange={(e) => setForm({ ...form, stock: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="p-war">Warranty</label>
              <input id="p-war" className="input-control full" value={form.warranty} onChange={(e) => setForm({ ...form, warranty: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="p-box">Box &amp; Accessories</label>
              <input id="p-box" className="input-control full" value={form.box_accessories} onChange={(e) => setForm({ ...form, box_accessories: e.target.value })} />
            </div>
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="p-notes">Notes</label>
            <input id="p-notes" className="input-control full" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          </div>
          <div className="glass-dialog-actions">
            <button type="button" className="btn-secondary" onClick={() => setFormOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary" style={{ width: 'auto' }} disabled={submitting}>
              {submitting ? 'Saving...' : editingId ? 'Save Changes' : 'Create Product'}
            </button>
          </div>
        </form>
      </dialog>

      {/* Safe Archive / Delete Confirmation */}
      <ConfirmDialog
        open={Boolean(archiveTarget)}
        title="Archive or Delete Product?"
        message={
          archiveTarget
            ? `Are you sure you want to remove "${archiveTarget.brand} ${archiveTarget.model}"? If it has sales, IMEI, or stock history, it will be safely archived instead of deleted.`
            : ''
        }
        confirmLabel="Confirm Archive/Delete"
        destructive
        onCancel={() => setArchiveTarget(null)}
        onConfirm={handleConfirmArchive}
      />
    </div>
  );
}
