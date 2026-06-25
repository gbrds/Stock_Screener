/* views.jsx — PEG screener views. Data via window.DATA injected by app.jsx. */
const { useState, useMemo } = React;

/* ---------- formatting ---------- */
const fmtN = (n, d = 2) =>
  n == null ? '—' : n.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });

const fmtPct = (n) =>
  n == null ? '—' : (n > 0 ? '+' : '') + (n * 100).toFixed(1) + '%';

const fmtMcap = (n) => {
  if (n == null) return '—';
  if (n >= 1e12) return (n / 1e12).toFixed(2) + 'T';
  if (n >= 1e9)  return (n / 1e9).toFixed(1) + 'B';
  return (n / 1e6).toFixed(0) + 'M';
};

const fmtVol = (n) => {
  if (n == null) return '—';
  if (n >= 1e6) return (n / 1e6).toFixed(1) + 'M';
  return (n / 1e3).toFixed(0) + 'K';
};

const fmtDate = (s) => {
  if (!s) return '—';
  return s.slice(0, 10);
};

/* ---------- icons ---------- */
const Ico = ({ d, size = 17 }) => (
  <svg className="nav-ico" width={size} height={size} viewBox="0 0 24 24" fill="none"
       stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
    {d}
  </svg>
);
const ICONS = {
  scan:     <Ico d={<><path d="M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z"/></>} />,
  watch:    <Ico d={<><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z"/><circle cx="12" cy="12" r="3"/></>} />,
  browse:   <Ico d={<><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></>} />,
  holdings: <Ico d={<><path d="M3 3v18h18"/><path d="M7 14l4-4 3 3 5-6"/></>} />,
  status:   <Ico d={<><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>} />,
  log:      <Ico d={<><path d="M4 4h16v16H4z"/><path d="M8 9h8M8 13h8M8 17h5"/></>} />,
};
const SearchIcon = () => (
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
    <circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>
  </svg>
);

/* ---------- sortable header ---------- */
function useSort(initialKey, initialDir = 'asc') {
  const [sort, setSort] = useState({ key: initialKey, dir: initialDir });
  const onSort = (key) =>
    setSort((s) => (s.key === key ? { key, dir: s.dir === 'asc' ? 'desc' : 'asc' } : { key, dir: 'asc' }));
  const sorted = (rows) => {
    const r = [...rows].sort((a, b) => {
      const x = a[sort.key], y = b[sort.key];
      if (x == null && y == null) return 0;
      if (x == null) return 1;
      if (y == null) return -1;
      if (typeof x === 'string') return x.localeCompare(y);
      return x - y;
    });
    return sort.dir === 'desc' ? r.reverse() : r;
  };
  return { sort, onSort, sorted };
}
const Th = ({ k, label, sort, onSort, left }) => (
  <th className={left ? 'left' : ''} onClick={() => onSort(k)}>
    {label}
    {sort.key === k && <span className="arr">{sort.dir === 'asc' ? '▲' : '▼'}</span>}
  </th>
);

/* ============ MARKET SCAN ============ */
function MarketScan({ rows, query, rowStyle, onSelect, selected }) {
  const { sort, onSort, sorted } = useSort('peg', 'asc');
  const filtered = useMemo(() => {
    let r = rows || [];
    if (query.trim()) {
      const q = query.toLowerCase();
      r = r.filter((x) =>
        x.sym.toLowerCase().includes(q) ||
        x.name.toLowerCase().includes(q) ||
        (x.sector || '').toLowerCase().includes(q) ||
        (x.exchange || '').toLowerCase().includes(q)
      );
    }
    return sorted(r);
  }, [rows, query, sort]);

  return (
    <table className="data">
      <thead>
        <tr>
          <Th k="signal"   label=""          sort={sort} onSort={onSort} left />
          <Th k="sym"      label="Symbol"     sort={sort} onSort={onSort} left />
          <Th k="name"     label="Company"    sort={sort} onSort={onSort} left />
          <Th k="sector"   label="Sector"     sort={sort} onSort={onSort} left />
          <Th k="peg"      label="PEG"        sort={sort} onSort={onSort} />
          <Th k="pe"       label="P/E"        sort={sort} onSort={onSort} />
          <Th k="eps_yoy"  label="EPS YoY"   sort={sort} onSort={onSort} />
          <Th k="eps_cagr" label="EPS CAGR"  sort={sort} onSort={onSort} />
          <Th k="rev_yoy"  label="Rev YoY"   sort={sort} onSort={onSort} />
          <Th k="mcap"     label="Mkt Cap"    sort={sort} onSort={onSort} />
          <Th k="volume"   label="Volume"     sort={sort} onSort={onSort} />
          <Th k="de"       label="D/E"        sort={sort} onSort={onSort} />
        </tr>
      </thead>
      <tbody data-rowstyle={rowStyle}>
        {filtered.map((r) => (
          <tr key={r.sym}
              className={r.signal + (selected === r.sym ? ' sel' : '')}
              onClick={() => onSelect(r)}>
            <td className="left sigcell"><span className={'sigdot ' + r.signal} /></td>
            <td className="left"><span className="sym">{r.sym}</span></td>
            <td className="left co">{r.name}</td>
            <td className="left"><span className="sector-tag">{r.sector}</span></td>
            <td className="num" style={{ color: r.peg != null && r.peg >= 0.6 && r.peg <= 1.0 ? 'var(--green)' : undefined }}>
              {fmtN(r.peg)}
            </td>
            <td className="num">{fmtN(r.pe, 1)}</td>
            <td className={'num ' + (r.eps_yoy > 0 ? 'up' : r.eps_yoy < 0 ? 'down' : '')}>{fmtPct(r.eps_yoy)}</td>
            <td className={'num ' + (r.eps_cagr > 0 ? 'up' : r.eps_cagr < 0 ? 'down' : '')}>{fmtPct(r.eps_cagr)}</td>
            <td className={'num ' + (r.rev_yoy > 0 ? 'up' : r.rev_yoy < 0 ? 'down' : '')}>{fmtPct(r.rev_yoy)}</td>
            <td className="num">{fmtMcap(r.mcap)}</td>
            <td className="num">{fmtVol(r.volume)}</td>
            <td className="num" style={{ color: r.de != null && r.de > 1.5 ? 'var(--yellow)' : undefined }}>{fmtN(r.de)}</td>
          </tr>
        ))}
        {!filtered.length && (
          <tr><td colSpan={12} className="empty">No candidates yet — run a scan first.</td></tr>
        )}
      </tbody>
    </table>
  );
}

/* ============ WATCHLIST (user-curated) ============ */
const WFLAG_COLORS = { BUY_CANDIDATE: 'var(--green)', TRAP_DEMOTED: 'var(--red)', WATCHLIST: 'var(--yellow)', PASS: 'var(--text-dim)', ERROR: 'var(--red)', UNSCANNED: 'var(--text-faint)' };
const WFLAG_LABELS = { BUY_CANDIDATE: 'Buy', TRAP_DEMOTED: 'Trap', WATCHLIST: 'Near miss', PASS: 'Pass', ERROR: 'Error', UNSCANNED: 'Not scanned' };

function Watchlist({ rows, query, rowStyle, onSelect, selected, onRemove }) {
  const { sort, onSort, sorted } = useSort('added_date', 'desc');
  const filtered = useMemo(() => {
    let r = rows || [];
    if (query.trim()) {
      const q = query.toLowerCase();
      r = r.filter((x) =>
        x.sym.toLowerCase().includes(q) ||
        x.name.toLowerCase().includes(q) ||
        (x.sector || '').toLowerCase().includes(q)
      );
    }
    return sorted(r);
  }, [rows, query, sort]);

  return (
    <table className="data">
      <thead>
        <tr>
          <Th k="sym"        label="Symbol"   sort={sort} onSort={onSort} left />
          <Th k="name"       label="Company"  sort={sort} onSort={onSort} left />
          <Th k="sector"     label="Sector"   sort={sort} onSort={onSort} left />
          <Th k="peg"        label="PEG"      sort={sort} onSort={onSort} />
          <Th k="pe"         label="P/E"      sort={sort} onSort={onSort} />
          <Th k="eps_yoy"    label="EPS YoY" sort={sort} onSort={onSort} />
          <Th k="rev_yoy"    label="Rev YoY" sort={sort} onSort={onSort} />
          <Th k="mcap"       label="Mkt Cap"  sort={sort} onSort={onSort} />
          <Th k="de"         label="D/E"      sort={sort} onSort={onSort} />
          <th>Status</th>
          <th className="left">Note</th>
          <Th k="added_date" label="Added"    sort={sort} onSort={onSort} />
          <th></th>
        </tr>
      </thead>
      <tbody data-rowstyle={rowStyle}>
        {filtered.map((r) => (
          <tr key={r.sym}
              className={r.signal + (selected === r.sym ? ' sel' : '')}
              onClick={() => onSelect(r)}>
            <td className="left sigcell"><span className={'sigdot ' + r.signal} /></td>
            <td className="left"><span className="sym">{r.sym}</span></td>
            <td className="left co">{r.name}</td>
            <td className="left"><span className="sector-tag">{r.sector}</span></td>
            <td className="num" style={{ color: r.peg != null && r.peg >= 0.6 && r.peg <= 1.0 ? 'var(--green)' : undefined }}>
              {fmtN(r.peg)}
            </td>
            <td className="num">{fmtN(r.pe, 1)}</td>
            <td className={'num ' + (r.eps_yoy > 0 ? 'up' : r.eps_yoy < 0 ? 'down' : '')}>{fmtPct(r.eps_yoy)}</td>
            <td className={'num ' + (r.rev_yoy > 0 ? 'up' : r.rev_yoy < 0 ? 'down' : '')}>{fmtPct(r.rev_yoy)}</td>
            <td className="num">{fmtMcap(r.mcap)}</td>
            <td className="num" style={{ color: r.de != null && r.de > 1.5 ? 'var(--yellow)' : undefined }}>{fmtN(r.de)}</td>
            <td>
              <span style={{ fontFamily: 'var(--mono)', fontSize: 10.5, fontWeight: 600, color: WFLAG_COLORS[r.flag] || 'var(--text-dim)' }}>
                {WFLAG_LABELS[r.flag] || r.flag}
              </span>
            </td>
            <td className="left co" style={{ maxWidth: 180, overflow: 'hidden', textOverflow: 'ellipsis' }}>{r.note || '—'}</td>
            <td className="num" style={{ color: 'var(--text-faint)' }}>{r.added_date || '—'}</td>
            <td>
              <span
                style={{ color: 'var(--text-faint)', cursor: 'pointer', fontFamily: 'var(--mono)', fontSize: 14, padding: '0 4px' }}
                title="Remove from watchlist"
                onClick={(e) => { e.stopPropagation(); if (onRemove) onRemove(r.sym); }}
              >×</span>
            </td>
          </tr>
        ))}
        {!filtered.length && (
          <tr><td colSpan={13} className="empty">Watchlist is empty — add tickers from the detail drawer or the + button.</td></tr>
        )}
      </tbody>
    </table>
  );
}

/* ============ HOLDINGS ============ */
function Holdings({ rows, query, rowStyle, onSelect, selected, onDelete }) {
  const { sort, onSort, sorted } = useSort('sym', 'asc');
  const filtered = useMemo(() => {
    let r = rows || [];
    if (query.trim()) {
      const q = query.toLowerCase();
      r = r.filter((x) =>
        x.sym.toLowerCase().includes(q) ||
        x.name.toLowerCase().includes(q) ||
        (x.sector || '').toLowerCase().includes(q)
      );
    }
    return sorted(r);
  }, [rows, query, sort]);

  return (
    <table className="data">
      <thead>
        <tr>
          <Th k="sym"     label="Symbol"   sort={sort} onSort={onSort} left />
          <Th k="name"    label="Company"  sort={sort} onSort={onSort} left />
          <Th k="sector"  label="Sector"   sort={sort} onSort={onSort} left />
          <Th k="shares"  label="Shares"   sort={sort} onSort={onSort} />
          <Th k="cost"    label="Avg Cost" sort={sort} onSort={onSort} />
          <Th k="peg"     label="PEG"      sort={sort} onSort={onSort} />
          <Th k="pe"      label="P/E"      sort={sort} onSort={onSort} />
          <Th k="eps_ttm" label="EPS TTM"  sort={sort} onSort={onSort} />
          <Th k="eps_yoy" label="EPS YoY" sort={sort} onSort={onSort} />
          <Th k="rev_yoy" label="Rev YoY" sort={sort} onSort={onSort} />
          <Th k="de"      label="D/E"      sort={sort} onSort={onSort} />
          <th>Signal</th>
          <th></th>
        </tr>
      </thead>
      <tbody data-rowstyle={rowStyle}>
        {filtered.map((r) => (
          <tr key={r.id || r.sym}
              className={(r.status || '') + (selected === r.sym ? ' sel' : '')}
              onClick={() => onSelect(r)}>
            <td className="left sigcell" style={{ paddingLeft: 14 }}><span className="sym">{r.sym}</span></td>
            <td className="left co">{r.name}</td>
            <td className="left"><span className="sector-tag">{r.sector}</span></td>
            <td className="num">{r.shares}</td>
            <td className="num">{r.cost != null ? '$' + fmtN(r.cost) : '—'}</td>
            <td className="num" style={{ color: r.peg != null && r.peg >= 0.6 && r.peg <= 1.0 ? 'var(--green)' : undefined }}>
              {fmtN(r.peg)}
            </td>
            <td className="num">{fmtN(r.pe, 1)}</td>
            <td className="num">{fmtN(r.eps_ttm)}</td>
            <td className={'num ' + (r.eps_yoy > 0 ? 'up' : r.eps_yoy < 0 ? 'down' : '')}>{fmtPct(r.eps_yoy)}</td>
            <td className={'num ' + (r.rev_yoy > 0 ? 'up' : r.rev_yoy < 0 ? 'down' : '')}>{fmtPct(r.rev_yoy)}</td>
            <td className="num" style={{ color: r.de != null && r.de > 1.5 ? 'var(--yellow)' : undefined }}>{fmtN(r.de)}</td>
            <td><span className={'badge ' + (r.status || 'none')}>{r.status || 'none'}</span></td>
            <td>
              <span
                style={{ color: 'var(--text-faint)', cursor: 'pointer', fontFamily: 'var(--mono)', fontSize: 14, padding: '0 4px' }}
                title="Remove holding"
                onClick={(e) => { e.stopPropagation(); if (onDelete) onDelete(r.id); }}
              >×</span>
            </td>
          </tr>
        ))}
        {!filtered.length && (
          <tr><td colSpan={12} className="empty">No holdings recorded yet.</td></tr>
        )}
      </tbody>
    </table>
  );
}

/* ============ BROWSE ALL ============ */
const FLAG_LABELS = { ALL: 'All', BUY_CANDIDATE: 'Buy', TRAP_DEMOTED: 'Trap', WATCHLIST: 'Watch', PASS: 'Pass', ERROR: 'Error' };
const FLAG_COLORS = { BUY_CANDIDATE: 'var(--green)', TRAP_DEMOTED: 'var(--red)', WATCHLIST: 'var(--yellow)', PASS: 'var(--text-dim)', ERROR: 'var(--red)', ALL: 'var(--text-dim)' };

function Browse({ rows, query, rowStyle, onSelect, selected, flagFilter, onFlagFilter, total, page, totalPages, onPage }) {
  const { sort, onSort, sorted } = useSort('peg', 'asc');
  const filtered = useMemo(() => sorted(rows || []), [rows, sort]);

  return (
    <div>
      <div className="logfilter" style={{ gap: 8, flexWrap: 'wrap' }}>
        <span style={{ fontSize: 11, color: 'var(--text-faint)', fontFamily: 'var(--mono)', marginRight: 4 }}>FLAG</span>
        {Object.keys(FLAG_LABELS).map((f) => (
          <span key={f}
                className={'chip' + (flagFilter === f ? ' on' : '')}
                style={flagFilter === f ? { color: FLAG_COLORS[f], borderColor: FLAG_COLORS[f] } : {}}
                onClick={() => onFlagFilter(f)}>
            {FLAG_LABELS[f]}
          </span>
        ))}
        <span style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--text-faint)', fontFamily: 'var(--mono)' }}>
          {filtered.length} shown · {total.toLocaleString()} matching
        </span>
      </div>
      <table className="data">
        <thead>
          <tr>
            <Th k="signal"   label=""         sort={sort} onSort={onSort} left />
            <Th k="sym"      label="Symbol"    sort={sort} onSort={onSort} left />
            <Th k="name"     label="Company"   sort={sort} onSort={onSort} left />
            <Th k="sector"   label="Sector"    sort={sort} onSort={onSort} left />
            <Th k="peg"      label="PEG"       sort={sort} onSort={onSort} />
            <Th k="pe"       label="P/E"       sort={sort} onSort={onSort} />
            <Th k="eps_yoy"  label="EPS YoY"  sort={sort} onSort={onSort} />
            <Th k="rev_yoy"  label="Rev YoY"  sort={sort} onSort={onSort} />
            <Th k="mcap"     label="Mkt Cap"   sort={sort} onSort={onSort} />
            <Th k="de"       label="D/E"       sort={sort} onSort={onSort} />
            <th>Flag</th>
          </tr>
        </thead>
        <tbody data-rowstyle={rowStyle}>
          {filtered.map((r) => (
            <tr key={r.sym}
                className={r.signal + (selected === r.sym ? ' sel' : '')}
                onClick={() => onSelect(r)}>
              <td className="left sigcell"><span className={'sigdot ' + r.signal} /></td>
              <td className="left"><span className="sym">{r.sym}</span></td>
              <td className="left co">{r.name}</td>
              <td className="left"><span className="sector-tag">{r.sector}</span></td>
              <td className="num" style={{ color: r.peg != null && r.peg >= 0.6 && r.peg <= 1.0 ? 'var(--green)' : undefined }}>
                {fmtN(r.peg)}
              </td>
              <td className="num">{fmtN(r.pe, 1)}</td>
              <td className={'num ' + (r.eps_yoy > 0 ? 'up' : r.eps_yoy < 0 ? 'down' : '')}>{fmtPct(r.eps_yoy)}</td>
              <td className={'num ' + (r.rev_yoy > 0 ? 'up' : r.rev_yoy < 0 ? 'down' : '')}>{fmtPct(r.rev_yoy)}</td>
              <td className="num">{fmtMcap(r.mcap)}</td>
              <td className="num" style={{ color: r.de != null && r.de > 1.5 ? 'var(--yellow)' : undefined }}>{fmtN(r.de)}</td>
              <td>
                <span style={{ fontFamily: 'var(--mono)', fontSize: 10.5, fontWeight: 600, color: FLAG_COLORS[r.flag] || 'var(--text-dim)' }}>
                  {FLAG_LABELS[r.flag] || r.flag || '—'}
                </span>
              </td>
            </tr>
          ))}
          {!filtered.length && (
            <tr><td colSpan={11} className="empty">No results — try a different filter or run a scan first.</td></tr>
          )}
        </tbody>
      </table>
      {totalPages > 1 && (
        <div style={{
          display: 'flex', alignItems: 'center', gap: 12,
          padding: '10px 22px', borderTop: '1px solid var(--border)',
          background: 'var(--panel)', fontFamily: 'var(--mono)', fontSize: 12, color: 'var(--text-dim)',
        }}>
          <button className="btn" style={{ padding: '4px 14px', fontSize: 11 }}
                  disabled={page === 0} onClick={() => onPage(page - 1)}>← Prev</button>
          <span>Page {page + 1} of {totalPages}</span>
          <button className="btn" style={{ padding: '4px 14px', fontSize: 11 }}
                  disabled={page >= totalPages - 1} onClick={() => onPage(page + 1)}>Next →</button>
        </div>
      )}
    </div>
  );
}

/* ============ SCAN LOG ============ */
function ScanLog({ logLines }) {
  const [filter, setFilter] = useState('all');
  const levels = ['all', 'info', 'warn', 'err', 'ok'];
  const rows = (logLines || []).filter((l) => filter === 'all' || l.lvl === filter);
  return (
    <div className="logwrap">
      <div className="logfilter">
        <span style={{ fontSize: 11, color: 'var(--text-faint)', fontFamily: 'var(--mono)', marginRight: 4 }}>FILTER</span>
        {levels.map((lv) => (
          <span key={lv} className={'chip' + (filter === lv ? ' on' : '')} onClick={() => setFilter(lv)}>{lv.toUpperCase()}</span>
        ))}
        <span style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--text-faint)', fontFamily: 'var(--mono)' }}>{rows.length} lines</span>
      </div>
      {rows.length === 0 && <div className="empty">No log entries yet.</div>}
      {rows.map((l, i) => (
        <div key={i} className={'logline ' + l.lvl}>
          <span className="ts">{l.t}</span>
          <span className={'loglvl ' + l.lvl}>{l.lvl}</span>
          <span className="msg">{l.msg}</span>
        </div>
      ))}
    </div>
  );
}

/* ---------- summary strips ---------- */
function ScanStrip({ stats }) {
  const s = stats || {};
  return (
    <div className="strip">
      <div className="stat">
        <div className="stat-label">Universe</div>
        <div className="stat-val">{(s.universe || 0).toLocaleString()}</div>
        <div className="stat-sub" style={{ color: 'var(--text-faint)' }}>NYSE + Nasdaq</div>
      </div>
      <div className="stat">
        <div className="stat-label">Scanned</div>
        <div className="stat-val">{(s.scanned || 0).toLocaleString()}</div>
        <div className="stat-sub" style={{ color: 'var(--text-faint)' }}>with financials</div>
      </div>
      <div className="stat">
        <div className="stat-label">Buy Candidates</div>
        <div className="stat-val" style={{ color: 'var(--green)' }}>{s.buy || 0}</div>
        <div className="stat-sub up">PEG 0.6–1.0, all criteria</div>
      </div>
      <div className="stat">
        <div className="stat-label">Trap-demoted</div>
        <div className="stat-val" style={{ color: 'var(--red)' }}>{s.trap || 0}</div>
        <div className="stat-sub" style={{ color: 'var(--red)' }}>vetoed: falling earnings</div>
      </div>
      <div className="stat">
        <div className="stat-label">Watchlist</div>
        <div className="stat-val" style={{ color: 'var(--yellow)' }}>{s.watch || 0}</div>
        <div className="stat-sub" style={{ color: 'var(--yellow)' }}>PEG in range, partial</div>
      </div>
      <div className="stat">
        <div className="stat-label">Errors</div>
        <div className="stat-val" style={{ color: 'var(--text-dim)' }}>{s.error || 0}</div>
        <div className="stat-sub" style={{ color: 'var(--text-faint)' }}>no data from yfinance</div>
      </div>
    </div>
  );
}

function HoldingsStrip({ rows }) {
  const h = rows || [];
  const totalCost = h.reduce((a, x) => a + (x.shares || 0) * (x.cost || 0), 0);
  const top = h.reduce((best, x) => (!best || (x.shares || 0) > (best.shares || 0) ? x : best), null);
  return (
    <div className="strip">
      <div className="stat">
        <div className="stat-label">Positions</div>
        <div className="stat-val">{h.length}</div>
        <div className="stat-sub" style={{ color: 'var(--text-faint)' }}>tracked holdings</div>
      </div>
      <div className="stat">
        <div className="stat-label">Cost Basis</div>
        <div className="stat-val">${(totalCost / 1000).toFixed(1)}k</div>
        <div className="stat-sub" style={{ color: 'var(--text-faint)' }}>invested</div>
      </div>
      <div className="stat">
        <div className="stat-label">Largest</div>
        <div className="stat-val" style={{ fontSize: 15 }}>{top ? top.sym : '—'}</div>
        <div className="stat-sub" style={{ color: 'var(--text-faint)' }}>{top ? top.shares + ' shares' : ''}</div>
      </div>
      <div className="stat">
        <div className="stat-label">Buy / Watch</div>
        <div className="stat-val" style={{ fontSize: 15 }}>
          <span style={{ color: 'var(--green)' }}>{h.filter((x) => x.status === 'buy').length}</span>
          <span style={{ color: 'var(--text-faint)', fontSize: 12, margin: '0 4px' }}>/</span>
          <span style={{ color: 'var(--yellow)' }}>{h.filter((x) => x.status === 'watch').length}</span>
        </div>
        <div className="stat-sub" style={{ color: 'var(--text-faint)' }}>screener signals</div>
      </div>
    </div>
  );
}

Object.assign(window, {
  fmtN, fmtPct, fmtMcap, fmtVol, fmtDate,
  ICONS, SearchIcon,
  MarketScan, Watchlist, Holdings, Browse, ScanLog, ScanStrip, HoldingsStrip,
});
