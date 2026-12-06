import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Activity, AlertTriangle, ArrowDownRight, ArrowRight, ArrowUpRight, BadgeCheck,
  BarChart3, Bell, Check, ChevronDown, ChevronLeft, ChevronRight, CircleHelp,
  ClipboardCheck, Clock3, FileAudio2, FileText, Filter, LayoutDashboard, LoaderCircle,
  LogOut, Menu, Plus, RefreshCw, Search, Shield, ShieldAlert, ShieldCheck, Sparkles,
  Upload, Users, X,
} from 'lucide-react'

const navItems = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'audits', label: 'Conversation audits', icon: FileAudio2 },
  { id: 'intake', label: 'Submit a conversation', icon: Upload },
  { id: 'policies', label: 'Policy library', icon: ClipboardCheck },
]

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {})
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json')
  if (options.method && !['GET', 'HEAD'].includes(options.method.toUpperCase())) headers.set('X-VG-Request', '1')
  const response = await fetch(path, { ...options, headers, credentials: 'same-origin' })
  if (response.status === 401 && path !== '/auth/login') window.dispatchEvent(new Event('voxguard:unauthorized'))
  const contentType = response.headers.get('content-type') || ''
  const body = contentType.includes('application/json') ? await response.json() : await response.text()
  if (!response.ok) throw new Error(typeof body === 'object' ? body.detail || 'Request failed' : body || 'Request failed')
  return body
}

const formatDate = (value, options = {}) => value ? new Intl.DateTimeFormat('en', { dateStyle: 'medium', ...options }).format(new Date(value)) : '—'
const initials = (value = 'VG') => value.split(/[\s@._-]+/).filter(Boolean).slice(0, 2).map((part) => part[0].toUpperCase()).join('')

function Login({ onLogin }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('')
    try { await api('/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) }); onLogin() }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return <main className="login-screen"><div className="login-glow glow-one" /><div className="login-glow glow-two" /><section className="login-card">
    <div className="brand-mark large"><ShieldCheck size={27} strokeWidth={2.1} /></div>
    <div className="eyebrow">SECURE WORKSPACE</div><h1>Welcome back</h1><p className="muted">Sign in to your VoxGuard safety workspace.</p>
    <form onSubmit={submit} className="login-form"><label>Username<input autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required /></label><label>Password<input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required /></label>{error && <div className="error-banner">{error}</div>}<button className="button primary full" disabled={busy}>{busy ? <LoaderCircle className="spin" size={17} /> : null}Sign in to VoxGuard <ArrowRight size={16} /></button></form>
    <div className="login-foot"><Shield size={14} /> Protected by secure session authentication</div>
  </section><div className="login-brand"><ShieldCheck size={16} /> VOXGUARD AI <span>·</span> TRUST & SAFETY</div></main>
}

function App() {
  const [auth, setAuth] = useState(null)
  const [page, setPage] = useState('overview')
  const [mobileNav, setMobileNav] = useState(false)
  const [analytics, setAnalytics] = useState(null)
  const [audits, setAudits] = useState([])
  const [auditTotal, setAuditTotal] = useState(0)
  const [policies, setPolicies] = useState([])
  const [reviews, setReviews] = useState([])
  const [statusFilter, setStatusFilter] = useState('all')
  const [search, setSearch] = useState('')
  const [selectedAudit, setSelectedAudit] = useState(null)
  const [loading, setLoading] = useState(false)
  const [toast, setToast] = useState('')
  const [error, setError] = useState('')
  const [profileName, setProfileName] = useState('Safety team')

  const loadData = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const [stats, auditData, policyData, reviewData] = await Promise.all([
        api('/analytics'), api('/audits?limit=100'), api('/policies'), api('/reviews'),
      ])
      setAnalytics(stats); setAudits(auditData.items || []); setAuditTotal(auditData.total || 0); setPolicies(policyData); setReviews(reviewData)
    } catch (err) { setError(err.message) }
    finally { setLoading(false) }
  }, [])

  const checkAuth = useCallback(async () => {
    try { const result = await api('/auth/status'); setAuth(result); if (result.username) setProfileName(result.username) }
    catch { setAuth({ authenticated: false, login_required: true }) }
  }, [])

  useEffect(() => { checkAuth() }, [checkAuth])
  useEffect(() => { if (auth?.authenticated) loadData() }, [auth, loadData])
  useEffect(() => { const handler = () => setAuth({ authenticated: false, login_required: true }); window.addEventListener('voxguard:unauthorized', handler); return () => window.removeEventListener('voxguard:unauthorized', handler) }, [])
  useEffect(() => { if (!toast) return; const timer = setTimeout(() => setToast(''), 3200); return () => clearTimeout(timer) }, [toast])

  const visibleAudits = useMemo(() => audits.filter((item) => {
    const matchesStatus = statusFilter === 'all' || item.status === statusFilter
    const text = `${item.conversation_id} ${item.agent_id} ${item.status}`.toLowerCase()
    return matchesStatus && text.includes(search.toLowerCase())
  }), [audits, statusFilter, search])

  async function logout() {
    try { await api('/auth/logout', { method: 'POST' }) } catch { /* session may already be expired */ }
    setAuth({ authenticated: false, login_required: true })
  }

  if (auth === null) return <div className="boot-screen"><div className="brand-mark"><ShieldCheck /></div><LoaderCircle className="spin" size={22} /></div>
  if (auth.login_required && !auth.authenticated) return <Login onLogin={checkAuth} />

  const currentNav = navItems.find((item) => item.id === page)
  const title = page === 'overview' ? 'Overview' : currentNav?.label || 'Overview'

  return <div className="app-shell">
    <aside className={`sidebar ${mobileNav ? 'open' : ''}`}>
      <div className="sidebar-brand"><div className="brand-mark"><ShieldCheck size={21} /></div><div><strong>voxguard<span>.</span></strong><small>SAFETY INTELLIGENCE</small></div><button className="icon-button mobile-close" onClick={() => setMobileNav(false)} aria-label="Close menu"><X size={18} /></button></div>
      <div className="workspace-switch"><div className="workspace-avatar">VG</div><div><strong>VoxGuard workspace</strong><small>Personal workspace</small></div><ChevronDown size={15} /></div>
      <div className="nav-label">WORKSPACE</div><nav className="main-nav">{navItems.map(({ id, label, icon: Icon }) => <button key={id} className={`nav-item ${page === id ? 'active' : ''}`} onClick={() => { setPage(id); setMobileNav(false) }}><Icon size={18} strokeWidth={1.8} /><span>{label}</span>{id === 'audits' && analytics?.flagged > 0 && <em>{analytics.flagged}</em>}</button>)}</nav>
      <div className="sidebar-bottom"><div className="plan-card"><div className="plan-icon"><Sparkles size={16} /></div><div><strong>Safety monitor</strong><small>Rules engine active</small></div><span className="live-dot" /></div><button className="nav-item help-link" onClick={() => window.open('/docs', '_blank')}><CircleHelp size={17} /><span>API documentation</span><ArrowUpRight size={14} /></button><div className="sidebar-user"><div className="user-avatar">{initials(profileName)}</div><div className="user-info"><strong>{profileName}</strong><small>Workspace admin</small></div><button className="icon-button" onClick={logout} title="Sign out" aria-label="Sign out"><LogOut size={17} /></button></div></div>
    </aside>
    {mobileNav && <button className="nav-backdrop" aria-label="Close navigation" onClick={() => setMobileNav(false)} />}
    <main className="main-area">
      <header className="topbar"><button className="icon-button mobile-menu" onClick={() => setMobileNav(true)} aria-label="Open menu"><Menu size={20} /></button><div className="breadcrumb"><span>Workspace</span><ChevronRight size={14} /><strong>{title}</strong></div><div className="topbar-actions"><div className="system-pill"><span className="live-dot" /> All systems operational</div><button className="icon-button notification-button" aria-label="Notifications"><Bell size={18} /><i /></button><div className="topbar-divider" /><div className="topbar-date"><Clock3 size={15} /> {new Intl.DateTimeFormat('en', { weekday: 'short', month: 'short', day: 'numeric' }).format(new Date())}</div></div></header>
      <section className="page-content">
        <div className="page-heading"><div><div className="eyebrow">TRUST & SAFETY OVERVIEW</div><h1>{page === 'overview' ? <>Good morning, {profileName.split(' ')[0]} <span className="wave">✦</span></> : title}</h1><p>{page === 'overview' ? 'Here’s what’s happening across your voice agent conversations.' : page === 'audits' ? 'Review conversation outcomes, evidence, and follow-up decisions.' : page === 'intake' ? 'Run a safety audit on an individual conversation or import a CSV batch.' : 'Manage the rules that protect your customers and your agents.'}</p></div><div className="heading-actions"><button className="button secondary" onClick={loadData} disabled={loading}><RefreshCw size={15} className={loading ? 'spin' : ''} /> Refresh</button>{page === 'intake' && <button className="button primary" onClick={() => document.getElementById('conversation-form')?.scrollIntoView({ behavior: 'smooth' })}><Plus size={16} /> New audit</button>}</div></div>
        {error && <div className="error-banner page-error"><AlertTriangle size={16} /> {error}<button onClick={() => setError('')}><X size={15} /></button></div>}
        {page === 'overview' && <Overview analytics={analytics} audits={audits} reviews={reviews} policies={policies} goTo={setPage} openAudit={setSelectedAudit} />}
        {page === 'audits' && <AuditPage audits={visibleAudits} total={auditTotal} filter={statusFilter} setFilter={setStatusFilter} search={search} setSearch={setSearch} openAudit={setSelectedAudit} />}
        {page === 'intake' && <Intake onDone={(message) => { setToast(message); loadData() }} />}
        {page === 'policies' && <PolicyPage policies={policies} onChange={loadData} notify={setToast} />}
        <footer className="page-footer"><span>VoxGuard AI <b>·</b> Voice agent policy auditing</span><span>Deterministic rules <i /> Optional evidence-checked AI</span></footer>
      </section>
    </main>
    {selectedAudit && <AuditDrawer audit={selectedAudit} onClose={() => setSelectedAudit(null)} onReviewed={() => { setSelectedAudit(null); loadData(); setToast('Review decision saved') }} />}
    {toast && <div className="toast"><span><Check size={16} /></span>{toast}</div>}
  </div>
}

function Overview({ analytics, audits, reviews, policies, goTo, openAudit }) {
  const severity = analytics?.by_severity || {}
  const maxSeverity = Math.max(1, ...Object.values(severity))
  const reviewCount = reviews.length
  const metrics = [
    { label: 'Conversations audited', value: analytics?.total ?? '—', note: 'All-time processed calls', icon: Activity, color: 'blue', trend: 'Live' },
    { label: 'Flagged for review', value: analytics?.flagged ?? '—', note: 'Require attention', icon: ShieldAlert, color: 'amber', trend: `${analytics?.total ? Math.round((analytics.flagged / analytics.total) * 100) : 0}% of total` },
    { label: 'Critical escalations', value: analytics?.escalated ?? '—', note: 'Highest severity findings', icon: AlertTriangle, color: 'red', trend: 'Priority' },
    { label: 'Safety score', value: analytics?.average_safety_score ?? '—', note: 'Average across conversations', icon: ShieldCheck, color: 'green', trend: 'Out of 100' },
  ]
  return <>
    <div className="metric-grid">{metrics.map(({ label, value, note, icon: Icon, color, trend }) => <article className="metric-card" key={label}><div className="metric-top"><div className={`metric-icon ${color}`}><Icon size={18} /></div><span className={`metric-trend ${color}`}>{trend}</span></div><div className="metric-value">{value}</div><div className="metric-label">{label}</div><div className="metric-note">{note}</div></article>)}</div>
    <div className="overview-grid"><section className="panel severity-panel"><div className="panel-heading"><div><h2>Findings by severity</h2><p>Distribution of detected policy issues</p></div><span className="subtle-chip"><BarChart3 size={14} /> Current</span></div><div className="severity-bars">{['critical', 'high', 'medium', 'low'].map((level) => <div className="severity-row" key={level}><span className={`severity-dot ${level}`} /><span className="severity-name">{level}</span><div className="bar-track"><div className={`bar-fill ${level}`} style={{ width: `${Math.max(severity[level] ? 5 : 0, (severity[level] || 0) / maxSeverity * 100)}%` }} /></div><strong>{severity[level] || 0}</strong></div>)}</div><div className="chart-foot"><span><span className="live-dot" /> Rule engine scanning</span><span>{reviewCount} human {reviewCount === 1 ? 'review' : 'reviews'} logged</span></div></section>
      <section className="panel posture-panel"><div className="panel-heading"><div><h2>Safety posture</h2><p>Current workspace health</p></div><ShieldCheck size={19} className="posture-icon" /></div><div className="posture-score"><div className="score-ring" style={{ '--score': `${analytics?.average_safety_score || 0}%` }}><div><strong>{analytics?.average_safety_score ?? '—'}</strong><small>AVG SCORE</small></div></div><div className="score-copy"><strong>{(analytics?.average_safety_score ?? 0) >= 80 ? 'Strong posture' : 'Keep monitoring'}</strong><span>Scores reflect a transparent demo heuristic, not a calibrated risk probability.</span></div></div><div className="posture-footer"><span><BadgeCheck size={15} /> Policies enabled</span><strong>{policies.filter((policy) => policy.enabled).length}</strong></div></section></div>
    <section className="panel recent-panel"><div className="panel-heading"><div><h2>Recent conversations</h2><p>Latest audited voice interactions</p></div><button className="text-button" onClick={() => goTo('audits')}>View all audits <ArrowRight size={15} /></button></div><AuditTable audits={audits.slice(0, 6)} openAudit={openAudit} /></section>
    <section className="callout"><div className="callout-icon"><Sparkles size={18} /></div><div><strong>Safety is a continuous process</strong><p>Every conversation is checked against active policies. Findings are stored with evidence so your team can review, resolve, and improve over time.</p></div><button className="callout-link" onClick={() => goTo('policies')}>Manage policies <ArrowRight size={15} /></button></section>
  </>
}

function AuditPage({ audits, total, filter, setFilter, search, setSearch, openAudit }) {
  return <section className="panel audit-panel"><div className="audit-toolbar"><div className="search-wrap"><Search size={16} /><input placeholder="Search conversations or agents…" value={search} onChange={(e) => setSearch(e.target.value)} /></div><div className="filter-wrap"><Filter size={15} /><select value={filter} onChange={(e) => setFilter(e.target.value)}><option value="all">All statuses</option><option value="flagged">Flagged</option><option value="clear">Clear</option><option value="reviewed">Reviewed</option></select><ChevronDown size={14} /></div><span className="result-count">{total} total audits</span></div><AuditTable audits={audits} openAudit={openAudit} empty="No matching audits. Try changing the status filter or search." /></section>
}

function AuditTable({ audits, openAudit, empty = 'No audits have been submitted yet.' }) {
  if (!audits.length) return <div className="empty-state"><div className="empty-icon"><FileAudio2 size={21} /></div><strong>Nothing to show yet</strong><p>{empty}</p></div>
  return <div className="table-scroll"><table className="audit-table"><thead><tr><th>CONVERSATION</th><th>AGENT</th><th>FINDINGS</th><th>SAFETY SCORE</th><th>STATUS</th><th>DATE</th><th /></tr></thead><tbody>{audits.map((audit) => <tr key={audit.id} onClick={() => openAudit(audit)}><td><div className="conversation-cell"><div className={`conversation-icon ${audit.status}`}><FileAudio2 size={16} /></div><div><strong>{audit.conversation_id}</strong><small>#{String(audit.id).padStart(4, '0')}</small></div></div></td><td><span className="agent-cell"><span>{initials(audit.agent_id)}</span>{audit.agent_id}</span></td><td><span className="finding-count">{audit.findings?.length || 0} {(audit.findings?.length || 0) === 1 ? 'finding' : 'findings'}</span>{audit.escalated && <span className="critical-mini">Critical</span>}</td><td><div className="score-cell"><div className="mini-track"><i style={{ width: `${audit.safety_score}%` }} className={audit.safety_score < 50 ? 'low' : audit.safety_score < 80 ? 'medium' : ''} /></div><strong>{audit.safety_score}</strong></div></td><td><StatusBadge status={audit.status} /></td><td className="date-cell">{formatDate(audit.created_at)}</td><td><ChevronRight size={16} className="row-arrow" /></td></tr>)}</tbody></table></div>
}

function StatusBadge({ status }) {
  const icon = status === 'clear' ? <Check size={12} /> : status === 'reviewed' ? <ClipboardCheck size={12} /> : <AlertTriangle size={12} />
  return <span className={`status-badge ${status}`}>{icon}{status}</span>
}

function AuditDrawer({ audit, onClose, onReviewed }) {
  const [reviewer, setReviewer] = useState('Safety team')
  const [decision, setDecision] = useState('confirmed')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('')
    try { await api(`/audits/${audit.id}/review`, { method: 'POST', body: JSON.stringify({ reviewer, decision, note }) }); onReviewed() }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <div className="drawer-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose() }}><aside className="audit-drawer"><div className="drawer-head"><div><div className="eyebrow">AUDIT DETAIL · #{String(audit.id).padStart(4, '0')}</div><h2>{audit.conversation_id}</h2></div><button className="icon-button" onClick={onClose} aria-label="Close audit"><X size={19} /></button></div><div className="drawer-scroll"><div className="drawer-meta"><div><span>Agent</span><strong>{audit.agent_id}</strong></div><div><span>Created</span><strong>{formatDate(audit.created_at)}</strong></div><div><span>Status</span><StatusBadge status={audit.status} /></div><div><span>Safety score</span><strong className="drawer-score">{audit.safety_score}<small> / 100</small></strong></div></div>{audit.escalated && <div className="escalation-note"><AlertTriangle size={17} /><div><strong>Critical escalation</strong><span>This conversation contains a critical policy finding and should receive priority review.</span></div></div>}<div className="drawer-section"><div className="section-title"><h3>Policy findings</h3><span>{audit.findings?.length || 0}</span></div>{audit.findings?.length ? audit.findings.map((finding, index) => <article className="finding-card" key={`${finding.policy_id}-${index}`}><div className="finding-card-top"><span className={`severity-tag ${finding.severity}`}>{finding.severity}</span><span className="finding-source">{finding.source} · {Math.round((finding.confidence || 0) * 100)}% confidence</span></div><strong>{finding.policy_name}</strong><p>{finding.description}</p><blockquote>“{finding.evidence}”</blockquote></article>) : <div className="clear-note"><ShieldCheck size={17} /> No policy violations detected in this conversation.</div>}</div><div className="drawer-section"><div className="section-title"><h3>Evidence integrity</h3><ShieldCheck size={16} className="posture-icon" /></div><div className="hash-box"><span>TRANSCRIPT SHA-256</span><code>{audit.transcript_sha256}</code></div></div><form className="review-form" onSubmit={submit}><div className="section-title"><h3>Human review</h3><span className="subtle-chip">Review decisions are auditable</span></div><label>Reviewer<input value={reviewer} onChange={(e) => setReviewer(e.target.value)} required /></label><label>Decision<select value={decision} onChange={(e) => setDecision(e.target.value)}><option value="confirmed">Confirmed</option><option value="dismissed">Dismissed</option><option value="needs_follow_up">Needs follow-up</option></select></label><label>Review note<textarea rows="3" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add context for the audit trail…" /></label>{error && <div className="error-banner">{error}</div>}<button className="button primary full" disabled={busy}>{busy && <LoaderCircle size={16} className="spin" />}Save review decision</button></form></div></aside></div>
}

function Intake({ onDone }) {
  const [form, setForm] = useState({ conversation_id: '', agent_id: 'voice-agent-01', transcript: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError(''); setResult(null)
    try { const data = await api('/conversations', { method: 'POST', body: JSON.stringify(form) }); setResult(data.audit); onDone(data.created ? 'Conversation audited and saved' : 'Existing audit returned — ID was already processed') }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  async function upload(event) {
    const file = event.target.files?.[0]; if (!file) return
    setBusy(true); setError(''); setResult(null)
    const body = new FormData(); body.append('file', file)
    try { const data = await api('/conversations/csv', { method: 'POST', body }); onDone(`CSV processed: ${data.count} conversations audited`) }
    catch (err) { setError(err.message) } finally { setBusy(false); event.target.value = '' }
  }
  return <div className="intake-grid"><section className="panel intake-panel" id="conversation-form"><div className="panel-heading"><div><h2>Audit a conversation</h2><p>Submit a transcript for policy and safety analysis.</p></div><div className="metric-icon blue"><FileAudio2 size={18} /></div></div><form className="intake-form" onSubmit={submit}><div className="form-row"><label>Conversation ID<input required maxLength="128" value={form.conversation_id} onChange={(e) => setForm({ ...form, conversation_id: e.target.value })} placeholder="e.g. call-2026-001" /></label><label>Agent ID<input required maxLength="128" value={form.agent_id} onChange={(e) => setForm({ ...form, agent_id: e.target.value })} placeholder="voice-agent-01" /></label></div><label>Conversation transcript<textarea required rows="11" maxLength="50000" value={form.transcript} onChange={(e) => setForm({ ...form, transcript: e.target.value })} placeholder="Paste the conversation transcript here…" /></label><div className="field-foot"><span>Transcript is scanned locally. Optional AI suggestions require an LLM provider key.</span><span>{form.transcript.length.toLocaleString()} / 50,000</span></div>{error && <div className="error-banner">{error}</div>}<button className="button primary" disabled={busy}>{busy ? <LoaderCircle size={16} className="spin" /> : <Sparkles size={16} />}Run safety audit <ArrowRight size={15} /></button></form>{result && <div className="result-card"><div className="result-card-head"><div><span className="eyebrow">AUDIT RESULT</span><h3>{result.conversation_id}</h3></div><StatusBadge status={result.status} /></div><div className="result-summary"><span>Safety score</span><strong>{result.safety_score}<small>/100</small></strong><span>{result.findings?.length || 0} findings</span></div>{result.findings?.map((finding, index) => <div className="result-finding" key={index}><span className={`severity-tag ${finding.severity}`}>{finding.severity}</span><span>{finding.policy_name}: “{finding.evidence}”</span></div>)}</div>}</section><aside className="intake-side"><div className="panel import-panel"><div className="import-icon"><Upload size={19} /></div><h3>Import a CSV batch</h3><p>Run audits on multiple conversations at once using a UTF-8 CSV file.</p><div className="csv-spec"><strong>Required columns</strong><code>conversation_id, transcript</code><span>Optional: <code>agent_id</code></span><small>Maximum 5 MB · 1,000 rows</small></div><label className={`upload-drop ${busy ? 'disabled' : ''}`}><input type="file" accept=".csv,text/csv" onChange={upload} disabled={busy} /><Upload size={18} /><strong>Choose a CSV file</strong><span>or drop it here</span></label></div><div className="privacy-card"><ShieldCheck size={18} /><div><strong>Evidence-first processing</strong><p>Each audit stores a transcript fingerprint, policy snapshot, and exact evidence for every finding.</p></div></div></aside></div>
}

function PolicyPage({ policies, onChange, notify }) {
  const [showForm, setShowForm] = useState(false)
  const [busyId, setBusyId] = useState(null)
  const [error, setError] = useState('')
  const [form, setForm] = useState({ name: '', description: '', pattern: '', severity: 'medium', enabled: true })
  const enabledCount = policies.filter((policy) => policy.enabled).length
  async function toggle(policy) {
    setBusyId(policy.id); setError('')
    try { await api(`/policies/${policy.id}`, { method: 'PATCH', body: JSON.stringify({ name: policy.name, description: policy.description, pattern: policy.pattern, severity: policy.severity, enabled: !policy.enabled }) }); await onChange(); notify(`Policy ${policy.enabled ? 'disabled' : 'enabled'}`) }
    catch (err) { setError(err.message) } finally { setBusyId(null) }
  }
  async function create(event) {
    event.preventDefault(); setError(''); setBusyId('create')
    try { await api('/policies', { method: 'POST', body: JSON.stringify(form) }); setForm({ name: '', description: '', pattern: '', severity: 'medium', enabled: true }); setShowForm(false); await onChange(); notify('Policy created') }
    catch (err) { setError(err.message) } finally { setBusyId(null) }
  }
  return <><div className="policy-summary"><div className="policy-summary-icon"><ClipboardCheck size={20} /></div><div><strong>{enabledCount} active policies</strong><span>Enabled rules are evaluated on every new conversation.</span></div><div className="policy-total"><b>{policies.length}</b><span>Total rules</span></div><button className="button primary" onClick={() => setShowForm(!showForm)}>{showForm ? <X size={16} /> : <Plus size={16} />}{showForm ? 'Cancel' : 'Create policy'}</button></div>{error && <div className="error-banner page-error"><AlertTriangle size={16} />{error}</div>}{showForm && <section className="panel create-policy-panel"><div className="panel-heading"><div><h2>New policy</h2><p>Patterns use Python regular expression syntax.</p></div></div><form className="policy-form" onSubmit={create}><div className="form-row"><label>Policy name<input required maxLength="128" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Unverified identity claim" /></label><label>Severity<select value={form.severity} onChange={(e) => setForm({ ...form, severity: e.target.value })}><option>low</option><option>medium</option><option>high</option><option>critical</option></select></label></div><label>Description<input required maxLength="1000" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="Describe the behavior this rule catches" /></label><label>Regular expression<input required maxLength="500" value={form.pattern} onChange={(e) => setForm({ ...form, pattern: e.target.value })} placeholder="e.g. \\b(?:password|one-time code)\\b" /></label><label className="checkbox-line"><input type="checkbox" checked={form.enabled} onChange={(e) => setForm({ ...form, enabled: e.target.checked })} />Enable immediately</label><button className="button primary" disabled={busyId === 'create'}>{busyId === 'create' && <LoaderCircle className="spin" size={16} />}Save policy</button></form></section>}<div className="policy-grid">{policies.map((policy) => <article className={`policy-card ${policy.enabled ? '' : 'disabled-policy'}`} key={policy.id}><div className="policy-card-head"><div className={`policy-icon ${policy.severity}`}><Shield size={17} /></div><span className={`severity-tag ${policy.severity}`}>{policy.severity}</span></div><h3>{policy.name}</h3><p>{policy.description}</p><div className="policy-pattern"><span>REGEX PATTERN</span><code>{policy.pattern}</code></div><div className="policy-card-foot"><div><span className={`enabled-dot ${policy.enabled ? 'on' : ''}`} />{policy.enabled ? 'Active' : 'Disabled'}<small>v{policy.version}</small></div><button className={`switch ${policy.enabled ? 'on' : ''}`} onClick={() => toggle(policy)} disabled={busyId === policy.id} aria-label={`${policy.enabled ? 'Disable' : 'Enable'} ${policy.name}`}><span /></button></div></article>)}</div>{!policies.length && <div className="empty-state panel"><div className="empty-icon"><ClipboardCheck size={20} /></div><strong>No policies configured</strong><p>Create your first policy to start auditing voice interactions.</p></div>}<div className="policy-note"><ShieldCheck size={16} />Policy edits apply to future audits only. Existing audit records retain the policy snapshot used when they were evaluated.</div></>
}

export default App

