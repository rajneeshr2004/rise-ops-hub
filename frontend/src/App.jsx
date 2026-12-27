import { useCallback, useEffect, useMemo, useState } from 'react';
import './App.css';
import WorkflowMonitoring from './WorkflowMonitoring.jsx';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
const LEAD_WEBHOOK_URL = (import.meta.env.VITE_N8N_WEBHOOK_URL || 'http://localhost:5678/webhook/rise-lead-capture').trim();

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: '▦', section: 'WORKSPACE' },
  { id: 'leads', label: 'Leads CRM', icon: '↗' },
  { id: 'applications', label: 'Applications', icon: '▤' },
  { id: 'mentors', label: 'Mentors', icon: '◎' },
  { id: 'matching', label: 'Mentor matching', icon: '◇' },
  { id: 'enrollments', label: 'Enrollments', icon: '▣', section: 'DELIVERY' },
  { id: 'payments', label: 'Payments', icon: '₹' },
  { id: 'onboarding', label: 'Onboarding', icon: '✓' },
  { id: 'monitoring', label: 'Workflow monitoring', icon: '◎', section: 'SYSTEMS' },
];

const EMPTY_DATA = { leads: [], applications: [], mentors: [], assignments: [], enrollments: [], payments: [] };

const ADMIN_TOKEN_KEY = 'rise_admin_access_token';

async function apiRequest(path, options = {}) {
  const token = sessionStorage.getItem(ADMIN_TOKEN_KEY);

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    },
  });

  const body = await response.json().catch(() => ({}));

  if (!response.ok) {
    const detail = typeof body.detail === 'string'
      ? body.detail
      : body.detail?.message || body.message;

    throw new Error(detail || `Request failed (${response.status})`);
  }

  return body;
}
function Icon({ name, size = 18 }) {
  const paths = {
    search: <><circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" /></>,
    refresh: <><path d="M20 7v5h-5" /><path d="M4 17v-5h5" /><path d="M5.6 9A7 7 0 0 1 18 6l2 6M4 12l2 6a7 7 0 0 0 12.4-3" /></>,
    plus: <><path d="M12 5v14M5 12h14" /></>,
    arrow: <><path d="M5 12h14M13 6l6 6-6 6" /></>,
    close: <><path d="m18 6-12 12M6 6l12 12" /></>,
    menu: <><path d="M4 6h16M4 12h16M4 18h16" /></>,
    external: <><path d="M14 3h7v7M10 14 21 3" /><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" /></>,
    check: <><path d="m5 12 4 4L19 6" /></>,
    clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
    users: <><path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" /><circle cx="10" cy="7" r="4" /><path d="M20 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75" /></>,
  };
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name] || paths.check}</svg>;
}

function formatDate(value) {
  if (!value) return '—';

  // The backend stores timestamps as naive UTC values (datetime.utcnow()).
  // Add an explicit Z when the API value has no timezone so the browser
  // converts it from UTC to India Standard Time instead of treating it as local.
  const rawValue = String(value).trim();
  const hasTimezone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(rawValue);
  const normalizedValue = hasTimezone ? rawValue : `${rawValue}Z`;
  const date = new Date(normalizedValue);

  if (Number.isNaN(date.getTime())) return '—';

  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    timeZone: 'Asia/Kolkata',
  }).format(date);
}

function titleCase(value = '') {
  return String(value).replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function StatusPill({ status }) {
  const value = String(status || 'unknown').toLowerCase();
  let type = 'neutral';
  if (['paid', 'completed', 'confirmed', 'shortlisted', 'active', 'available', 'success'].includes(value)) type = 'success';
  else if (['submitted', 'new', 'pending', 'proposed', 'under_review', 'in_progress', 'suggested'].includes(value)) type = 'warning';
  else if (['rejected', 'failed', 'declined', 'cancelled', 'inactive'].includes(value)) type = 'danger';
  return <span className={`status-pill ${type}`}><i />{titleCase(value)}</span>;
}

function EmptyState({ title = 'Nothing to show yet', detail = 'Records will appear here once they are added through the workflow.' }) {
  return <div className="empty-state"><div className="empty-icon">◇</div><strong>{title}</strong><p>{detail}</p></div>;
}

function MetricCard({ label, value, note, icon, tone = 'blue' }) {
  return <article className="metric-card"><div className={`metric-icon ${tone}`}>{icon}</div><div className="metric-copy"><span>{label}</span><strong>{value}</strong><small>{note}</small></div></article>;
}

function Modal({ title, onClose, children }) {
  return <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
    <section className="modal-card"><div className="modal-head"><div><span className="eyebrow">WORKSPACE ACTION</span><h2>{title}</h2></div><button className="icon-button" onClick={onClose} aria-label="Close"><Icon name="close" /></button></div>{children}</section>
  </div>;
}

function App() {
  const [page, setPage] = useState('overview');
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [data, setData] = useState(EMPTY_DATA);
  const [apiOnline, setApiOnline] = useState(false);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [notice, setNotice] = useState('');
  const [modal, setModal] = useState('');
  const [search, setSearch] = useState('');
  const [selectedEnrollment, setSelectedEnrollment] = useState(null);
  const [onboardingTasks, setOnboardingTasks] = useState([]);
  const [taskLoading, setTaskLoading] = useState(false);

  const loadData = useCallback(async (quiet = false) => {
    if (quiet) setRefreshing(true); else setLoading(true);
    setNotice('');
    const resources = [
      ['leads', '/api/leads/'],
      ['applications', '/api/applications/'],
      ['mentors', '/api/mentors/'],
      ['assignments', '/api/assignments/'],
      ['enrollments', '/api/enrollments/'],
      ['payments', '/api/payments/'],
    ];
    try {
      const health = await apiRequest('/health');
      setApiOnline(health?.status === 'healthy');
    } catch {
      setApiOnline(false);
    }
    const results = await Promise.allSettled(resources.map(([, path]) => apiRequest(path)));
    const next = { ...EMPTY_DATA };
    const errors = [];
    results.forEach((result, index) => {
      const key = resources[index][0];
      if (result.status === 'fulfilled' && Array.isArray(result.value)) next[key] = result.value;
      else if (result.status === 'rejected') errors.push(`${key}: ${result.reason.message}`);
    });
    setData(next);
    if (errors.length) setNotice(`Some data could not be loaded — ${errors.join(' · ')}`);
    setLoading(false);
    setRefreshing(false);
  }, []);

  useEffect(() => { loadData(); }, [loadData]);

  const activeItem = NAV_ITEMS.find((item) => item.id === page) || NAV_ITEMS[0];
  const pendingAssignments = data.assignments.filter((item) => ['suggested', 'proposed'].includes(String(item.status).toLowerCase())).length;
  const paidPayments = data.payments.filter((item) => String(item.status).toLowerCase() === 'paid').length;
  const availableMentors = data.mentors.filter((item) => item.is_available && item.is_active).length;
  const filteredLeads = useMemo(() => data.leads.filter((lead) => `${lead.student_name} ${lead.parent_name} ${lead.email} ${lead.research_interest || ''}`.toLowerCase().includes(search.toLowerCase())), [data.leads, search]);

  const goTo = (next) => { setPage(next); setSearch(''); setMobileNavOpen(false); };
  const flash = (message) => { setNotice(message); window.setTimeout(() => setNotice(''), 5000); };

  async function createLead(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const payload = Object.fromEntries(form.entries());
    payload.source = 'n8n_website';

    try {
      // URL-encoded form data avoids a browser OPTIONS preflight for this local webhook call.
      const requestBody = new URLSearchParams();
      Object.entries(payload).forEach(([key, value]) => requestBody.set(key, String(value ?? '')));

      const response = await fetch(LEAD_WEBHOOK_URL, {
        method: 'POST',
        body: requestBody,
      });
      const responseBody = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          responseBody.message ||
          responseBody.detail ||
          `Enquiry could not be submitted (HTTP ${response.status}).`
        );
      }

      setModal('');
      flash(`Enquiry submitted successfully${responseBody.id ? ` · Lead #${responseBody.id}` : ''}. The acknowledgement email is being processed.`);
      await loadData(true);
    } catch (error) {
      flash(error.message || 'Could not reach the enquiry automation. Check that n8n is running.');
    }
  }

  async function createMentor(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const payload = Object.fromEntries(form.entries());
    payload.max_students = Number(payload.max_students || 3);
    payload.is_available = true; payload.is_active = true;
    try {
      await apiRequest('/api/mentors/', { method: 'POST', body: JSON.stringify(payload) });
      setModal(''); flash('Mentor profile created.'); await loadData(true);
    } catch (error) { flash(error.message); }
  }

  async function changeApplicationStatus(applicationId, status) {
    try {
      await apiRequest(`/api/applications/${applicationId}/status`, { method: 'PATCH', body: JSON.stringify({ status, notes: 'Updated from operations dashboard.' }) });
      flash(`Application #${applicationId} moved to ${titleCase(status)}.`); await loadData(true);
    } catch (error) { flash(error.message); }
  }

  async function generateMatches(applicationId) {
    try {
      const result = await apiRequest(`/api/assignments/suggest?application_id=${applicationId}`, { method: 'POST' });
      flash(result.message || `Mentor recommendations generated for application #${applicationId}.`); await loadData(true);
    } catch (error) { flash(error.message); }
  }

  async function openTasks(enrollment) {
    setSelectedEnrollment(enrollment); setTaskLoading(true); setOnboardingTasks([]); setPage('onboarding');
    try {
      let tasks = await apiRequest(`/api/onboarding/enrollments/${enrollment.id}/tasks`);
      if (!tasks.length) {
        await apiRequest(`/api/onboarding/enrollments/${enrollment.id}/generate-tasks`, { method: 'POST' });
        tasks = await apiRequest(`/api/onboarding/enrollments/${enrollment.id}/tasks`);
      }
      setOnboardingTasks(tasks);
    } catch (error) { flash(error.message); }
    setTaskLoading(false);
  }

  async function updateTask(taskId, status) {
    try {
      await apiRequest(`/api/onboarding/tasks/${taskId}`, { method: 'PATCH', body: JSON.stringify({ status, actor: 'demo_admin', notes: 'Updated from operations dashboard.' }) });
      if (selectedEnrollment) {
        const tasks = await apiRequest(`/api/onboarding/enrollments/${selectedEnrollment.id}/tasks`);
        setOnboardingTasks(tasks);
      }
      flash('Onboarding task updated.');
    } catch (error) { flash(error.message); }
  }

  const pageHeading = {
    overview: ['Operations overview', 'A live view of your student-mentor workflow.'],
    leads: ['Leads CRM', 'Capture and manage incoming student enquiries.'],
    applications: ['Applications', 'Review submissions and manage application progress.'],
    mentors: ['Mentor directory', 'Manage mentor profiles, expertise and availability.'],
    matching: ['Mentor matching', 'Generate ranked mentor recommendations for shortlisted students.'],
    enrollments: ['Enrollments', 'Track confirmed student-mentor enrollments.'],
    payments: ['Payments', 'Monitor payment records and transaction status.'],
    onboarding: ['Student onboarding', 'Track the operational tasks required to activate an enrollment.'],
    monitoring: ['Workflow monitoring', 'Review application notifications, payment webhooks and operational events.'],
  }[page];

  return <div className="app-shell">
    <aside className={`sidebar ${mobileNavOpen ? 'open' : ''}`}>
      <div className="brand-lockup"><div className="brand-mark">r<span>.</span></div><div><strong>rise<span> / </span>ops</strong><small>STUDENT-MENTOR HUB</small></div><button className="mobile-close icon-button" onClick={() => setMobileNavOpen(false)}><Icon name="close" /></button></div>
      <div className="workspace-switch"><div className="workspace-avatar">RO</div><div><strong>Operations team</strong><small>Workspace</small></div><span className="switch-chevron">⌄</span></div>
      <nav className="side-nav">
        {NAV_ITEMS.map((item) => <div key={item.id}>
          {item.section && <div className="nav-section-label">{item.section}</div>}
          <button className={`nav-link ${page === item.id ? 'active' : ''}`} onClick={() => goTo(item.id)}><span className="nav-icon">{item.icon}</span><span>{item.label}</span>{item.id === 'leads' && data.leads.length > 0 && <small className="nav-count">{data.leads.length}</small>}</button>
        </div>)}
      </nav>
      <div className="sidebar-bottom"><div className="system-card"><div className="system-card-top"><span className={`pulse-dot ${apiOnline ? 'online' : ''}`} /><strong>{apiOnline ? 'Systems operational' : 'API unavailable'}</strong></div><p>{apiOnline ? 'Backend connection is healthy.' : 'Check that FastAPI is running on port 8000.'}</p></div><div className="profile-mini"><div className="profile-avatar">RA</div><div><strong>Workspace admin</strong><small>Demo account</small></div><span className="more-dots">···</span></div></div>
    </aside>

    <main className="main-area">
      <header className="topbar"><div className="topbar-left"><button className="mobile-menu icon-button" onClick={() => setMobileNavOpen(true)}><Icon name="menu" /></button><div className="breadcrumb">Workspace <span>/</span> <strong>{activeItem.label}</strong></div></div><div className="topbar-actions"><div className={`connection-chip ${apiOnline ? 'connected' : 'disconnected'}`}><span />{apiOnline ? 'API connected' : 'API disconnected'}</div><button className="icon-button refresh-button" onClick={() => loadData(true)} title="Refresh data"><Icon name="refresh" size={17} /></button><div className="top-avatar">RA</div></div></header>

      <div className="page-content">
        <div className="page-heading"><div><div className="eyebrow">RISE OPERATIONS HUB <span>•</span> LIVE WORKSPACE</div><h1>{pageHeading[0]}</h1><p>{pageHeading[1]}</p></div><div className="heading-actions"><span className="last-updated">{refreshing ? 'Refreshing…' : 'Synced with backend'}</span>{page === 'leads' && <button className="primary-button" onClick={() => setModal('lead')}><Icon name="plus" size={16} /> New enquiry</button>}{page === 'mentors' && <button className="primary-button" onClick={() => setModal('mentor')}><Icon name="plus" size={16} /> Add mentor</button>}</div></div>
        {notice && <div className="notice-banner"><span>i</span><p>{notice}</p><button onClick={() => setNotice('')}><Icon name="close" size={15} /></button></div>}

        {loading ? <div className="loading-panel"><div className="loader" /><strong>Connecting to operations data</strong><p>Loading records from your FastAPI backend…</p></div> : <>
          {page === 'overview' && <Overview data={data} availableMentors={availableMentors} pendingAssignments={pendingAssignments} paidPayments={paidPayments} goTo={goTo} />}
          {page === 'leads' && <LeadsPage leads={filteredLeads} search={search} setSearch={setSearch} onAdd={() => setModal('lead')} />}
          {page === 'applications' && <ApplicationsPage applications={data.applications} onStatusChange={changeApplicationStatus} />}
          {page === 'mentors' && <MentorsPage mentors={data.mentors} onAdd={() => setModal('mentor')} />}
          {page === 'matching' && <MatchingPage applications={data.applications} assignments={data.assignments} onGenerate={generateMatches} />}
          {page === 'enrollments' && <EnrollmentsPage enrollments={data.enrollments} onOpenTasks={openTasks} />}
          {page === 'payments' && <PaymentsPage payments={data.payments} />}
          {page === 'onboarding' && <OnboardingPage enrollments={data.enrollments} selectedEnrollment={selectedEnrollment} tasks={onboardingTasks} loading={taskLoading} onSelect={openTasks} onUpdate={updateTask} />}
          {page === 'monitoring' && <WorkflowMonitoring request={apiRequest} />}
        </>}
        <footer className="page-footer"><span>RISE Student-Mentor Operations Hub</span><span>Independent portfolio prototype · Demo data</span></footer>
      </div>
    </main>

    {modal === 'lead' && <Modal title="Create a new enquiry" onClose={() => setModal('')}><form className="modal-form" onSubmit={createLead}><div className="form-grid"><label>Parent / guardian name<input name="parent_name" required minLength="2" placeholder="e.g. Ananya Sharma" /></label><label>Student name<input name="student_name" required minLength="2" placeholder="e.g. Aarav Sharma" /></label><label>Email address<input name="email" type="email" required placeholder="parent@example.com" /></label><label>Phone number<input name="phone" required placeholder="+91 98765 43210" /></label><label>Student grade<input name="student_grade" required placeholder="Grade 11" /></label><label>Research interest<input name="research_interest" required placeholder="Artificial Intelligence" /></label></div><div className="modal-actions"><button type="button" className="secondary-button" onClick={() => setModal('')}>Cancel</button><button className="primary-button" type="submit">Create enquiry <Icon name="arrow" size={15} /></button></div></form></Modal>}
    {modal === 'mentor' && <Modal title="Add mentor profile" onClose={() => setModal('')}><form className="modal-form" onSubmit={createMentor}><div className="form-grid"><label>Mentor name<input name="name" required minLength="2" placeholder="Dr. Aditi Mehra" /></label><label>Email address<input name="email" type="email" required placeholder="mentor@example.com" /></label><label className="full-field">Expertise<input name="expertise" required minLength="3" placeholder="Machine learning, data science…" /></label><label>Timezone<input name="timezone" defaultValue="Asia/Kolkata" required /></label><label>Maximum students<input name="max_students" type="number" min="1" max="50" defaultValue="3" required /></label></div><div className="modal-actions"><button type="button" className="secondary-button" onClick={() => setModal('')}>Cancel</button><button className="primary-button" type="submit">Save mentor <Icon name="arrow" size={15} /></button></div></form></Modal>}
  </div>;
}

function Overview({ data, availableMentors, pendingAssignments, paidPayments, goTo }) {
  const recentLeads = data.leads.slice(0, 5);
  const statusCounts = ['submitted', 'under_review', 'shortlisted', 'rejected'].map((status) => ({ status, count: data.applications.filter((item) => item.status === status).length }));
  const maxCount = Math.max(1, ...statusCounts.map((item) => item.count));
  const progressWidth = data.applications.length ? Math.round((data.applications.filter((item) => ['shortlisted', 'rejected'].includes(item.status)).length / data.applications.length) * 100) : 0;
  return <>
    <section className="welcome-banner"><div className="welcome-copy"><span className="welcome-kicker">YOUR OPERATIONS, AT A GLANCE</span><h2>Make every student journey<br />move forward.</h2><p>From the first enquiry to mentor matching and onboarding, keep the workflow moving from one workspace.</p><button className="welcome-button" onClick={() => goTo('leads')}>View enquiries <Icon name="arrow" size={16} /></button></div><div className="welcome-art"><div className="orbit orbit-one" /><div className="orbit orbit-two" /><div className="art-core">r<span>.</span></div><div className="art-node node-one">01</div><div className="art-node node-two">02</div><div className="art-node node-three">03</div></div><div className="welcome-side-note"><span className="pulse-dot online" /> WORKFLOW OVERVIEW <strong>One connected workspace</strong></div></section>
    <div className="metrics-grid"><MetricCard label="Total enquiries" value={data.leads.length} note="Captured in CRM" icon="↗" tone="blue" /><MetricCard label="Applications" value={data.applications.length} note="Submissions received" icon="▤" tone="violet" /><MetricCard label="Active mentors" value={availableMentors} note={`${data.mentors.length} profiles in directory`} icon="◎" tone="teal" /><MetricCard label="Pending matches" value={pendingAssignments} note="Suggested or proposed" icon="◇" tone="amber" /></div>
    <div className="overview-grid"><section className="panel pipeline-panel"><div className="panel-heading"><div><span className="eyebrow">APPLICATION PIPELINE</span><h3>Progress at a glance</h3></div><button className="text-button" onClick={() => goTo('applications')}>View applications <Icon name="arrow" size={14} /></button></div><div className="pipeline-summary"><div><strong>{data.applications.length}</strong><span>Total applications</span></div><div className="pipeline-progress"><div className="progress-track"><span style={{ width: `${progressWidth}%` }} /></div><small>{progressWidth}% reached a decision</small></div></div><div className="pipeline-bars">{statusCounts.map((item) => <div className="pipeline-row" key={item.status}><span>{titleCase(item.status)}</span><div className="bar-track"><span className={`bar-fill ${item.status}`} style={{ width: `${(item.count / maxCount) * 100}%` }} /></div><strong>{item.count}</strong></div>)}</div></section>
      <section className="panel snapshot-panel"><div className="panel-heading"><div><span className="eyebrow">DELIVERY SNAPSHOT</span><h3>Operations health</h3></div><span className="snapshot-check">✓</span></div><div className="snapshot-list"><div><span className="snapshot-symbol">↗</span><div><strong>Mentor capacity</strong><small>Available mentor profiles</small></div><b>{availableMentors}<small> / {data.mentors.length}</small></b></div><div><span className="snapshot-symbol purple">₹</span><div><strong>Successful payments</strong><small>Marked as paid</small></div><b>{paidPayments}</b></div><div><span className="snapshot-symbol orange">▣</span><div><strong>Enrollments</strong><small>Created from assignments</small></div><b>{data.enrollments.length}</b></div></div><button className="snapshot-link" onClick={() => goTo('enrollments')}>Open delivery workspace <Icon name="arrow" size={14} /></button></section>
    </div>
    <section className="panel recent-panel"><div className="panel-heading"><div><span className="eyebrow">LATEST ACTIVITY</span><h3>Recent enquiries</h3></div><button className="text-button" onClick={() => goTo('leads')}>View all enquiries <Icon name="arrow" size={14} /></button></div>{recentLeads.length ? <div className="table-wrap"><table><thead><tr><th>STUDENT</th><th>PARENT / GUARDIAN</th><th>RESEARCH INTEREST</th><th>DATE ADDED</th><th>STATUS</th></tr></thead><tbody>{recentLeads.map((lead) => <tr key={lead.id}><td><div className="person-cell"><div className="table-avatar">{(lead.student_name || 'S').slice(0, 1).toUpperCase()}</div><div><strong>{lead.student_name}</strong><small>Lead #{lead.id}</small></div></div></td><td>{lead.parent_name}</td><td>{lead.research_interest || '—'}</td><td>{formatDate(lead.created_at)}</td><td><StatusPill status={lead.status} /></td></tr>)}</tbody></table></div> : <EmptyState title="No enquiries yet" detail="New student enquiries will appear here once submitted." />}</section>
  </>;
}

function LeadsPage({ leads, search, setSearch, onAdd }) {
  return <section className="panel data-panel"><div className="data-toolbar"><div><h3>All enquiries <span className="record-count">{leads.length}</span></h3><p>Review the contact details and research interests captured by the intake workflow.</p></div><div className="toolbar-actions"><label className="search-box"><Icon name="search" size={16} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search enquiries" /></label></div></div>{leads.length ? <div className="table-wrap"><table><thead><tr><th>STUDENT</th><th>PARENT / GUARDIAN</th><th>CONTACT</th><th>GRADE</th><th>RESEARCH INTEREST</th><th>CREATED</th><th>STATUS</th></tr></thead><tbody>{leads.map((lead) => <tr key={lead.id}><td><div className="person-cell"><div className="table-avatar">{(lead.student_name || 'S').slice(0, 1).toUpperCase()}</div><div><strong>{lead.student_name}</strong><small>Lead #{lead.id}</small></div></div></td><td>{lead.parent_name}</td><td><div className="stacked-cell">{lead.email}<small>{lead.phone || 'No phone'}</small></div></td><td>{lead.student_grade || '—'}</td><td>{lead.research_interest || '—'}</td><td>{formatDate(lead.created_at)}</td><td><StatusPill status={lead.status} /></td></tr>)}</tbody></table></div> : <EmptyState title="No matching enquiries" detail={search ? 'Try a different search term.' : 'Create the first enquiry to populate the CRM.'} />}</section>;
}

function ApplicationsPage({ applications, onStatusChange }) {
  const transitions = { submitted: ['under_review'], under_review: ['shortlisted', 'rejected', 'information_required'], information_required: ['under_review'] };
  return <section className="panel data-panel"><div className="data-toolbar"><div><h3>Application register <span className="record-count">{applications.length}</span></h3><p>Move each application through the review process using the allowed status transitions.</p></div></div>{applications.length ? <div className="table-wrap"><table><thead><tr><th>APPLICATION</th><th>STUDENT</th><th>RESEARCH INTEREST</th><th>SUBMITTED</th><th>STATUS</th><th>AVAILABLE ACTIONS</th></tr></thead><tbody>{applications.map((app) => <tr key={app.id}><td><strong>APP-{String(app.id).padStart(4, '0')}</strong><small className="cell-sub">Student ID {app.student_id}</small></td><td><strong>{app.student?.student_name || `Student ${app.student_id}`}</strong><small className="cell-sub">{app.student?.grade || 'Grade not provided'}</small></td><td>{app.research_interest}</td><td>{formatDate(app.submitted_at)}</td><td><StatusPill status={app.status} /></td><td><div className="action-chips">{(transitions[app.status] || []).map((status) => <button key={status} onClick={() => onStatusChange(app.id, status)}>{titleCase(status)}</button>)}{!transitions[app.status]?.length && <span className="muted-text">No action</span>}</div></td></tr>)}</tbody></table></div> : <EmptyState title="No applications received" detail="Applications created from enquiries will appear here." />}</section>;
}

function MentorsPage({ mentors, onAdd }) {
  return <><div className="section-toolbar"><div><h3>Mentor network <span className="record-count">{mentors.length}</span></h3><p>Capacity and expertise across the mentor directory.</p></div></div>{mentors.length ? <div className="mentor-grid">{mentors.map((mentor) => <article className="mentor-card" key={mentor.id}><div className="mentor-card-top"><div className="mentor-avatar">{(mentor.name || 'M').split(' ').map((part) => part[0]).slice(0, 2).join('').toUpperCase()}</div><StatusPill status={mentor.is_active && mentor.is_available ? 'available' : mentor.is_active ? 'unavailable' : 'inactive'} /></div><h3>{mentor.name}</h3><p className="mentor-email">{mentor.email}</p><div className="mentor-expertise">{mentor.expertise}</div><div className="mentor-card-bottom"><span>MAX. STUDENTS</span><strong>{mentor.max_students}</strong><span className="timezone-label">{mentor.timezone}</span></div></article>)}</div> : <section className="panel"><EmptyState title="No mentors in the directory" detail="Add mentor profiles to start the matching workflow." /></section>}</>;
}

function MatchingPage({ applications, assignments, onGenerate }) {
  const shortlisted = applications.filter((item) => item.status === 'shortlisted');
  return <><section className="matching-intro"><div className="matching-symbol">◇</div><div><span className="eyebrow">RULE-BASED RECOMMENDATION ENGINE</span><h3>Match research interests with mentor expertise.</h3><p>The engine evaluates subject area, methodology, readiness, schedule and mentoring-style compatibility. Recommendations are saved for review; they do not auto-assign a mentor.</p></div></section><section className="panel data-panel"><div className="data-toolbar"><div><h3>Shortlisted applications <span className="record-count">{shortlisted.length}</span></h3><p>Generate recommendations only after the student matching profile is complete.</p></div></div>{shortlisted.length ? <div className="table-wrap"><table><thead><tr><th>APPLICATION</th><th>STUDENT</th><th>RESEARCH INTEREST</th><th>PROFILE READINESS</th><th>ACTION</th></tr></thead><tbody>{shortlisted.map((app) => <tr key={app.id}><td><strong>APP-{String(app.id).padStart(4, '0')}</strong></td><td>{app.student?.student_name || `Student ${app.student_id}`}</td><td>{app.research_interest}</td><td><StatusPill status={app.subject_area && app.subfield && (app.methodology_preferences || []).length && app.readiness_level && (app.preferred_utc_slots || []).length && (app.mentoring_style_preferences || []).length ? 'ready' : 'profile required'} /></td><td><button className="small-primary" onClick={() => onGenerate(app.id)}>Generate matches <Icon name="arrow" size={13} /></button></td></tr>)}</tbody></table></div> : <EmptyState title="No shortlisted applications" detail="Applications must be shortlisted before mentor matching can be run." />}</section><section className="panel data-panel"><div className="panel-heading"><div><span className="eyebrow">MATCH HISTORY</span><h3>Saved recommendations</h3></div><span className="record-count">{assignments.length} records</span></div>{assignments.length ? <div className="table-wrap"><table><thead><tr><th>ASSIGNMENT</th><th>APPLICATION</th><th>MENTOR</th><th>COMPATIBILITY</th><th>STATUS</th></tr></thead><tbody>{assignments.map((item) => <tr key={item.assignment_id || item.id}><td>ASG-{item.assignment_id || item.id}</td><td>APP-{item.application_id}</td><td>{item.mentor?.name || item.mentor_name || '—'}</td><td>{item.scores?.total != null ? `${Math.round(item.scores.total)}%` : '—'}</td><td><StatusPill status={item.status} /></td></tr>)}</tbody></table></div> : <EmptyState title="No recommendations generated" detail="Matching results will be recorded here." />}</section></>;
}

function EnrollmentsPage({ enrollments, onOpenTasks }) {
  return <section className="panel data-panel"><div className="data-toolbar"><div><h3>Enrollment register <span className="record-count">{enrollments.length}</span></h3><p>Enrollments are created from confirmed mentor assignments.</p></div></div>{enrollments.length ? <div className="table-wrap"><table><thead><tr><th>ENROLLMENT</th><th>APPLICATION</th><th>ASSIGNMENT</th><th>ENROLLED</th><th>STATUS</th><th>ONBOARDING</th></tr></thead><tbody>{enrollments.map((item) => <tr key={item.id}><td><strong>ENR-{String(item.id).padStart(4, '0')}</strong></td><td>APP-{item.application_id}</td><td>ASG-{item.assignment_id}</td><td>{formatDate(item.enrolled_at)}</td><td><StatusPill status={item.status} /></td><td><button className="table-action" onClick={() => onOpenTasks(item)}>View tasks <Icon name="arrow" size={13} /></button></td></tr>)}</tbody></table></div> : <EmptyState title="No enrollments yet" detail="Once an assignment is confirmed, create an enrollment to begin onboarding." />}</section>;
}

function PaymentsPage({ payments }) {
  return <section className="panel data-panel"><div className="data-toolbar"><div><h3>Payment register <span className="record-count">{payments.length}</span></h3><p>Payment records and status received from the payment workflow.</p></div></div>{payments.length ? <div className="table-wrap"><table><thead><tr><th>PAYMENT</th><th>ENROLLMENT</th><th>PROVIDER</th><th>AMOUNT</th><th>CREATED</th><th>PAID AT</th><th>STATUS</th></tr></thead><tbody>{payments.map((item) => <tr key={item.id}><td><strong>PAY-{String(item.id).padStart(4, '0')}</strong><small className="cell-sub">{item.provider_payment_id}</small></td><td>ENR-{item.enrollment_id}</td><td>{titleCase(item.provider)}</td><td>{new Intl.NumberFormat('en-IN', { style: 'currency', currency: item.currency || 'INR', maximumFractionDigits: 2 }).format((item.amount_paise || 0) / 100)}</td><td>{formatDate(item.created_at)}</td><td>{formatDate(item.paid_at)}</td><td><StatusPill status={item.status} /></td></tr>)}</tbody></table></div> : <EmptyState title="No payment records" detail="Payments will appear here when they are initiated for an enrollment." />}</section>;
}

function OnboardingPage({ enrollments, selectedEnrollment, tasks, loading, onSelect, onUpdate }) {
  return <div className="onboarding-layout"><section className="panel enrollment-picker"><div className="panel-heading"><div><span className="eyebrow">SELECT ENROLLMENT</span><h3>Student records</h3></div></div>{enrollments.length ? enrollments.map((item) => <button className={`enrollment-option ${selectedEnrollment?.id === item.id ? 'selected' : ''}`} key={item.id} onClick={() => onSelect(item)}><span className="enrollment-icon">▣</span><span><strong>Enrollment #{item.id}</strong><small>Application #{item.application_id}</small></span><Icon name="arrow" size={15} /></button>) : <EmptyState title="No active enrollments" detail="Create an enrollment to generate onboarding tasks." />}</section><section className="panel task-panel"><div className="panel-heading"><div><span className="eyebrow">ONBOARDING CHECKLIST</span><h3>{selectedEnrollment ? `Enrollment #${selectedEnrollment.id}` : 'Select an enrollment'}</h3></div>{selectedEnrollment && <StatusPill status={selectedEnrollment.status} />}</div>{loading ? <div className="loading-inline"><div className="loader" /> Loading tasks…</div> : selectedEnrollment ? tasks.length ? <div className="task-list">{tasks.map((task) => <div className="task-row" key={task.id}><div className={`task-check ${task.status === 'completed' || task.status === 'waived' ? 'done' : ''}`}>{task.status === 'completed' || task.status === 'waived' ? '✓' : '○'}</div><div className="task-copy"><strong>{task.title}</strong><p>{task.description || task.task_key}</p><small>{task.is_required ? 'Required' : 'Optional'} · {titleCase(task.status)}</small></div><div className="task-actions">{task.status !== 'completed' && <button onClick={() => onUpdate(task.id, 'completed')}>Complete</button>}{task.status === 'pending' && <button className="plain-task-action" onClick={() => onUpdate(task.id, 'in_progress')}>Start</button>}</div></div>)}</div> : <EmptyState title="No tasks generated" detail="Tasks will be generated automatically when you select an enrollment." /> : <EmptyState title="Choose an enrollment" detail="Select a student record on the left to view or update their onboarding checklist." />}</section></div>;
}

export default App;
