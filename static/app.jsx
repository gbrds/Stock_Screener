/* app.jsx — PEG screener shell. Fetches from Flask API, polls /api/status every 3s. */
const { useEffect, useRef, useState } = React;

const TWEAK_DEFAULTS = /*EDITMODE-BEGIN*/{
  "rowStyle": "dot",
  "accent": "vivid",
  "density": "tight",
  "sidebar": "labeled"
}/*EDITMODE-END*/;

const NAV = [
  { id: 'scan',     label: 'Market Scan'  },
  { id: 'watch',    label: 'Watchlist'    },
  { id: 'browse',   label: 'Browse All'   },
  { id: 'holdings', label: 'Holdings'     },
  { id: 'status',   label: 'Scan Status'  },
  { id: 'log',      label: 'Scan Log'     },
];

/* ── Status Card ─────────────────────────────────────────────────────────── */
function ScanStatus({ status, onStart, onStop, onWipe, onReset, stats, scanStarting }) {
  const s        = status || {};
  const running  = s.active && s.status === 'running';
  const paused   = s.active && s.status === 'paused';
  const stopping = s.stop_requested;
  const showStop = running || scanStarting;

  const stateLabel = scanStarting && !running
    ? 'Starting…'
    : running  ? (stopping ? 'Stop requested…' : 'Scanning…')
    : paused   ? 'Scan paused'
    : s.last   ? 'Idle — last scan complete'
    : 'Idle — no scan yet';

  const pct       = s.pct || 0;
  const processed = s.processed || 0;
  const total     = s.total || 0;
  const cur       = s.cur;

  const lastScan = s.last;

  return (
    <div className="scanwrap">
      <div className="scan-card">
        <div className="scan-head">
          <span className="scan-state">{stateLabel}</span>
          <span className="scan-profile">PEG 0.6–1.0 · NYSE + Nasdaq</span>
          <span style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 7, fontFamily: 'var(--mono)', fontSize: 11, color: showStop ? 'var(--green)' : 'var(--text-faint)' }}>
            <span className="dot" style={{ background: showStop ? 'var(--green)' : '#3a3a42' }} />
            {running ? 'LIVE' : scanStarting ? 'STARTING' : 'IDLE'}
          </span>
        </div>

        <div className="scan-now">
          {running && cur
            ? <>Evaluating <b>{cur}</b></>
            : paused
            ? <span style={{ color: 'var(--text-dim)' }}>Halted at {processed.toLocaleString()} / {total.toLocaleString()}. Start to resume.</span>
            : lastScan
            ? <span style={{ color: 'var(--text-dim)' }}>Last scan: {lastScan.scan_id} — {lastScan.status}</span>
            : <span style={{ color: 'var(--text-dim)' }}>No scan history. Press Start Scan to begin.</span>}
        </div>

        <div className={'pbar' + (running ? '' : ' idle')}>
          <span style={{ width: pct + '%' }} />
        </div>

        <div className="scan-row">
          <div className="scan-counts">
            <div className="scan-count">
              <div className="v num">
                {processed.toLocaleString()}<span style={{ color: 'var(--text-faint)' }}>/{total.toLocaleString()}</span>
              </div>
              <div className="k">Evaluated</div>
            </div>
            <div className="scan-count">
              <div className="v num" style={{ color: 'var(--green)' }}>{(stats || {}).buy || 0}</div>
              <div className="k">Buy Cands</div>
            </div>
            <div className="scan-count">
              <div className="v num" style={{ color: 'var(--yellow)' }}>{(stats || {}).watch || 0}</div>
              <div className="k">Watchlist</div>
            </div>
            <div className="scan-count">
              <div className="v num">{pct}<span style={{ color: 'var(--text-faint)' }}>%</span></div>
              <div className="k">Progress</div>
            </div>
          </div>
          {showStop
            ? <button className="btn btn-stop" onClick={onStop} disabled={stopping}>
                <span className="btn-sq" /> {stopping ? 'STOPPING…' : 'STOP SCAN'}
              </button>
            : <button className="btn btn-go" onClick={onStart} disabled={scanStarting}>
                {scanStarting ? '⟳ Starting…' : '▶ START SCAN'}
              </button>}
        </div>

        <div className="scan-meta">
          <div>batch size · <b>5 tickers</b></div>
          <div>sleep interval · <b>12–18 s</b></div>
          <div>data source · <b>yfinance</b></div>
          <div>peg range · <b>0.6 – 1.0</b></div>
          <div>min market cap · <b>$300 M</b></div>
          <div>min avg volume · <b>100 K</b></div>
        </div>
      </div>

      <WipeScanCard onWipe={onWipe} disabled={running} />
      <ResetScanCard onReset={onReset} />
    </div>
  );
}

function ResetScanCard({ onReset }) {
  const [resetting, setResetting] = React.useState(false);
  const doReset = () => {
    setResetting(true);
    fetch('/api/reset-scan', { method: 'POST' })
      .then(() => { setResetting(false); if (onReset) onReset(); })
      .catch(() => setResetting(false));
  };
  return (
    <div className="scan-card" style={{ marginTop: 12, padding: '14px 18px', display: 'flex', alignItems: 'center', gap: 14 }}>
      <div style={{ flex: 1 }}>
        <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--text)' }}>Reset Stuck Scan</div>
        <div style={{ fontSize: 11, color: 'var(--text-faint)', marginTop: 3 }}>
          Marks the current scan as complete without deleting any data. Use if the scanner process was killed externally.
        </div>
      </div>
      <button className="btn" style={{ fontSize: 11, padding: '5px 12px' }} onClick={doReset} disabled={resetting}
              title="Marks the stuck scan row as complete. Keeps all financials, flags, watchlist and holdings.">
        {resetting ? 'Resetting…' : 'Reset scan'}
      </button>
    </div>
  );
}

function WipeScanCard({ onWipe, disabled }) {
  const [confirm, setConfirm] = React.useState(false);
  const [wiping,  setWiping]  = React.useState(false);

  const doWipe = () => {
    setWiping(true);
    fetch('/api/wipe', { method: 'POST' })
      .then((r) => r.json())
      .then((d) => {
        setWiping(false);
        setConfirm(false);
        if (!d.error) onWipe();
      })
      .catch(() => { setWiping(false); setConfirm(false); });
  };

  return (
    <div className="scan-card" style={{ marginTop: 12, padding: '14px 18px', display: 'flex', alignItems: 'center', gap: 14 }}>
      <div style={{ flex: 1 }}>
        <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--text)' }}>Wipe Scan Data</div>
        <div style={{ fontSize: 11, color: 'var(--text-faint)', marginTop: 3 }}>
          Clears all financials, flags and scan history. Keeps tickers, watchlist and holdings.
        </div>
      </div>
      {confirm
        ? <div style={{ display: 'flex', gap: 8 }}>
            <button className="btn" style={{ fontSize: 11, padding: '5px 12px' }} onClick={() => setConfirm(false)}>Cancel</button>
            <button className="btn btn-stop" style={{ fontSize: 11, padding: '5px 12px' }} onClick={doWipe} disabled={wiping}>
              {wiping ? 'Wiping…' : 'Confirm wipe'}
            </button>
          </div>
        : <button className="btn" style={{ fontSize: 11, padding: '5px 12px' }} onClick={() => setConfirm(true)} disabled={disabled}
                  title="Deletes all financials, flags and scan history. Watchlist and holdings are kept. Cannot be undone.">
            Wipe data
          </button>}
    </div>
  );
}

/* ── Detail Drawer ───────────────────────────────────────────────────────── */
const PCT = 'pct';  // marks a field as a signed percentage (gets up/down colour)

function DrawerSection({ label, rows }) {
  const visible = (rows || []).filter(Boolean);
  if (!visible.length) return null;
  return (
    <div>
      <div style={{
        color: 'var(--text-faint)', fontFamily: 'var(--mono)', fontSize: 10,
        letterSpacing: '.6px', margin: '14px 0 4px', textTransform: 'uppercase',
      }}>{label}</div>
      {visible.map(([k, v, kind]) => (
        <div className="kv" key={k}>
          <span className="k">{k}</span>
          <span className="v" style={{
            color: kind === PCT
              ? (String(v).startsWith('+') ? 'var(--up)' : String(v).startsWith('-') ? 'var(--down)' : undefined)
              : undefined,
          }}>{v}</span>
        </div>
      ))}
    </div>
  );
}

function Drawer({ row, onClose, onAddWatch, watchedSyms }) {
  const [detail,  setDetail]  = useState(null);
  const [loading, setLoading] = useState(false);

  /* fetch the full DB row whenever a different symbol is opened */
  useEffect(() => {
    if (!row) { setDetail(null); return; }
    setDetail(null);
    setLoading(true);
    fetch('/api/ticker/' + encodeURIComponent(row.sym))
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { setDetail(d && !d.error ? d : null); setLoading(false); })
      .catch(() => { setDetail(null); setLoading(false); });
  }, [row ? row.sym : null]);

  if (!row) return null;
  const d       = detail || {};
  const signal  = (detail && detail.signal) || row.signal || row.status;
  const trapped = d.trap_flag === 1 || d.trap_flag === true;

  /* holdings context lives on the clicked row, not in financials */
  const position = [
    row.shares != null && ['Shares held', String(row.shares)],
    row.cost   != null && ['Avg cost',    '$' + fmtN(row.cost)],
  ].filter(Boolean);

  const GROUPS = detail ? [
    ['Valuation', [
      ['PEG',          fmtN(d.peg)],
      ['PEG forward',  fmtN(d.peg_fwd)],
      ['P/E',          fmtN(d.pe, 1)],
    ]],
    ['Growth', [
      ['EPS TTM',      d.eps_ttm != null ? '$' + fmtN(d.eps_ttm) : '—'],
      ['EPS YoY',      fmtPct(d.eps_yoy),  PCT],
      ['EPS CAGR',     fmtPct(d.eps_cagr), PCT],
      ['EPS avg YoY',  fmtPct(d.eps_avg),  PCT],
      ['Revenue YoY',  fmtPct(d.rev_yoy),  PCT],
      ['Revenue TTM',  fmtMcap(d.rev_ttm)],
    ]],
    ['Quality', [
      ['FCF conversion',   fmtN(d.fcf_conv)],
      ['Return on equity', fmtPct(d.roe),     PCT],
      ['Return on assets', fmtPct(d.roa),     PCT],
      ['Gross margin',     fmtPct(d.gross_m), PCT],
      ['Operating margin', fmtPct(d.op_m),    PCT],
      ['Free cash flow',   fmtMcap(d.fcf)],
    ]],
    ['Risk', [
      ['Net debt / EBITDA', fmtN(d.nd_ebitda)],
      ['Debt / equity',     fmtN(d.de)],
      ['% from 52w high',   fmtPct(d.from_high), PCT],
    ]],
    ['Meta', [
      ['Sector',     d.sector],
      ['Industry',   d.industry],
      ['Exchange',   d.exchange],
      ['Market cap', fmtMcap(d.mcap)],
      ['Avg volume', fmtVol(d.volume)],
      ['Scanned',    fmtDate(d.scan_date)],
    ]],
  ] : [];

  const notes = (detail && detail.notes) || row.notes;

  return (
    <div className="drawer open">
      <div className="drawer-head">
        <div>
          <div className="sym" style={{ fontSize: 18 }}>{row.sym}</div>
          <div className="co" style={{ marginTop: 3 }}>{(detail && detail.name) || row.name}</div>
        </div>
        {signal && <span className={'badge ' + signal}>{signal}</span>}
        <span className="drawer-x" onClick={onClose}>×</span>
      </div>
      <div className="drawer-body">
        {trapped && (
          <div style={{
            marginBottom: 6, padding: '8px 10px', borderRadius: 6,
            background: 'var(--red-soft)', border: '1px solid var(--red)',
          }}>
            <div style={{ color: 'var(--red)', fontFamily: 'var(--mono)', fontSize: 10, letterSpacing: '.5px' }}>⚠ TRAP VETO</div>
            <div style={{ color: 'var(--text)', fontSize: 12.5, marginTop: 3 }}>{d.trap_reason || 'flagged'}</div>
          </div>
        )}

        {position.length > 0 && <DrawerSection label="Position" rows={position} />}
        {GROUPS.map(([label, rows]) => <DrawerSection key={label} label={label} rows={rows} />)}

        {loading && !detail && (
          <div style={{ color: 'var(--text-faint)', fontSize: 12, marginTop: 12 }}>Loading…</div>
        )}

        {notes && (
          <div style={{ marginTop: 14, fontSize: 12, color: 'var(--text-dim)', lineHeight: 1.5 }}>
            <span style={{ color: 'var(--text-faint)', fontFamily: 'var(--mono)', fontSize: 10.5, letterSpacing: '.5px' }}>NOTES</span>
            <br />{notes}
          </div>
        )}
        {onAddWatch && (
          <button
            className="btn"
            style={{ width: '100%', marginTop: 16, justifyContent: 'center' }}
            onClick={() => onAddWatch(row.sym)}
          >
            {(watchedSyms || []).includes(row.sym) ? '✓ On watchlist' : '+ Add to watchlist'}
          </button>
        )}
      </div>
    </div>
  );
}

/* ── Add to Watchlist Modal ──────────────────────────────────────────────── */
function AddWatchModal({ prefill, onClose, onAdded }) {
  const [sym,   setSym]   = useState(prefill || '');
  const [note,  setNote]  = useState('');
  const [error, setError] = useState('');
  const [saving,setSaving]= useState(false);

  const submit = () => {
    if (!sym.trim()) { setError('Symbol required'); return; }
    setSaving(true);
    fetch('/api/watchlist', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ticker: sym.trim().toUpperCase(), note: note.trim() || null }),
    })
      .then((r) => r.json())
      .then((d) => {
        if (d.error) { setError(d.error); setSaving(false); }
        else { onAdded(); onClose(); }
      })
      .catch(() => { setError('Request failed'); setSaving(false); });
  };

  const onKey = (e) => { if (e.key === 'Enter') submit(); if (e.key === 'Escape') onClose(); };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()} onKeyDown={onKey}>
        <div className="modal-head">
          Add to Watchlist
          <span className="drawer-x" onClick={onClose}>×</span>
        </div>
        <div className="modal-body">
          {error && <div className="modal-error">{error}</div>}
          <div className="modal-field">
            <label>Symbol</label>
            <input autoFocus value={sym} onChange={(e) => setSym(e.target.value.toUpperCase())} placeholder="AAPL" />
          </div>
          <div className="modal-field">
            <label>Note (optional)</label>
            <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Why you're watching…" />
          </div>
          <div style={{ display: 'flex', gap: 10, marginTop: 20 }}>
            <button className="btn" style={{ flex: 1, justifyContent: 'center' }} onClick={onClose}>Cancel</button>
            <button className="btn btn-go" style={{ flex: 1, justifyContent: 'center' }} onClick={submit} disabled={saving}>
              {saving ? 'Adding…' : 'Add'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ── Add Holding Modal ───────────────────────────────────────────────────── */
function AddHoldingModal({ onClose, onAdded }) {
  const [sym,    setSym]    = useState('');
  const [shares, setShares] = useState('');
  const [cost,   setCost]   = useState('');
  const [error,  setError]  = useState('');
  const [saving, setSaving] = useState(false);

  const submit = () => {
    if (!sym.trim() || shares === '' || cost === '') { setError('All fields are required'); return; }
    setSaving(true);
    fetch('/api/holdings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ticker: sym.trim().toUpperCase(), shares: Number(shares), avg_buy_price: Number(cost) }),
    })
      .then((r) => r.json())
      .then((d) => {
        if (d.error) { setError(d.error); setSaving(false); }
        else { onAdded(); onClose(); }
      })
      .catch(() => { setError('Request failed'); setSaving(false); });
  };

  const onKey = (e) => { if (e.key === 'Enter') submit(); if (e.key === 'Escape') onClose(); };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()} onKeyDown={onKey}>
        <div className="modal-head">
          Add Holding
          <span className="drawer-x" onClick={onClose}>×</span>
        </div>
        <div className="modal-body">
          {error && <div className="modal-error">{error}</div>}
          <div className="modal-field">
            <label>Symbol</label>
            <input autoFocus value={sym} onChange={(e) => setSym(e.target.value.toUpperCase())} placeholder="AAPL" />
          </div>
          <div className="modal-field">
            <label>Shares</label>
            <input type="number" min="0" step="1" value={shares} onChange={(e) => setShares(e.target.value)} placeholder="100" />
          </div>
          <div className="modal-field">
            <label>Avg Buy Price ($)</label>
            <input type="number" min="0" step="0.01" value={cost} onChange={(e) => setCost(e.target.value)} placeholder="150.00" />
          </div>
          <div style={{ display: 'flex', gap: 10, marginTop: 20 }}>
            <button className="btn" style={{ flex: 1, justifyContent: 'center' }} onClick={onClose}>Cancel</button>
            <button className="btn btn-go" style={{ flex: 1, justifyContent: 'center' }} onClick={submit} disabled={saving}>
              {saving ? 'Adding…' : 'Add'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ── Clock ───────────────────────────────────────────────────────────────── */
function Clock() {
  const [now, setNow] = useState(new Date());
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(id);
  }, []);
  return <>{now.toLocaleTimeString('en-US', { hour12: false })}</>;
}

/* ── App ─────────────────────────────────────────────────────────────────── */
function App() {
  const [t, setTweak] = useTweaks(TWEAK_DEFAULTS);
  const [view, setView]       = useState('scan');
  const [query, setQuery]     = useState('');
  const [sel, setSel]         = useState(null);

  const [buyRows,        setBuyRows]        = useState([]);
  const [nearMissRows,   setNearMissRows]   = useState([]);  // screener WATCHLIST flag
  const [watchRows,      setWatchRows]      = useState([]);  // user watchlist
  const [holdings,       setHoldings]       = useState([]);
  const [status,         setStatus]         = useState(null);
  const [logLines,       setLogLines]       = useState([]);
  const [stats,          setStats]          = useState({});
  const [scanStarting,   setScanStarting]   = useState(false);
  const [holdingsScanning, setHoldingsScanning] = useState(false);
  const [showAddModal,   setShowAddModal]   = useState(false);
  const [showWatchModal, setShowWatchModal] = useState(false);
  const [browseRows,     setBrowseRows]     = useState([]);
  const [browseFlag,     setBrowseFlag]     = useState('ALL');
  const [browsePage,     setBrowsePage]     = useState(0);
  const [browseTotal,    setBrowseTotal]    = useState(0);
  const PAGE_SIZE = 100;

  const pollRef = useRef(null);
  const viewRef = useRef(view);
  useEffect(() => { viewRef.current = view; }, [view]);

  const fetchScan = () =>
    fetch('/api/scan')
      .then((r) => r.json())
      .then((d) => { setBuyRows(d.buy || []); setNearMissRows(d.watch || []); setStats(d.stats || {}); })
      .catch(() => {});

  const fetchHoldings = () =>
    fetch('/api/holdings')
      .then((r) => r.json())
      .then(setHoldings)
      .catch(() => {});

  const fetchStatus = () =>
    fetch('/api/status')
      .then((r) => r.json())
      .then(setStatus)
      .catch(() => {});

  const fetchLog = () =>
    fetch('/api/log')
      .then((r) => r.json())
      .then(setLogLines)
      .catch(() => {});

  const fetchWatchlist = () =>
    fetch('/api/watchlist')
      .then((r) => r.json())
      .then(setWatchRows)
      .catch(() => {});

  const fetchBrowse = (flag = browseFlag, q = query, page = browsePage) => {
    const params = new URLSearchParams({ limit: PAGE_SIZE, offset: page * PAGE_SIZE });
    if (flag && flag !== 'ALL') params.set('flag', flag);
    if (q && q.trim()) params.set('q', q.trim());
    fetch('/api/browse?' + params)
      .then((r) => r.json())
      .then(({ rows, total }) => { setBrowseRows(rows); setBrowseTotal(total); })
      .catch(() => {});
  };

  /* initial load */
  useEffect(() => {
    fetchScan();
    fetchWatchlist();
    fetchHoldings();
    fetchStatus();
    fetchLog();
  }, []);

  /* poll status every 3s; refresh scan data when a running scan completes */
  const prevActiveRef   = useRef(false);
  const fastPollRef     = useRef(null);

  const doStatusPoll = () =>
    fetch('/api/status')
      .then((r) => r.json())
      .then((s) => {
        setStatus(s);
        const isActive = s.active && s.status === 'running';
        if (isActive) setScanStarting(false);
        const wasActive = prevActiveRef.current;
        prevActiveRef.current = isActive;
        if (wasActive && !isActive) { fetchScan(); fetchLog(); setScanStarting(false); }
        if (isActive) {
          fetchLog();
          fetchScan();
          if (viewRef.current === 'browse') fetchBrowse();
        }
      })
      .catch(() => {});

  useEffect(() => {
    pollRef.current = setInterval(doStatusPoll, 3000);
    return () => clearInterval(pollRef.current);
  }, []);

  /* refresh on view switch */
  useEffect(() => {
    if (view === 'log')      fetchLog();
    if (view === 'scan')     fetchScan();
    if (view === 'watch')    fetchWatchlist();
    if (view === 'holdings') fetchHoldings();
    if (view === 'browse')   fetchBrowse(browseFlag, query);
  }, [view]);

  /* re-fetch browse when flag filter changes — reset to page 0 */
  useEffect(() => {
    if (view === 'browse') { setBrowsePage(0); fetchBrowse(browseFlag, query, 0); }
  }, [browseFlag]);

  /* re-fetch browse on search query change (debounced 400ms) — reset to page 0 */
  useEffect(() => {
    if (view !== 'browse') return;
    const id = setTimeout(() => { setBrowsePage(0); fetchBrowse(browseFlag, query, 0); }, 400);
    return () => clearTimeout(id);
  }, [query]);

  /* re-fetch browse when page changes */
  useEffect(() => {
    if (view === 'browse') fetchBrowse(browseFlag, query, browsePage);
  }, [browsePage]);

  const handleStart = () => {
    setScanStarting(true);
    fetch('/api/start', { method: 'POST' }).catch(() => setScanStarting(false));
    // Fast-poll every 500ms for up to 15s until the scan registers in DB
    clearInterval(fastPollRef.current);
    let ticks = 0;
    fastPollRef.current = setInterval(() => {
      doStatusPoll();
      ticks++;
      if (ticks >= 30) { clearInterval(fastPollRef.current); setScanStarting(false); }
    }, 500);
  };

  const handleStop = () => {
    fetch('/api/stop', { method: 'POST' })
      .then(() => setTimeout(doStatusPoll, 400))
      .catch(() => {});
  };

  const handleScanHoldings = () => {
    if (holdingsScanning) return;
    setHoldingsScanning(true);
    fetch('/api/scan-holdings', { method: 'POST' })
      .then((r) => r.json())
      .then((d) => {
        if (d.error) { setHoldingsScanning(false); alert(d.error); return; }
        // No scan_state row for holdings — poll the holdings list while the
        // background refresh runs, then re-enable after the estimated duration.
        const est = Math.max(8000, (holdings.length || 1) * 18000 + 8000);
        const iv  = setInterval(fetchHoldings, 5000);
        setTimeout(() => { clearInterval(iv); fetchHoldings(); setHoldingsScanning(false); }, est);
      })
      .catch(() => setHoldingsScanning(false));
  };

  const handleWipe = () => {
    fetchScan();
    fetchStatus();
    fetchLog();
  };

  const handleReset = () => {
    fetchStatus();
    setScanStarting(false);
  };

  const running  = (status && status.active && status.status === 'running') || scanStarting;
  const scanPct  = status ? (status.pct || 0) : 0;

  const showSearch = ['scan', 'watch', 'holdings', 'browse'].includes(view);

  const TITLES = {
    scan:     ['Market Scan',  `${buyRows.length} buy · ${nearMissRows.length} near miss · sorted by PEG`],
    watch:    ['Watchlist',    `${watchRows.length} pinned · user curated`],
    browse:   ['Browse All',   `${browseTotal.toLocaleString()} matching · page ${browsePage + 1} of ${Math.max(1, Math.ceil(browseTotal / PAGE_SIZE))} · sorted by PEG`],
    holdings: ['Holdings',     `${holdings.length} positions`],
    status:   ['Scan Status',  running ? `scanning · ${scanPct}%` : 'idle'],
    log:      ['Scan Log',     `${logLines.length} entries`],
  };
  const [title, sub] = TITLES[view];

  const allScanRows = [...buyRows, ...nearMissRows];

  return (
    <div className="app" data-density={t.density} data-accent={t.accent} data-sidebar={t.sidebar}>
      {/* sidebar */}
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">S</div>
          <div className="brand-text">
            <div className="brand-name">SCREENER</div>
            <div className="brand-sub">terminal · PEG</div>
          </div>
        </div>
        <nav className="nav">
          <div className="nav-label">Views</div>
          {NAV.map((n) => (
            <div key={n.id}
                 className={'nav-item' + (view === n.id ? ' active' : '')}
                 onClick={() => { setView(n.id); setSel(null); }}
                 title={n.label}>
              {ICONS[n.id]}
              <span className="nav-text">{n.label}</span>
              {n.id === 'scan' && buyRows.length > 0 &&
                <span className="nav-badge" style={{ color: 'var(--green)', borderColor: 'var(--green-line)' }}>{buyRows.length}</span>}
              {n.id === 'watch' && watchRows.length > 0 &&
                <span className="nav-badge">{watchRows.length}</span>}
              {n.id === 'holdings' && holdings.length > 0 &&
                <span className="nav-badge">{holdings.length}</span>}
              {n.id === 'status' && running &&
                <span className="nav-badge" style={{ color: 'var(--green)', borderColor: 'var(--green-line)' }}>{scanPct}%</span>}
            </div>
          ))}
        </nav>
        <div className="sidebar-foot">
          <span className={'dot' + (running ? ' live' : '')} style={!running ? { background: 'var(--green)' } : {}} />
          <span className="foot-text">{running ? 'scanning…' : 'screener ready'}</span>
        </div>
      </aside>

      {/* main */}
      <main className="main">
        <header className="topbar">
          <div>
            <div className="view-title">{title}</div>
            <div className="view-sub">{sub}</div>
          </div>
          <div className="topbar-spacer" />
          {showSearch && (
            <div className="search">
              <SearchIcon />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="filter symbol / sector…"
              />
            </div>
          )}
          {view === 'scan' && (
            <a className="btn" style={{ padding: '7px 14px', fontSize: 12, textDecoration: 'none' }}
               href="/api/scan/export.csv" download
               title="Download all candidates with full financials as CSV.">
              ⬇ Export CSV
            </a>
          )}
          {view === 'watch' && (
            <button className="btn" style={{ padding: '7px 14px', fontSize: 12 }} onClick={() => setShowWatchModal(true)}>
              + Add to Watchlist
            </button>
          )}
          {view === 'holdings' && (
            <button className="btn" style={{ padding: '7px 14px', fontSize: 12 }} onClick={handleScanHoldings} disabled={holdingsScanning}
                    title="Re-pull financials and flags for your holdings only.">
              {holdingsScanning ? '↻ Refreshing…' : '↻ Refresh data'}
            </button>
          )}
          {view === 'holdings' && (
            <button className="btn" style={{ padding: '7px 14px', fontSize: 12 }} onClick={() => setShowAddModal(true)}>
              + Add Holding
            </button>
          )}
          <div className="meta-pill">
            <span className="dot" style={{ background: 'var(--green)' }} />
            <Clock />
          </div>
        </header>

        {view === 'scan'     && <ScanStrip stats={stats} />}
        {view === 'holdings' && <HoldingsStrip rows={holdings} />}

        <div className="content">
          {view === 'scan'     && <MarketScan rows={allScanRows} query={query} rowStyle={t.rowStyle} onSelect={setSel} selected={sel?.sym} />}
          {view === 'watch'    && <Watchlist   rows={watchRows}   query={query} rowStyle={t.rowStyle} onSelect={setSel} selected={sel?.sym}
              onRemove={(sym) => fetch(`/api/watchlist/${sym}`, { method: 'DELETE' }).then(fetchWatchlist)} />}
          {view === 'browse'   && <Browse      rows={browseRows}  query={query} rowStyle={t.rowStyle} onSelect={setSel} selected={sel?.sym}
              flagFilter={browseFlag} onFlagFilter={setBrowseFlag} total={browseTotal}
              page={browsePage} totalPages={Math.max(1, Math.ceil(browseTotal / PAGE_SIZE))} onPage={setBrowsePage} />}
          {view === 'holdings' && <Holdings    rows={holdings}   query={query} rowStyle={t.rowStyle} onSelect={setSel} selected={sel?.sym}
              onDelete={(id) => fetch(`/api/holdings/${id}`, { method: 'DELETE' }).then(fetchHoldings)} />}
          {view === 'status'   && <ScanStatus status={status} stats={stats} onStart={handleStart} onStop={handleStop} onWipe={handleWipe} onReset={handleReset} scanStarting={scanStarting} />}
          {view === 'log'      && <ScanLog logLines={logLines} />}
        </div>

        <Drawer
          row={sel}
          onClose={() => setSel(null)}
          onAddWatch={(sym) => { setSel(null); setShowWatchModal(sym); }}
          watchedSyms={watchRows.map((r) => r.sym)}
        />
      </main>

      {showWatchModal && (
        <AddWatchModal
          prefill={typeof showWatchModal === 'string' ? showWatchModal : ''}
          onClose={() => setShowWatchModal(false)}
          onAdded={fetchWatchlist}
        />
      )}
      {showAddModal && (
        <AddHoldingModal
          onClose={() => setShowAddModal(false)}
          onAdded={fetchHoldings}
        />
      )}

      {/* tweaks */}
      <TweaksPanel>
        <TweakSection label="Table" />
        <TweakRadio label="Row signal" value={t.rowStyle} options={['dot', 'border', 'fill']} onChange={(v) => setTweak('rowStyle', v)} />
        <TweakRadio label="Density"    value={t.density}  options={['tight', 'comfortable']}  onChange={(v) => setTweak('density', v)} />
        <TweakSection label="Theme" />
        <TweakRadio label="Accent"  value={t.accent}  options={['vivid', 'muted']}         onChange={(v) => setTweak('accent', v)} />
        <TweakRadio label="Sidebar" value={t.sidebar} options={['labeled', 'icon']}         onChange={(v) => setTweak('sidebar', v)} />
      </TweaksPanel>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(<App />);
