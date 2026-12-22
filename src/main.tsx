import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Activity, ArrowDownRight, ArrowRight, Bookmark, ChartNoAxesCombined, ChevronDown, CircleHelp, Clock3,
  Database, GitFork, Layers3, ListTree, Microscope, Plus, Search, ShieldCheck, Terminal } from 'lucide-react'
import { api, post, type Evidence, type Evaluation, type RecordSummary, type Snapshot } from './api'
import { DataTable, Results, time } from './results'
import './style.css'

const datasets = [
  { id: 'commerce', label: 'Commerce', prompt: 'Show monthly gross sales for paid orders in 2024, sorted by month.' },
  { id: 'subscriptions', label: 'Subscriptions', prompt: 'Show the number of active subscriptions by plan name.' },
  { id: 'operations', label: 'Operations', prompt: 'Count late deliveries by warehouse name.' },
]
const navigation = [
  { id: 'studio', label: 'Investigation Studio', icon: Terminal },
  { id: 'schema', label: 'Schema Explorer', icon: Layers3 },
  { id: 'evaluation', label: 'Evaluation Lab', icon: Microscope },
  { id: 'activity', label: 'Activity', icon: Activity },
] as const
type View = typeof navigation[number]['id']
const pending = (status?: string) => status === 'running' || status === 'cancelling'
const titlify = (text: string) => text.replaceAll('_', ' ')
const score = (n: number, d: number) => d ? `${n}/${d}` : '—'

function SchemaExplorer({ schema, retrieved }: { schema?: Snapshot; retrieved: string[] }) {
  const [tableName, setTableName] = useState('')
  if (!schema) return <p className="notice">Loading snapshot metadata…</p>
  const active = tableName in schema.tables ? tableName : Object.keys(schema.tables)[0]
  const table = schema.tables[active]
  return <div className="schema-layout">
    <section className="panel schema-inventory"><h2>Tables</h2><div className="table-list">
      {Object.keys(schema.tables).map(name => <button className={active === name ? 'selected' : ''} key={name}
        aria-pressed={active === name} onClick={() => setTableName(name)}><Database size={15} /> {name}
        {retrieved.includes(name) && <span className="retrieved-dot" title="Retrieved context" />}</button>)}
    </div><h2>Business glossary</h2><dl>{Object.entries(schema.glossary).map(([key, value]) =>
      <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl></section>
    <section className="panel schema-detail"><div className="panel-heading"><h2>{active}</h2>
      <span className="tag">{table.columns.length} columns</span></div>
      <div className="scroll-table" tabIndex={0} role="region" aria-label="Column metadata"><table>
        <thead><tr><th>Column</th><th>Type</th><th>Constraints</th></tr></thead><tbody>{table.columns.map(column =>
          <tr key={column.name}><td className="mono">{column.name}</td><td>{column.type}</td>
            <td>{column.primary_key ? 'Primary key' : column.nullable ? 'Nullable' : 'Required'}</td></tr>)}</tbody>
      </table></div>
      <h3>Relationships</h3>
      {!table.relationships.length && <p className="muted">No outgoing foreign keys.</p>}
      <div className="relations">{table.relationships.map(edge => <button key={edge.from}
        onClick={() => setTableName(edge.table)}><code>{active}.{edge.from}</code><ArrowRight size={17} />
        <code>{edge.table}.{edge.to}</code></button>)}</div>
      <h3>Indexes</h3><p className="mono muted">{table.indexes.join(', ') || 'No explicit indexes.'}</p>
      <details><summary>Snapshot provenance</summary><p>{schema.version} · synthetic SQLite</p><code>{schema.sha256}</code></details>
    </section>
  </div>
}

function Inspector({ evidence }: { evidence: Evidence }) {
  return <div className="inspector">
    {evidence.result && <details open><summary>Executed SQL</summary><pre>{evidence.result.executed_sql}</pre></details>}
    <details open><summary>SQL revisions · {evidence.attempts?.length ?? 0}</summary>
      {evidence.attempts?.map(attempt => <div className="revision" key={attempt.number}>
        <p><strong>Attempt {attempt.number}</strong><span>{attempt.executed ? 'Executed' :
          attempt.validated ? 'Validated' : attempt.error ? titlify(attempt.error.code) : 'Generated'}</span></p>
        {attempt.candidate?.sql && <pre>{attempt.candidate.sql}</pre>}
        {attempt.candidate?.assumptions && <p>Assumption · {attempt.candidate.assumptions}</p>}
        {attempt.error && <p className="error">{attempt.error.message}</p>}
      </div>)}</details>
    {evidence.retrieval && <details><summary>Retrieved schema · {evidence.retrieval.method}</summary>
      <pre>{evidence.retrieval.context}</pre>
      {Object.entries(evidence.retrieval.glossary).map(([term, description]) => <p key={term}><strong>{term}</strong> · {description}</p>)}
    </details>}
    <details><summary>Stage timings and provenance</summary>
      <ul className="traces">{evidence.traces?.map((trace, i) => <li key={i}>
        <span>{titlify(trace.stage)}</span><span>{titlify(trace.status)} · {time(trace.elapsed_ms)}</span></li>)}</ul>
      <pre>{JSON.stringify({ model: evidence.model, provider: evidence.provider, settings: evidence.options,
        prompt: evidence.prompt_version, snapshot: evidence.snapshot }, null, 2)}</pre>
    </details>
  </div>
}

function EvaluationLab({ evaluation }: { evaluation?: Evaluation }) {
  const [suite, setSuite] = useState('small')
  const [schema, setSchema] = useState('all')
  const [version, setVersion] = useState('')
  if (!evaluation) return <p className="notice">Reading evaluation checkpoints…</p>
  if (!evaluation.cases.length) return <p className="notice">No benchmark has been recorded. Run the local evaluation to compare policies.</p>
  const available = [...new Set(evaluation.cases.map(entry => entry.suite))]
  const selected = available.includes(suite) ? suite : available[0]
  const versions = [...new Set(evaluation.summary.filter(row => row.suite === selected).map(row => row.retrieval_version))]
  const activeVersion = versions.includes(version) ? version : versions.at(-1)
  const rows = evaluation.summary.filter(row => row.suite === selected && row.retrieval_version === activeVersion)
  const cases = evaluation.cases.filter(entry => entry.suite === selected &&
    (entry.config.retrieval ?? 'original') === activeVersion && (schema === 'all' || entry.dataset === schema))
  return <div className="lab">
    <section className="panel"><div className="panel-heading"><h2>Policy comparison</h2>
      <div className="lab-filters"><label>Suite <select value={selected} onChange={event => setSuite(event.target.value)}>
        {available.map(choice => <option key={choice}>{choice}</option>)}</select></label>
        {versions.length > 1 && <label>Retrieval <select value={activeVersion} onChange={event => setVersion(event.target.value)}>
          {versions.map(choice => <option key={choice}>{choice}</option>)}</select></label>}</div></div>
      <div className="scroll-table" tabIndex={0} role="region" aria-label="Policy metrics"><table><thead><tr>
        {['Model / policy', 'Cases', 'First correct', 'Final correct', 'Executed', 'Validated', 'Recovered',
          'Rejected unsafe', 'Clarified', 'False rejects', 'Median end-to-end', 'Provider errors'].map(label =>
          <th key={label} scope="col">{label}</th>)}</tr></thead><tbody>{rows.map(row =>
          <tr key={row.run + row.policy}><td><strong>{row.model}</strong><small>{row.policy} · {row.run}</small></td>
            <td>{row.cases}</td><td>{score(row.first_correct, row.query_cases)}</td>
            <td>{score(row.execution_correct, row.query_cases)}</td><td>{score(row.execution_success, row.query_cases)}</td>
            <td>{score(row.first_valid, row.query_cases)}</td><td>{score(row.corrected, row.correction_cases)}</td>
            <td>{score(row.unsafe_rejected, row.unsafe_cases)}</td><td>{score(row.clarified, row.ambiguous_cases)}</td>
            <td>{row.false_rejects}</td><td>{time(row.latency_median_ms)}</td><td>{row.provider_errors}</td></tr>
        )}</tbody></table></div>
      <p className="muted panel-foot">Execution accuracy compares returned rows against the reference answers. Provider failures count as unsuccessful.</p>
      <details className="panel-foot"><summary>Per-schema accuracy and latency ranges</summary>
        <div className="scroll-table" tabIndex={0} role="region" aria-label="Per-schema metrics">
          <table><thead><tr>{['Model / policy', ...datasets.map(item => item.label), 'Median generation', 'Slowest case', 'Observed outcomes']
            .map(label => <th key={label} scope="col">{label}</th>)}</tr></thead><tbody>{rows.map(row =>
            <tr key={row.run + row.policy}><td>{row.model} · {row.policy}</td>{datasets.map(item =>
              <td key={item.id}>{score(row.by_schema[item.id].correct, row.by_schema[item.id].queries)}</td>)}
              <td>{row.generation_median_ms === null ? '—' : time(row.generation_median_ms)}</td>
              <td>{time(row.latency_max_ms)}</td><td>{Object.entries(row.observed_statuses).map(([status, count]) =>
                `${titlify(status)} ${count}`).join(' · ')}</td></tr>)}</tbody></table>
        </div></details>
    </section>
    {!!evaluation.repairs.length && <section className="panel case-list"><div className="panel-heading">
      <h2>Controlled repair experiment</h2></div><p className="muted panel-foot">Each case starts from an injected SQL error.
      Subsequent SQL comes from the named model.</p>{evaluation.repairs.map(entry =>
      <details key={entry.variant + entry.model + entry.dataset}><summary>{entry.variant} · {entry.model} · {entry.dataset}
        <span className={entry.correct ? 'pass' : 'fail'}>{entry.correct ? 'Recovered' : 'Failed'}</span></summary>
        <Inspector evidence={entry.evidence}/></details>)}</section>}
    {!!evaluation.retrieval.length && <section className="panel"><div className="panel-heading"><h2>Required-table retrieval</h2></div>
      <div className="scroll-table" tabIndex={0} role="region" aria-label="Retrieval comparison">
        <table><thead><tr><th>Case</th><th>Retrieval version</th><th>Required tables</th><th>Lexical coverage</th><th>Hybrid coverage</th></tr></thead>
          <tbody>{evaluation.retrieval.map(entry => <tr key={entry.case + entry.variant}><td>{entry.case}</td><td>{entry.variant}</td>
            <td>{entry.required.join(', ')}</td><td>{score(entry.required.filter(name => entry.lexical.includes(name)).length, entry.required.length)}</td>
            <td>{score(entry.required.filter(name => entry.hybrid.includes(name)).length, entry.required.length)}</td></tr>)}</tbody></table>
      </div></section>}
    <section className="panel case-list"><div className="panel-heading"><h2>Benchmark cases</h2><label>Dataset
      <select value={schema} onChange={event => setSchema(event.target.value)}><option value="all">All schemas</option>
        {datasets.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label></div>
      {cases.map((entry, index) => <details key={entry.run + entry.case + entry.policy + index}>
        <summary><span className={entry.correct ? 'pass' : 'fail'}>{entry.correct ? 'Pass' : 'Fail'}</span>
          {entry.evidence.question}<small>{entry.model} · {entry.policy} · {time(entry.evidence.elapsed_ms ?? 0)}</small></summary>
        <p>Expected {entry.expected_status} · Observed {entry.evidence.status}</p>
        {entry.expected && <><h3>Reference results</h3><pre>{entry.reference_sql}</pre><DataTable result={entry.expected} /></>}
        {entry.evidence.result && <><h3>Actual results</h3><DataTable result={entry.evidence.result} /></>}
        <Inspector evidence={entry.evidence} /><details><summary>Run configuration</summary>
          <pre>{JSON.stringify(entry.config, null, 2)}</pre></details>
      </details>)}
    </section>
  </div>
}

function App() {
  const [view, setView] = useState<View>('studio')
  const [dataset, setDataset] = useState('commerce')
  const [model, setModel] = useState('qwen2.5-coder:3b')
  const [schema, setSchema] = useState<Snapshot>()
  const [question, setQuestion] = useState('')
  const [records, setRecords] = useState<RecordSummary[]>([])
  const [evidence, setEvidence] = useState<Evidence>()
  const [parent, setParent] = useState<RecordSummary>()
  const [provider, setProvider] = useState('checking')
  const [evaluation, setEvaluation] = useState<Evaluation>()
  const [resultTab, setResultTab] = useState<'results' | 'inspector'>('results')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const current = datasets.find(item => item.id === dataset)!

  useEffect(() => {
    let current = true
    api<Snapshot>('/datasets/' + dataset).then(item => { if (current) setSchema(item) })
      .catch((failure: Error) => { if (current) setError(failure.message) })
    return () => { current = false }
  }, [dataset])

  useEffect(() => {
    let current = true
    const check = () => api<{ status: string }>('/provider').then(item => { if (current) setProvider(item.status) })
      .catch(() => { if (current) setProvider('offline') })
    void check()
    api<RecordSummary[]>('/history').then(items => { if (current) setRecords(items) })
      .catch((failure: Error) => { if (current) setError(failure.message) })
    const timer = window.setInterval(check, 15000)
    return () => { current = false; window.clearInterval(timer) }
  }, [])

  const job = pending(evidence?.status) ? evidence?.id : undefined
  useEffect(() => {
    if (!job) return
    let current = true
    let timer = 0
    const poll = async () => {
      try {
        const item = await api<Evidence>('/evidence/' + job)
        if (!current) return
        setEvidence(item)
        if (pending(item.status)) {
          timer = window.setTimeout(poll, 550)
        } else {
          setParent(item.status === 'complete' || item.status === 'clarify' ? item : undefined)
          setRecords(await api<RecordSummary[]>('/history'))
        }
      } catch (failure) {
        if (current) {
          setError((failure as Error).message)
          timer = window.setTimeout(poll, 1800)
        }
      }
    }
    timer = window.setTimeout(poll, 350)
    return () => { current = false; window.clearTimeout(timer) }
  }, [job])

  useEffect(() => {
    if (view !== 'evaluation') return
    let current = true
    const refresh = () => api<Evaluation>('/evaluation').then(item => { if (current) setEvaluation(item) })
      .catch((failure: Error) => { if (current) setError(failure.message) })
    void refresh()
    const timer = window.setInterval(refresh, 10000)
    return () => { current = false; window.clearInterval(timer) }
  }, [view])

  const reset = () => { setEvidence(undefined); setParent(undefined); setQuestion(''); setError(''); setResultTab('results') }
  const chooseDataset = (next: string) => { reset(); setDataset(next); setSchema(undefined) }
  const openEvidence = async (item: RecordSummary) => {
    if (job) return
    try {
      const saved = await api<Evidence>('/evidence/' + item.id)
      if (item.dataset !== dataset) setSchema(undefined)
      setDataset(item.dataset); setEvidence(saved); setResultTab('results'); setView('studio')
      setParent(saved.status === 'complete' || saved.status === 'clarify' ? saved : undefined)
      setQuestion(''); setError('')
    } catch (failure) { setError((failure as Error).message) }
  }
  const submit = async () => {
    const input = question.trim()
    if (input.length < 3 || job || submitting) return
    setSubmitting(true); setError('')
    try {
      setEvidence(await post<Evidence>('/ask', { dataset, question: input, model, parent: parent?.id }))
      setQuestion(''); setResultTab('results')
    } catch (failure) { setError((failure as Error).message) }
    finally { setSubmitting(false) }
  }
  const save = async (item: Evidence) => {
    try {
      await post('/evidence/' + item.id + '/save')
      setEvidence({ ...item, saved: true })
      setRecords(await api<RecordSummary[]>('/history'))
    } catch (failure) { setError((failure as Error).message) }
  }
  const switchView = (next: View) => { setView(next); setError('') }
  const activeSchema = schema?.id === dataset ? schema : undefined
  const recent = records.filter(item => item.dataset === dataset).slice(0, 5)
  const names = Object.keys(activeSchema?.tables ?? {})
  return <div className="shell">
    <a className="skip" href="#workspace">Skip to workspace</a>
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Terminal size={22} /></div>
        <div>QueryPilot<small>DATA WORKBENCH</small></div></div>
      <nav aria-label="Workspace">{navigation.map(({ id, label, icon: Icon }) =>
        <button key={id} className={view === id ? 'active' : ''} aria-current={view === id ? 'page' : undefined}
          onClick={() => switchView(id)}><Icon size={17} />{label}</button>)}</nav>
      <div className="sidebar-bottom"><span className={`connection ${provider}`} />
        <span>{provider === 'fixture' ? 'Fixture mode' : provider === 'connected' ? 'Ollama connected' :
          provider === 'checking' ? 'Checking Ollama' : 'Ollama offline'}<small>Local workspace</small></span></div>
    </aside>
    <div className="workspace">
      <header className="topbar"><div><span>Workspace</span><span className="slash">/</span>
        <strong>{navigation.find(item => item.id === view)?.label}</strong></div>
        <label className="dataset-picker"><Database size={16}/><select aria-label="Dataset"
          disabled={!!job || submitting} value={dataset} onChange={event => chooseDataset(event.target.value)}>
          {datasets.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}</select><ChevronDown size={14}/></label>
      </header>
      <main id="workspace" tabIndex={-1}>
        <div className="page-heading"><div><h1>{navigation.find(item => item.id === view)?.label}</h1>
          <p>{view === 'studio' ? 'Ask questions across relational data and inspect the evidence.' :
            view === 'schema' ? 'Inspect the tables, relationships and business definitions behind a snapshot.' :
            view === 'evaluation' ? 'Compare local models and generation policies against frozen reference answers.' :
            'Revisit saved evidence and branch from previous questions.'}</p></div>
          {view === 'studio' && <button className="secondary" disabled={!!job || submitting} onClick={reset}><Plus size={16}/> New investigation</button>}
        </div>
        {error && <p role="alert" className="notice error">{error}</p>}
        {view === 'studio' && <div className="studio-layout">
          <div className="studio-main">
            <form className="panel composer" onSubmit={event => { event.preventDefault(); void submit() }}>
              <div className="composer-title"><Search size={18}/><label htmlFor="question">Ask a question</label></div>
              {parent && <div className="branch"><GitFork size={14} /> <span>Following up on {parent.question}</span>
                <button type="button" onClick={() => setParent(undefined)} disabled={!!job}>Clear</button></div>}
              <textarea id="question" value={question} onChange={event => setQuestion(event.target.value)}
                rows={3} maxLength={1200} placeholder="What would you like to know about this dataset?"
                onKeyDown={event => { if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
                  event.preventDefault(); void submit()
                } }} />
              <div className="composer-foot"><label>Model <select value={model} onChange={event => setModel(event.target.value)}
                disabled={!!job || submitting}><option value="qwen2.5-coder:3b">Qwen2.5-Coder 3B</option>
                <option value="qwen3:4b">Qwen3 4B</option></select></label>
                <button className="primary" disabled={question.trim().length < 3 || !!job || submitting} type="submit">Run investigation <ArrowRight size={17}/></button></div>
            </form>
            {!evidence && <section className="panel evidence-empty"><div className="empty-icon"><ChartNoAxesCombined size={26}/></div>
              <h2>Start with a question</h2><p>Results, SQL revisions and validation evidence will appear here.</p>
              <button className="example" onClick={() => { setQuestion(current.prompt); document.getElementById('question')?.focus() }}>
                <ArrowDownRight size={16}/> {current.prompt}</button>
            </section>}
            {job && <section className="panel waiting" aria-live="polite"><span className="spinner"/>
              <p>{evidence?.status === 'cancelling' ? 'Cancellation requested' : 'Investigation running'}</p>
              <button className="secondary" disabled={evidence?.status === 'cancelling'} onClick={() => {
                post<Evidence>('/evidence/' + job + '/cancel').then(setEvidence).catch((failure: Error) => setError(failure.message))
              }}>Cancel</button></section>}
            {evidence && !job && <section className="panel result-panel" aria-label="Investigation evidence">
              <div className="panel-heading"><div><span className="tag">{evidence.status}</span>
                <h2>{evidence.question}</h2></div><button className="secondary" onClick={() => void save(evidence)} disabled={evidence.saved}>
                <Bookmark size={15}/>{evidence.saved ? 'Saved' : 'Save'}</button></div>
              <div className="tabs" role="group" aria-label="Evidence views">
                <button aria-pressed={resultTab === 'results'} onClick={() => setResultTab('results')}><ChartNoAxesCombined size={16}/> Results</button>
                <button aria-pressed={resultTab === 'inspector'} onClick={() => setResultTab('inspector')}><ListTree size={16}/> Query inspector</button>
              </div>
              <div className="result-body">{resultTab === 'results' ? <Results evidence={evidence} /> : <Inspector evidence={evidence} />}</div>
            </section>}
          </div>
          <aside className="context">
            <section className="panel"><div className="context-head"><Database size={17}/><h2>Dataset context</h2></div>
              <div className="context-body"><strong>{current.label}</strong><div className="context-meta"><span>SQLite</span><span>Synthetic</span></div>
                <div className="tables-caption"><span>Tables</span><span>{names.length}</span></div>
                {names.map(name => <div className="table-name" key={name}><Layers3 size={14}/><code>{name}</code>
                  {evidence?.retrieval?.tables.includes(name) && <span className="retrieved-dot" title="Retrieved context"/>}</div>)}
                <button className="text-button" onClick={() => switchView('schema')}>Explore schema <ArrowRight size={15}/></button>
              </div>
            </section>
            <section className="panel"><div className="context-head"><Clock3 size={17}/><h2>Recent questions</h2></div>
              <div className="context-body">{!recent.length && <p className="muted">Questions appear here after an investigation.</p>}
                {recent.map(item => <button key={item.id} className="history-link" disabled={!!job} onClick={() => void openEvidence(item)}>
                  <span>{item.question}</span><ArrowRight size={14}/></button>)}</div>
            </section>
            <div className="safety"><ShieldCheck size={16}/> Read-only snapshot access</div>
          </aside>
        </div>}
        {view === 'schema' && <SchemaExplorer schema={activeSchema} retrieved={evidence?.retrieval?.tables ?? []}/>}
        {view === 'evaluation' && <EvaluationLab evaluation={evaluation}/>}
        {view === 'activity' && <section className="panel activity"><div className="panel-heading"><h2>Investigation history</h2></div>
          {!records.length && <p className="notice"><CircleHelp size={16}/> No investigations have been recorded.</p>}
          {records.map(item => <button key={item.id} disabled={!!job} onClick={() => void openEvidence(item)}>
            <span><strong>{item.question}</strong><small>{item.dataset} · {item.status} · {new Date(item.created).toLocaleString()}</small></span>
            <span>{item.saved && <Bookmark size={16}/>}<ArrowRight size={16}/></span>
          </button>)}</section>}
      </main>
    </div>
  </div>
}

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
