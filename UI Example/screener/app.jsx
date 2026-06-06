/* app.jsx — shell, sidebar, topbar, scan engine, detail drawer, tweaks */
const { useEffect, useRef } = React;

const TWEAK_DEFAULTS = /*EDITMODE-BEGIN*/{
  "rowStyle": "dot",
  "accent": "vivid",
  "density": "tight",
  "sidebar": "labeled"
}/*EDITMODE-END*/;

const NAV = [
  { id: 'scan',     label: 'Market Scan', badge: '19' },
  { id: 'watch',    label: 'Watchlist',   badge: '5'  },
  { id: 'holdings', label: 'Holdings',    badge: '6'  },
  { id: 'status',   label: 'Scan Status', badge: null },
  { id: 'log',      label: 'Scan Log',    badge: null },
];
const TITLES = {
  scan:     ['Market Scan',  'profile: Momentum + Value · 512 symbols'],
  watch:    ['Watchlist',    '5 tracked · sorted by date added'],
  holdings: ['Holdings',     '6 positions · live mark'],
  status:   ['Scan Status',  'engine v2.4 · realtime'],
  log:      ['Scan Log',     'session 0x7f3a · 12 entries'],
};

/* ---------------- Scan Status view (animated) ---------------- */
function ScanStatus({ scan }) {
  const { running, pct, idx, total, hits, cur, elapsed, done, start, stop } = scan;
  const universe = SCREENER.scan;
  return (
    <div className="scanwrap">
      <div className="scan-card">
        <div className="scan-head">
          <span className="scan-state">
            {running ? 'Scanning…' : done ? 'Scan complete' : 'Scan stopped'}
          </span>
          <span className="scan-profile">profile: Momentum + Value</span>
          <span style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 7, fontFamily: 'var(--mono)', fontSize: 11, color: running ? 'var(--green)' : 'var(--text-faint)' }}>
            <span className="dot" style={{ background: running ? 'var(--green)' : '#3a3a42' }} />
            {running ? 'LIVE' : 'IDLE'}
          </span>
        </div>

        <div className="scan-now">
          {running
            ? <>Evaluating <b>{cur}</b> · {universe.find((u) => u.sym === cur)?.sector || '—'}</>
            : done ? <span style={{ color: 'var(--text-dim)' }}>Done — {hits} buy candidates from {total} symbols.</span>
            : <span style={{ color: 'var(--text-dim)' }}>Halted at {idx} / {total}. Press Start to resume a fresh pass.</span>}
        </div>

        <div className={'pbar' + (running ? '' : ' idle')}><span style={{ width: pct + '%' }} /></div>

        <div className="scan-row">
          <div className="scan-counts">
            <div className="scan-count"><div className="v num">{idx}<span style={{ color: 'var(--text-faint)' }}>/{total}</span></div><div className="k">Evaluated</div></div>
            <div className="scan-count"><div className="v num" style={{ color: 'var(--green)' }}>{hits}</div><div className="k">Candidates</div></div>
            <div className="scan-count"><div className="v num">{pct}<span style={{ color: 'var(--text-faint)' }}>%</span></div><div className="k">Progress</div></div>
            <div className="scan-count"><div className="v num">{elapsed.toFixed(1)}s</div><div className="k">Elapsed</div></div>
          </div>
          {running
            ? <button className="btn btn-stop" onClick={stop}><span className="btn-sq" /> STOP SCAN</button>
            : <button className="btn btn-go" onClick={start}>▶ START SCAN</button>}
        </div>

        <div className="queue">
          {universe.map((u, i) => (
            <div key={u.sym} className={'qchip ' + (i === idx && running ? 'cur' : i < idx ? (u.signal === 'buy' ? 'hit' : 'done') : '')}>{u.sym}</div>
          ))}
        </div>

        <div className="scan-meta">
          <div>data feed · <b>connected</b></div>
          <div>fundamentals · <b>cached 2m ago</b></div>
          <div>filters · <b>RSI(14), 50/200 SMA, P/E&lt;60</b></div>
          <div>schedule · <b>every 15m (mkt hrs)</b></div>
        </div>
      </div>
    </div>
  );
}

/* ---------------- Detail drawer ---------------- */
function Drawer({ row, onClose, onWatch, watched }) {
  if (!row) return null;
  const rows = [
    ['Sector', row.sector],
    ['Last price', '$' + fmt(row.price)],
    row.chg != null && ['Day change', sign(row.chg)],
    row.mcap != null && ['Market cap', '$' + fmtMcap(row.mcap)],
    row.pe != null && ['P/E ratio', row.pe ? fmt(row.pe, 1) : 'n/a'],
    row.rsi != null && ['RSI (14)', fmt(row.rsi, 1)],
    row.rvol != null && ['Rel. volume', fmt(row.rvol, 1) + '×'],
    row.score != null && ['Composite score', row.score + ' / 100'],
    row.target != null && ['Price target', '$' + fmt(row.target)],
    row.shares != null && ['Shares held', String(row.shares)],
    row.cost != null && ['Avg cost', '$' + fmt(row.cost)],
  ].filter(Boolean);
  return (
    <div className={'drawer' + (row ? ' open' : '')}>
      <div className="drawer-head">
        <div>
          <div className="sym" style={{ fontSize: 18 }}>{row.sym}</div>
          <div className="co" style={{ marginTop: 3 }}>{row.name}</div>
        </div>
        {row.signal && <span className={'badge ' + row.signal} style={{ marginTop: 2 }}>{row.signal}</span>}
        <span className="drawer-x" onClick={onClose}>×</span>
      </div>
      <div className="drawer-body">
        {rows.map(([k, v]) => (
          <div className="kv" key={k}><span className="k">{k}</span><span className="v" style={{ color: (k === 'Day change' || k === 'P/L') ? (String(v).startsWith('-') || String(v).startsWith('−') ? 'var(--down)' : 'var(--up)') : undefined }}>{v}</span></div>
        ))}
        {row.note && <div style={{ marginTop: 14, fontSize: 12, color: 'var(--text-dim)', lineHeight: 1.5 }}><span style={{ color: 'var(--text-faint)', fontFamily: 'var(--mono)', fontSize: 10.5, letterSpacing: '.5px' }}>NOTE</span><br />{row.note}</div>}
        <button className="btn" style={{ width: '100%', marginTop: 20, justifyContent: 'center' }} onClick={() => onWatch(row.sym)}>
          {watched.includes(row.sym) ? '✓ On watchlist' : '+ Add to watchlist'}
        </button>
      </div>
    </div>
  );
}

/* ---------------- App ---------------- */
function App() {
  const [t, setTweak] = useTweaks(TWEAK_DEFAULTS);
  const [view, setView] = useState('scan');
  const [query, setQuery] = useState('');
  const [sel, setSel] = useState(null);
  const [watched, setWatched] = useState(SCREENER.watchlist.map((w) => w.sym));

  /* scan engine — lives at app level so progress survives view switches */
  const universe = SCREENER.scan;
  const total = universe.length;
  const [scanState, setScanState] = useState({ running: false, idx: total, hits: universe.filter((u) => u.signal === 'buy').length, elapsed: 11.2, done: true });
  const tick = useRef(null);

  const start = () => {
    clearInterval(tick.current);
    setScanState({ running: true, idx: 0, hits: 0, elapsed: 0, done: false });
    tick.current = setInterval(() => {
      setScanState((s) => {
        if (s.idx >= total) {
          clearInterval(tick.current);
          return { ...s, running: false, done: true };
        }
        const u = universe[s.idx];
        return {
          running: true,
          idx: s.idx + 1,
          hits: s.hits + (u.signal === 'buy' ? 1 : 0),
          elapsed: +(s.elapsed + 0.32).toFixed(2),
          done: false,
        };
      });
    }, 320);
  };
  const stop = () => { clearInterval(tick.current); setScanState((s) => ({ ...s, running: false, done: false })); };
  useEffect(() => () => clearInterval(tick.current), []);

  const scan = {
    ...scanState,
    total,
    cur: universe[Math.min(scanState.idx, total - 1)]?.sym,
    pct: Math.round((scanState.idx / total) * 100),
    start, stop,
  };

  const toggleWatch = (sym) => setWatched((w) => (w.includes(sym) ? w.filter((x) => x !== sym) : [...w, sym]));
  const select = (row) => setSel(row);

  const [title, sub] = TITLES[view];
  const showSearch = ['scan', 'watch', 'holdings'].includes(view);

  return (
    <div className="app" data-density={t.density} data-accent={t.accent} data-sidebar={t.sidebar}>
      {/* sidebar */}
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">S</div>
          <div className="brand-text">
            <div className="brand-name">SCREENER</div>
            <div className="brand-sub">terminal · v2.4</div>
          </div>
        </div>
        <nav className="nav">
          <div className="nav-label">Views</div>
          {NAV.map((n) => (
            <div key={n.id} className={'nav-item' + (view === n.id ? ' active' : '')} onClick={() => { setView(n.id); setSel(null); }} title={n.label}>
              {ICONS[n.id]}
              <span className="nav-text">{n.label}</span>
              {n.id === 'status' && scan.running
                ? <span className="nav-badge" style={{ color: 'var(--green)', borderColor: 'var(--green-line)' }}>{scan.pct}%</span>
                : n.badge && <span className="nav-badge">{n.id === 'watch' ? watched.length : n.badge}</span>}
            </div>
          ))}
        </nav>
        <div className="sidebar-foot">
          <span className={'dot' + (scan.running ? ' live' : '')} style={scan.running ? {} : { background: 'var(--green)' }} />
          <span className="foot-text">Market open · {scan.running ? 'scanning' : 'feed live'}</span>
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
              <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="filter symbol / sector…" />
            </div>
          )}
          <div className="meta-pill">
            <span className="dot" style={{ background: 'var(--green)' }} />
            14:32:07 ET
          </div>
        </header>

        {view === 'scan' && <ScanStrip />}
        {view === 'holdings' && <HoldingsStrip />}

        <div className="content">
          {view === 'scan' && <MarketScan query={query} rowStyle={t.rowStyle} onSelect={select} selected={sel?.sym} watch={watched} toggleWatch={toggleWatch} />}
          {view === 'watch' && <Watchlist query={query} rowStyle={t.rowStyle} onSelect={select} selected={sel?.sym} />}
          {view === 'holdings' && <Holdings query={query} rowStyle={t.rowStyle} onSelect={select} selected={sel?.sym} />}
          {view === 'status' && <ScanStatus scan={scan} />}
          {view === 'log' && <ScanLog />}
        </div>

        <Drawer row={sel} onClose={() => setSel(null)} onWatch={toggleWatch} watched={watched} />
      </main>

      {/* tweaks */}
      <TweaksPanel>
        <TweakSection label="Table" />
        <TweakRadio label="Row signal" value={t.rowStyle} options={['dot', 'border', 'fill']} onChange={(v) => setTweak('rowStyle', v)} />
        <TweakRadio label="Density" value={t.density} options={['tight', 'comfortable']} onChange={(v) => setTweak('density', v)} />
        <TweakSection label="Theme" />
        <TweakRadio label="Accent" value={t.accent} options={['vivid', 'muted']} onChange={(v) => setTweak('accent', v)} />
        <TweakRadio label="Sidebar" value={t.sidebar} options={['labeled', 'icon']} onChange={(v) => setTweak('sidebar', v)} />
      </TweaksPanel>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(<App />);
