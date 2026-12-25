import React, { useEffect, useId, useRef, useState } from 'react';
import { AlertTriangle, CheckCircle, Eye, Receipt, RefreshCw, ShoppingBag } from 'lucide-react';
import { api } from '../api/client';
import ConfirmDialog from './ConfirmDialog';

function newIdempotencyKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `SALE-${crypto.randomUUID()}`;
  }
  return `SALE-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export function RecordSaleCard({ products, onSaleCompleted }) {
  const inStockProducts = products.filter((p) => !p.is_archived);
  const [productSearch, setProductSearch] = useState('');
  const [productId, setProductId] = useState('');
  const [quantity, setQuantity] = useState(1);
  const [unitPrice, setUnitPrice] = useState('');
  const [paymentMethod, setPaymentMethod] = useState('cash');
  const [paymentStatus, setPaymentStatus] = useState('paid');
  const [imeiNumber, setImeiNumber] = useState('');
  const [customerName, setCustomerName] = useState('');
  const [idempotencyKey, setIdempotencyKey] = useState(newIdempotencyKey);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [receipt, setReceipt] = useState(null);

  const filteredOptions = inStockProducts.filter((p) => {
    if (!productSearch.trim()) return true;
    const t = productSearch.toLowerCase();
    return `${p.brand} ${p.model} ${p.variant || ''}`.toLowerCase().includes(t);
  });

  const selectedProduct = products.find((p) => String(p.id) === String(productId)) || filteredOptions[0] || null;

  useEffect(() => {
    if (selectedProduct && String(selectedProduct.id) !== String(productId)) {
      setProductId(String(selectedProduct.id));
      setUnitPrice(String(selectedProduct.price ?? 0));
    }
  }, [selectedProduct, productId]);

  const handleSelectProduct = (id) => {
    setProductId(id);
    const p = products.find((item) => String(item.id) === String(id));
    if (p) {
      setUnitPrice(String(p.price ?? 0));
    }
    setIdempotencyKey(newIdempotencyKey());
  };

  const qtyNum = Number(quantity) || 0;
  const priceNum = Number(unitPrice) || 0;
  const calculatedTotal = Math.max(0, qtyNum * priceNum);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setReceipt(null);

    if (!selectedProduct) {
      setError('Please select a product.');
      return;
    }
    if (!Number.isInteger(qtyNum) || qtyNum < 1) {
      setError('Quantity must be at least 1.');
      return;
    }
    if (qtyNum > selectedProduct.stock) {
      setError(`Quantity (${qtyNum}) exceeds available stock (${selectedProduct.stock}).`);
      return;
    }
    if (Number.isNaN(priceNum) || priceNum < 0) {
      setError('Sale price must be 0 or greater.');
      return;
    }
    if (imeiNumber.trim() && qtyNum !== 1) {
      setError('Quantity must be 1 when attaching an IMEI number.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await api.recordSale({
        product_id: selectedProduct.id,
        quantity: qtyNum,
        sale_price: priceNum,
        payment_method: paymentMethod,
        payment_status: paymentStatus,
        imei_number: imeiNumber.trim() || null,
        customer_name: customerName.trim() || null,
        idempotency_key: idempotencyKey,
      });
      setReceipt(res);
      setIdempotencyKey(newIdempotencyKey()); // Fresh key for next distinct sale
      setImeiNumber('');
      setCustomerName('');
      setQuantity(1);
      await onSaleCompleted();
    } catch (err) {
      // Keep the same idempotencyKey if user retries this exact failed attempt
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="card">
      <h2 className="card-title">
        <Receipt size={20} color="#34d399" />
        Record Sale
      </h2>
      <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
        Atomic transaction: deducts stock, links IMEI as sold, records payment, and guards against duplicate submits.
      </p>

      {error && (
        <div className="alert-banner error" role="status" aria-live="polite" style={{ marginBottom: '1rem' }}>
          <AlertTriangle size={15} />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label className="form-label" htmlFor="sale-search">Find Product</label>
          <input
            id="sale-search"
            type="search"
            className="input-control full"
            value={productSearch}
            onChange={(e) => setProductSearch(e.target.value)}
            placeholder="Filter dropdown by brand or model..."
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sale-product">
            Select Product *{' '}
            {selectedProduct && (
              <span style={{ color: selectedProduct.stock > 0 ? '#34d399' : '#f87171', marginLeft: '0.5rem' }}>
                (Available Stock: {selectedProduct.stock})
              </span>
            )}
          </label>
          <select
            id="sale-product"
            className="select-control full"
            value={selectedProduct?.id || ''}
            onChange={(e) => handleSelectProduct(e.target.value)}
          >
            {filteredOptions.map((p) => (
              <option key={p.id} value={p.id}>
                #{p.id} — {p.brand} {p.model} ({p.variant || 'Std'}) | Rs. {Number(p.price).toLocaleString()} | Stock: {p.stock}
              </option>
            ))}
          </select>
        </div>

        <div className="form-grid-2">
          <div className="form-group">
            <label className="form-label" htmlFor="sale-qty">Quantity *</label>
            <input
              id="sale-qty"
              type="number"
              min="1"
              max={selectedProduct?.stock || 1}
              required
              className="input-control full"
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
            />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="sale-price">Unit Sale Price (PKR) *</label>
            <input
              id="sale-price"
              type="number"
              min="0"
              step="1"
              required
              className="input-control full"
              value={unitPrice}
              onChange={(e) => setUnitPrice(e.target.value)}
            />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="sale-pay-method">Payment Method</label>
            <select
              id="sale-pay-method"
              className="select-control full"
              value={paymentMethod}
              onChange={(e) => setPaymentMethod(e.target.value)}
            >
              <option value="cash">Cash</option>
              <option value="bank_transfer">Bank Transfer</option>
              <option value="card">Card</option>
              <option value="easypaisa">Easypaisa</option>
              <option value="jazzcash">JazzCash</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="sale-pay-status">Payment Status</label>
            <select
              id="sale-pay-status"
              className="select-control full"
              value={paymentStatus}
              onChange={(e) => setPaymentStatus(e.target.value)}
            >
              <option value="paid">Paid</option>
              <option value="partial">Partial</option>
              <option value="pending">Pending</option>
            </select>
          </div>
        </div>

        <div className="form-grid-2">
          <div className="form-group">
            <label className="form-label" htmlFor="sale-imei">Device IMEI (Optional, qty=1)</label>
            <input
              id="sale-imei"
              type="text"
              className="input-control full"
              value={imeiNumber}
              onChange={(e) => setImeiNumber(e.target.value)}
              placeholder="15-17 digits if registered"
            />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="sale-customer">Customer Name</label>
            <input
              id="sale-customer"
              type="text"
              className="input-control full"
              value={customerName}
              onChange={(e) => setCustomerName(e.target.value)}
              placeholder="Optional customer name"
            />
          </div>
        </div>

        <div className="total-banner">
          <span>Calculated Total:</span>
          <strong>Rs. {calculatedTotal.toLocaleString()} PKR</strong>
        </div>

        <button
          type="submit"
          className="btn-primary"
          disabled={submitting || !selectedProduct || selectedProduct.stock < 1}
        >
          {submitting ? 'Processing Sale...' : `Submit Sale (Rs. ${calculatedTotal.toLocaleString()})`}
        </button>
      </form>

      {receipt && (
        <div className="result-box" role="status" aria-live="polite">
          <div style={{ color: '#34d399', fontWeight: 700, marginBottom: '0.35rem' }}>
            <CheckCircle size={14} style={{ display: 'inline', marginRight: '5px' }} />
            Sale #{receipt.sale_id} Confirmed!
          </div>
          <div>Product #{receipt.product_id} • Qty: {receipt.quantity} • Total: Rs. {Number(receipt.total_amount).toLocaleString()}</div>
          <div>Payment: {receipt.payment_method} ({receipt.payment_status}) • Remaining Stock: {receipt.remaining_stock}</div>
          {receipt.imei_masked && <div>IMEI Linked: {receipt.imei_masked}</div>}
        </div>
      )}
    </div>
  );
}

export function StockAdjustCard({ products, onStockUpdated }) {
  const [productId, setProductId] = useState(products[0]?.id || 1);
  const [change, setChange] = useState(1);
  const [reason, setReason] = useState('Restock shipment');
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  const selected = products.find((p) => String(p.id) === String(productId));

  const handleRequestSubmit = (e) => {
    e.preventDefault();
    setError('');
    setResult(null);
    const delta = Number(change);
    if (!Number.isInteger(delta) || delta === 0) {
      setError('Stock change must be a non-zero integer (+N or -N).');
      return;
    }
    if (selected && selected.stock + delta < 0) {
      setError(`Cannot deduct ${Math.abs(delta)}: current stock is ${selected.stock}.`);
      return;
    }
    setConfirmOpen(true);
  };

  const handleConfirmedUpdate = async () => {
    setConfirmOpen(false);
    setLoading(true);
    try {
      const res = await api.updateStock({
        product_id: Number(productId),
        change: Number(change),
        reason: reason.trim() || 'Manual adjustment',
      });
      setResult(res);
      await onStockUpdated();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card">
      <h2 className="card-title">
        <ShoppingBag size={20} color="#38bdf8" />
        Stock Adjustment
      </h2>
      <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
        Add, deduct, or adjust inventory with mandatory confirmation and staff audit logging.
      </p>

      {error && (
        <div className="alert-banner error" role="status" aria-live="polite" style={{ marginBottom: '1rem' }}>
          <AlertTriangle size={15} />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleRequestSubmit}>
        <div className="form-group">
          <label className="form-label" htmlFor="stk-prod">Select Product</label>
          <select
            id="stk-prod"
            className="select-control full"
            value={productId}
            onChange={(e) => setProductId(e.target.value)}
          >
            {products.map((p) => (
              <option key={p.id} value={p.id}>
                #{p.id} — {p.brand} {p.model} ({p.variant || 'Std'}) [Stock: {p.stock}]
              </option>
            ))}
          </select>
        </div>
        <div className="form-group">
          <label className="form-label" htmlFor="stk-chg">Change (+N to add, -N to deduct)</label>
          <input
            id="stk-chg"
            type="number"
            required
            className="input-control full"
            value={change}
            onChange={(e) => setChange(e.target.value)}
          />
        </div>
        <div className="form-group">
          <label className="form-label" htmlFor="stk-reason">Audit Reason *</label>
          <input
            id="stk-reason"
            type="text"
            required
            className="input-control full"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
        </div>
        <button type="submit" className="btn-primary" disabled={loading}>
          {loading ? 'Updating...' : 'Review & Update Stock'}
        </button>
      </form>

      {result && (
        <div className="result-box" role="status" aria-live="polite">
          <div style={{ color: '#34d399', fontWeight: 700 }}>
            <CheckCircle size={14} style={{ display: 'inline', marginRight: '5px' }} />
            Stock Updated (by {result.recorded_by})
          </div>
          <div>
            Previous: {result.previous_stock} → New: <strong>{result.new_stock}</strong> ({result.change >= 0 ? `+${result.change}` : result.change})
          </div>
        </div>
      )}

      <ConfirmDialog
        open={confirmOpen}
        title="Confirm Stock Adjustment"
        message={
          selected
            ? `Adjust "${selected.brand} ${selected.model}" from ${selected.stock} to ${selected.stock + Number(change)} units? Reason: ${reason}`
            : ''
        }
        confirmLabel="Apply Stock Change"
        onCancel={() => setConfirmOpen(false)}
        onConfirm={handleConfirmedUpdate}
      />
    </div>
  );
}

export function SalesHistorySection({ userRole }) {
  const canSeeRevenue = userRole === 'ADMIN' || userRole === 'MANAGER';
  const [sales, setSales] = useState([]);
  const [totalRevenue, setTotalRevenue] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [selectedSale, setSelectedSale] = useState(null);

  const dlgRef = useRef(null);
  const titleId = useId();

  useEffect(() => {
    const dlg = dlgRef.current;
    if (!dlg) return;
    if (selectedSale && !dlg.open) dlg.showModal();
    else if (!selectedSale && dlg.open) dlg.close();
  }, [selectedSale]);

  const loadSales = async () => {
    setLoading(true);
    setError('');
    try {
      if (canSeeRevenue) {
        const data = await api.salesHistory();
        setSales(data.sales || []);
        setTotalRevenue(data.total_revenue_pkr ?? null);
      } else {
        const data = await api.listSales();
        setSales(data.sales || []);
        setTotalRevenue(null);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSales();
  }, [userRole]);

  const inspectSale = async (id) => {
    try {
      const detail = await api.getSale(id);
      setSelectedSale(detail);
    } catch (err) {
      setError(err.message);
    }
  };

  const filtered = sales.filter((s) => {
    if (!search.trim()) return true;
    const t = search.toLowerCase();
    return (
      (s.product || '').toLowerCase().includes(t) ||
      (s.customer_name || '').toLowerCase().includes(t) ||
      (s.payment_method || '').toLowerCase().includes(t)
    );
  });

  return (
    <div className="card">
      <div className="inventory-controls" style={{ marginBottom: '1rem' }}>
        <div>
          <h2 className="card-title">Sales History ({filtered.length})</h2>
          {canSeeRevenue && totalRevenue !== null && (
            <div style={{ fontSize: '0.85rem', color: '#34d399', fontWeight: 600 }}>
              Total Recorded Revenue: Rs. {Number(totalRevenue).toLocaleString()} PKR
              <span style={{ color: 'var(--text-muted)', fontWeight: 400, marginLeft: '0.5rem' }}>
                (Includes seeded demo records where present)
              </span>
            </div>
          )}
        </div>
        <div className="filter-group">
          <input
            type="search"
            className="input-control"
            placeholder="Search product, customer..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <button type="button" className="quick-btn" onClick={loadSales} disabled={loading}>
            <RefreshCw size={13} /> Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="alert-banner error" role="status" aria-live="polite" style={{ marginBottom: '1rem' }}>
          <AlertTriangle size={15} />
          <span>{error}</span>
        </div>
      )}

      <div tabIndex={0} role="region" aria-label="Sales History Table" className="table-wrapper" style={{ maxBlockSize: '420px' }}>
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Product</th>
              <th>Qty</th>
              <th>Total (PKR)</th>
              <th>Payment</th>
              <th>IMEI</th>
              <th>Customer</th>
              <th>Date</th>
              <th>View</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((s) => (
              <tr key={s.sale_id}>
                <td>#{s.sale_id}</td>
                <td style={{ fontWeight: 600 }}>{s.product || `Product #${s.product_id}`}</td>
                <td>{s.quantity}</td>
                <td style={{ color: '#34d399', fontWeight: 600 }}>Rs. {Number(s.total_amount).toLocaleString()}</td>
                <td>{s.payment_method} ({s.payment_status})</td>
                <td>{s.imei_masked || '—'}</td>
                <td>{s.customer_name || 'Walk-in'}</td>
                <td style={{ fontSize: '0.78rem' }}>{s.sold_at ? new Date(s.sold_at).toLocaleString() : '—'}</td>
                <td>
                  <button type="button" className="icon-btn" title="Sale detail" onClick={() => inspectSale(s.sale_id)}>
                    <Eye size={14} />
                  </button>
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr>
                <td colSpan={9} style={{ textAlign: 'center', padding: '1.5rem', color: 'var(--text-muted)' }}>
                  {loading ? 'Loading sales...' : 'No sales recorded.'}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <dialog
        ref={dlgRef}
        className="glass-dialog"
        aria-labelledby={titleId}
        onCancel={(e) => {
          e.preventDefault();
          setSelectedSale(null);
        }}
      >
        {selectedSale && (
          <div className="glass-dialog-body">
            <h2 id={titleId} className="glass-dialog-title">Sale #{selectedSale.sale_id}</h2>
            <div className="detail-grid">
              <div><strong>Product:</strong> {selectedSale.product || `#${selectedSale.product_id}`}</div>
              <div><strong>Quantity:</strong> {selectedSale.quantity}</div>
              <div><strong>Unit Price:</strong> Rs. {Number(selectedSale.unit_price).toLocaleString()}</div>
              <div><strong>Total Amount:</strong> Rs. {Number(selectedSale.total_amount).toLocaleString()}</div>
              <div><strong>Payment:</strong> {selectedSale.payment_method} ({selectedSale.payment_status})</div>
              <div><strong>IMEI:</strong> {selectedSale.imei_masked || 'N/A'}</div>
              <div><strong>Customer:</strong> {selectedSale.customer_name || 'Walk-in'}</div>
              <div><strong>Date:</strong> {selectedSale.sold_at ? new Date(selectedSale.sold_at).toLocaleString() : '—'}</div>
            </div>
            <div className="glass-dialog-actions">
              <button type="button" className="btn-primary" style={{ width: 'auto' }} autoFocus onClick={() => setSelectedSale(null)}>
                Close
              </button>
            </div>
          </div>
        )}
      </dialog>
    </div>
  );
}
