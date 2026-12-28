import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Bot,
  CheckCircle,
  Clock,
  RefreshCw,
  Send,
  ShieldAlert,
  Wrench,
  XCircle,
} from 'lucide-react';
import { api } from '../api/client';
import ConfirmDialog from './ConfirmDialog';

function makeKey() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return `agent-${crypto.randomUUID()}`;
  }
  return `agent-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export default function AgentAssistantSection({ userRole, onRefreshInventory }) {
  const [instruction, setInstruction] = useState('');
  const [idempotencyKey, setIdempotencyKey] = useState(makeKey);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');
  const [latestRun, setLatestRun] = useState(null);
  const [executions, setExecutions] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [loadingLists, setLoadingLists] = useState(false);
  const [decisionBusy, setDecisionBusy] = useState(false);
  const [confirmDecision, setConfirmDecision] = useState(null); // { type: 'approve'|'reject', approval }

  const canApprove = userRole === 'ADMIN' || userRole === 'MANAGER';
  const canViewApprovals = userRole === 'ADMIN' || userRole === 'MANAGER' || userRole === 'STAFF';

  const loadAgentData = useCallback(async () => {
    setLoadingLists(true);
    try {
      const execPromise = api.listAgentExecutions();
      const aprPromise = canViewApprovals ? api.listAgentApprovals() : Promise.resolve({ approvals: [] });
      const [execRes, aprRes] = await Promise.all([execPromise, aprPromise]);
      setExecutions(execRes?.executions || []);
      setApprovals(aprRes?.approvals || []);
    } catch (err) {
      setError(err.message || 'Failed to load agent history.');
    } finally {
      setLoadingLists(false);
    }
  }, [canViewApprovals]);

  useEffect(() => {
    loadAgentData();
  }, [loadAgentData]);

  const handleRun = async (e) => {
    e.preventDefault();
    const trimmed = instruction.trim();
    if (!trimmed || running) return;
    setError('');
    setRunning(true);
    try {
      const res = await api.runAgent(trimmed, idempotencyKey);
      setLatestRun(res);
      setIdempotencyKey(makeKey());
      setInstruction('');
      await loadAgentData();
    } catch (err) {
      setError(err.message || 'Agent execution failed.');
    } finally {
      setRunning(false);
    }
  };

  const handleConfirmDecision = async () => {
    if (!confirmDecision) return;
    const { type, approval } = confirmDecision;
    setDecisionBusy(true);
    setError('');
    try {
      if (type === 'approve') {
        await api.approveAgentAction(approval.approval_id, 'Approved via Staff Portal');
        if (onRefreshInventory) onRefreshInventory();
      } else {
        await api.rejectAgentAction(approval.approval_id, 'Rejected via Staff Portal');
      }
      setConfirmDecision(null);
      await loadAgentData();
    } catch (err) {
      setError(err.message || `Failed to ${type} action.`);
      setConfirmDecision(null);
    } finally {
      setDecisionBusy(false);
    }
  };

  const pendingApprovals = approvals.filter((a) => a.status === 'pending');

  const quickPrompts = [
    'Compare product ID 1 and product ID 8',
    'Show low stock report',
    ...(userRole !== 'VIEWER'
      ? ['Propose updating stock for product ID 1 by +1 with reason Demo restock']
      : []),
  ];

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: '1.5rem', minWidth: 0 }}>
      <div className="staff-grid">
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.6rem', gap: '0.5rem', flexWrap: 'wrap' }}>
            <h2 className="card-title" style={{ marginBottom: 0 }}>
              <Bot size={20} color="#38bdf8" />
              Agentic AI Assistant (LangGraph)
            </h2>
            <span className="badge badge-cpid">Role: {userRole}</span>
          </div>
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: '1rem' }}>
            Authenticated multi-step LangGraph assistant. Read-only queries run automatically; sensitive mutations pause for human approval.
          </p>

          <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap', marginBottom: '0.9rem' }}>
            {quickPrompts.map((q) => (
              <button
                key={q}
                type="button"
                className="btn-secondary"
                style={{ minHeight: '32px', padding: '0.35rem 0.7rem', fontSize: '0.76rem', whiteSpace: 'normal', textAlign: 'left', maxWidth: '100%' }}
                onClick={() => setInstruction(q)}
                disabled={running}
              >
                {q}
              </button>
            ))}
          </div>

          {error && (
            <div className="alert-banner error" role="status" aria-live="polite">
              <AlertTriangle size={15} />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleRun}>
            <div className="form-group">
              <label className="form-label" htmlFor="agent-instruction-input">
                Agent Instruction
              </label>
              <textarea
                id="agent-instruction-input"
                rows={3}
                className="input-control full"
                placeholder="Ask the agent to compare products, check low stock, or propose a stock/sale operation..."
                value={instruction}
                onChange={(e) => setInstruction(e.target.value)}
                disabled={running}
                required
              />
            </div>
            <button type="submit" className="btn-primary" disabled={running || !instruction.trim()}>
              {running ? 'Running LangGraph Agent...' : (
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.45rem' }}>
                  <Send size={15} /> Run Agent Workflow
                </span>
              )}
            </button>
          </form>

          {latestRun && (
            <div className="result-box" style={{ marginTop: '1.1rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.5rem' }}>
                <span className={`badge ${latestRun.status === 'completed' ? 'badge-stock-ok' : latestRun.status === 'needs_approval' ? 'badge-jv' : 'badge-stock-zero'}`}>
                  {latestRun.status.toUpperCase()}
                </span>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                  {latestRun.execution_id} · {latestRun.model_backend || 'guard'} · {latestRun.latency_s ?? 0}s
                </span>
              </div>
              <p style={{ whiteSpace: 'pre-wrap', lineHeight: 1.55 }}>{latestRun.message}</p>

              {Array.isArray(latestRun.tool_calls) && latestRun.tool_calls.length > 0 && (
                <div style={{ marginTop: '0.75rem', paddingTop: '0.65rem', borderTop: '1px solid var(--glass-border)' }}>
                  <div style={{ fontSize: '0.78rem', fontWeight: 600, color: '#38bdf8', marginBottom: '0.35rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                    <Wrench size={13} /> Tool Activity ({latestRun.tool_calls.length})
                  </div>
                  {latestRun.tool_calls.map((tc, idx) => (
                    <div key={`${tc.tool}-${idx}`} style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '0.2rem' }}>
                      • <strong>{tc.tool}</strong> [{tc.status}]
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <h2 className="card-title" style={{ marginBottom: 0 }}>
              <ShieldAlert size={20} color="#fbbf24" />
              Pending Approvals ({pendingApprovals.length})
            </h2>
            <button type="button" className="btn-secondary" style={{ minHeight: '34px', padding: '0.35rem 0.75rem' }} onClick={loadAgentData} disabled={loadingLists}>
              <RefreshCw size={14} /> Refresh
            </button>
          </div>

          {!canViewApprovals ? (
            <p style={{ fontSize: '0.86rem', color: 'var(--text-muted)' }}>
              VIEWER accounts have read-only agent access and cannot request or approve mutations.
            </p>
          ) : approvals.length === 0 ? (
            <p style={{ fontSize: '0.86rem', color: 'var(--text-muted)' }}>
              No approval requests recorded yet.
            </p>
          ) : (
            <div style={{ display: 'grid', gap: '0.75rem', maxHeight: '420px', overflowY: 'auto' }}>
              {approvals.map((apr) => (
                <div key={apr.approval_id} className="result-box" style={{ marginTop: 0 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.35rem' }}>
                    <strong>{apr.proposed_action}</strong>
                    <span className={`badge ${apr.status === 'approved_executed' ? 'badge-stock-ok' : apr.status === 'pending' ? 'badge-jv' : 'badge-stock-zero'}`}>
                      {apr.status}
                    </span>
                  </div>
                  <div style={{ fontSize: '0.84rem', marginBottom: '0.35rem' }}>{apr.summary}</div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                    ID: {apr.approval_id} · Requested by @{apr.requesting_username} ({apr.requesting_role})
                    {apr.approving_username ? ` · Decided by @${apr.approving_username}` : ''}
                  </div>

                  {apr.status === 'pending' && canApprove && (
                    <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.65rem' }}>
                      <button
                        type="button"
                        className="btn-primary"
                        style={{ padding: '0.45rem 0.85rem', fontSize: '0.8rem' }}
                        onClick={() => setConfirmDecision({ type: 'approve', approval: apr })}
                        disabled={decisionBusy}
                      >
                        <CheckCircle size={14} style={{ display: 'inline', marginRight: '4px', verticalAlign: '-2px' }} />
                        Approve & Execute
                      </button>
                      <button
                        type="button"
                        className="btn-danger"
                        style={{ minHeight: '36px', padding: '0.45rem 0.85rem', fontSize: '0.8rem' }}
                        onClick={() => setConfirmDecision({ type: 'reject', approval: apr })}
                        disabled={decisionBusy}
                      >
                        <XCircle size={14} /> Reject
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="card">
        <h2 className="card-title">
          <Clock size={18} color="#a78bfa" />
          Agent Execution History ({executions.length})
        </h2>
        <div tabIndex={0} role="region" aria-label="Agent Execution History Table" className="table-wrapper">
          <table>
            <thead>
              <tr>
                <th>Execution</th>
                <th>User</th>
                <th>Instruction</th>
                <th>Status</th>
                <th>Tools</th>
                <th>Latency</th>
              </tr>
            </thead>
            <tbody>
              {executions.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ textAlign: 'center', color: 'var(--text-muted)' }}>
                    No agent executions yet.
                  </td>
                </tr>
              ) : (
                executions.map((ex) => (
                  <tr key={ex.execution_id}>
                    <td style={{ fontSize: '0.78rem' }}>{ex.execution_id}</td>
                    <td>@{ex.username}</td>
                    <td style={{ maxWidth: '300px', whiteSpace: 'normal' }}>{ex.instruction}</td>
                    <td>
                      <span className={`badge ${ex.status === 'completed' ? 'badge-stock-ok' : ex.status === 'needs_approval' ? 'badge-jv' : 'badge-stock-zero'}`}>
                        {ex.status}
                      </span>
                    </td>
                    <td>{Array.isArray(ex.tool_calls) ? ex.tool_calls.length : 0}</td>
                    <td>{ex.latency_s ?? 0}s</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(confirmDecision)}
        title={confirmDecision?.type === 'approve' ? 'Approve & Execute Agent Action' : 'Reject Agent Action'}
        message={
          confirmDecision
            ? `${confirmDecision.type === 'approve' ? 'Execute' : 'Reject'} "${confirmDecision.approval.summary}"?`
            : ''
        }
        confirmLabel={confirmDecision?.type === 'approve' ? 'Approve & Execute' : 'Reject Request'}
        danger={confirmDecision?.type === 'reject'}
        loading={decisionBusy}
        onConfirm={handleConfirmDecision}
        onCancel={() => setConfirmDecision(null)}
      />
    </div>
  );
}
