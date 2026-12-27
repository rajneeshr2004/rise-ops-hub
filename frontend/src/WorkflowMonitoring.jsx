import { useCallback, useEffect, useMemo, useState } from 'react';

function displayDate(value) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata',
  }).format(date);
}

function titleCase(value = '') {
  return String(value).replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function MonitoringMetric({ label, value, note, tone = 'blue' }) {
  return (
    <article className="metric-card">
      <div className={`metric-icon ${tone}`}>●</div>
      <div className="metric-copy"><span>{label}</span><strong>{value ?? 0}</strong><small>{note}</small></div>
    </article>
  );
}

export default function WorkflowMonitoring({ request }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [sourceFilter, setSourceFilter] = useState('all');

  const loadMonitoring = useCallback(async (quiet = false) => {
    if (quiet) setRefreshing(true);
    else setLoading(true);
    setError('');
    try {
      setData(await request('/api/monitoring/overview?limit=100'));
    } catch (err) {
      setError(err.message || 'Unable to load workflow monitoring data.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [request]);

  useEffect(() => { loadMonitoring(); }, [loadMonitoring]);

  const events = data?.events || [];
  const summary = data?.summary || {};
  const filteredEvents = useMemo(() => events.filter((event) => {
    const matchesStatus = statusFilter === 'all' || event.status === statusFilter;
    const matchesSource = sourceFilter === 'all' || event.source === sourceFilter;
    return matchesStatus && matchesSource;
  }), [events, statusFilter, sourceFilter]);

  return (
    <div className="monitoring-page">
      <section className="panel data-panel">
        <div className="data-toolbar">
          <div><h3>Workflow health and execution history</h3><p>Application notification outcomes, operational audit activity and payment webhook events.</p></div>
          <button className="secondary-button" type="button" onClick={() => loadMonitoring(true)} disabled={refreshing}>{refreshing ? 'Refreshing…' : 'Refresh activity'}</button>
        </div>
        {error && <div className="notice-banner"><span>!</span><p>{error}</p></div>}
        <div className="metrics-grid">
          <MonitoringMetric label="Total recorded events" value={summary.total_events} note="Audit and payment events" tone="blue" />
          <MonitoringMetric label="Successful events" value={summary.successful_events} note="Accepted notifications and processed payments" tone="teal" />
          <MonitoringMetric label="Failed events" value={summary.failed_events} note="Notification and payment failures" tone="amber" />
          <MonitoringMetric label="Payment webhooks" value={summary.payment_webhooks} note={`${summary.payment_webhooks_failed || 0} failed or rejected`} tone="violet" />
        </div>
        <div className="panel-heading" style={{ marginTop: 28 }}>
          <div><span className="eyebrow">RECENT ACTIVITY</span><h3>Execution log <span className="record-count">{filteredEvents.length}</span></h3></div>
          <span className="last-updated">Updated {displayDate(data?.generated_at)}</span>
        </div>
        <div className="toolbar-actions" style={{ margin: '16px 0', flexWrap: 'wrap' }}>
          <label className="search-box"><span>Status</span><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option value="all">All statuses</option><option value="success">Successful</option><option value="failed">Failed</option><option value="recorded">Recorded</option></select></label>
          <label className="search-box"><span>Source</span><select value={sourceFilter} onChange={(event) => setSourceFilter(event.target.value)}><option value="all">All sources</option><option value="notification">Application notifications</option><option value="payment_webhook">Payment webhooks</option><option value="audit_log">Other audit activity</option></select></label>
        </div>
        {loading ? <div className="loading-inline"><div className="loader" /> Loading workflow events…</div> : filteredEvents.length ? (
          <div className="table-wrap"><table><thead><tr><th>TIME</th><th>SOURCE</th><th>EVENT</th><th>RECORD</th><th>STATUS</th><th>ATTEMPTS</th><th>DETAILS</th></tr></thead>
            <tbody>{filteredEvents.map((event) => <tr key={event.id}>
              <td>{displayDate(event.occurred_at)}</td><td>{titleCase(event.source)}</td>
              <td><strong>{titleCase(event.action)}</strong><small className="cell-sub">{event.actor || 'system'}</small></td>
              <td>{event.entity_type ? `${titleCase(event.entity_type)} #${event.entity_id}` : '—'}</td>
              <td><span className={`status-pill ${event.status === 'success' ? 'success' : event.status === 'failed' ? 'danger' : 'warning'}`}><i />{titleCase(event.status)}</span></td>
              <td>{event.attempts ?? '—'}</td>
              <td className="monitoring-detail">{event.message || '—'}{event.provider_event_id && <small className="cell-sub">Event: {event.provider_event_id}</small>}</td>
            </tr>)}</tbody>
          </table></div>
        ) : <div className="empty-state"><div className="empty-icon">◎</div><strong>No matching workflow events</strong><p>Try another filter or refresh to check for recent activity.</p></div>}
      </section>
    </div>
  );
}
