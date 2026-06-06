/* views.jsx — shared primitives + the five screener views. Exported to window. */
const { useState, useMemo } = React;

/* ---------- formatting ---------- */
const fmt = (n, d = 2) => n.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const fmtMcap = (b) => (b >= 1000 ? (b / 1000).toFixed(2) + 'T' : b.toFixed(0) + 'B');
const sign = (n) => (n > 0 ? '+' : '') + fmt(n) + '%';

/* ---------- tiny inline icons (stroke, currentColor) ---------- */
const Ico = ({ d, size = 17 }) => (
  <svg className="nav-ico" width={size} height={size} viewBox="0 0 24 24" fill="none"
       stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
    {d}
  </svg>
);
const ICONS = {
  scan: <Ico d={<><path d="M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z"/></>} />,
  watch: <Ico d={<><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z"/><circle cx="12" cy="12" r="3"/></>} />,
  holdings: <Ico d={<><path d="M3 3v18h18"/><path d="M7 14l4-4 3 3 5-6"/></>} />,
  status: <Ico d={<><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>} />,
  log: <Ico d={<><path d="M4 4h16v16H4z"/><path d="M8 9h8M8 13h8M8 17h5"/></>} />,
};
const SearchIcon = () => (
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
    <circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>
  </svg>
);

/* ---------- sortable table header ---------- */
function useSort(initialKey, initialDir = 'desc') {
  const [sort, setSort] = useState({ key: initialKey, dir: initialDir });
  const onSort = (key) =>
    setSort((s) => (s.key === key ? { key, dir: s.dir === 'asc' ? 'desc' : 'asc' } : { key, dir: 'desc' }));
  const sorted = (rows) => {
    const r = [...rows].sort((a, b) => {
      const x = a[sort.key], y = b[sort.key];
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

const ScoreBar = ({ v }) => {
  const color = v >= 75 ? 'var(--green)' : v >= 55 ? 'var(--yellow)' : '#5a5a62';
  return (
    <span className="score-bar">
      <span className="score-track"><span className="score-fill" style={{ width: v + '%', background: color }} /></span>
      <span className="score-val">{v}</span>
    </span>
  );
};

/* ============ MARKET SCAN ============ */
function MarketScan({ query, rowStyle, onSelect, selected, watch, toggleWatch }) {
  const { sort, onSort, sorted } = useSort('score');
  const rows = useMemo(() => {
    let r = SCREENER.scan;
    if (query.trim()) {
      const q = query.toLowerCase();
      r = r.filter((x) => x.sym.toLowerCase().includes(q) || x.name.toLowerCase().includes(q) || x.sector.toLowerCase().includes(q));
    }
    return sorted(r);
  }, [query, sort]);

  return (
    <table className="data">
      <thead>
        <tr>
          <Th k="signal" label="" sort={sort} onSort={onSort} left />
          <Th k="sym" label="Symbol" sort={sort} onSort={onSort} left />
          <Th k="sector" label="Sector" sort={sort} onSort={onSort} left />
          <Th k="price" label="Last" sort={sort} onSort={onSort} />
          <Th k="chg" label="Chg %" sort={sort} onSort={onSort} />
          <Th k="mcap" label="Mkt Cap" sort={sort} onSort={onSort} />
          <Th k="vol" label="Vol (M)" sort={sort} onSort={onSort} />
          <Th k="rvol" label="RVol" sort={sort} onSort={onSort} />
          <Th k="pe" label="P/E" sort={sort} onSort={onSort} />
          <Th k="rsi" label="RSI" sort={sort} onSort={onSort} />
          <Th k="score" label="Score" sort={sort} onSort={onSort} />
        </tr>
      </thead>
      <tbody data-rowstyle={rowStyle}>
        {rows.map((r) => (
          <tr key={r.sym} className={(r.signal) + (selected === r.sym ? ' sel' : '')} onClick={() => onSelect(r)}>
            <td className="left sigcell"><span className={'sigdot ' + r.signal} /></td>
            <td className="left"><span className="sym">{r.sym}</span></td>
            <td className="left"><span className="sector-tag">{r.sector}</span></td>
            <td className="num">{fmt(r.price)}</td>
            <td className={'num ' + (r.chg >= 0 ? 'up' : 'down')}>{sign(r.chg)}</td>
            <td className="num">{fmtMcap(r.mcap)}</td>
            <td className="num">{r.vol}</td>
            <td className="num" style={{ color: r.rvol >= 1.5 ? 'var(--yellow)' : undefined }}>{fmt(r.rvol, 1)}</td>
            <td className="num">{r.pe ? fmt(r.pe, 1) : '—'}</td>
            <td className="num" style={{ color: r.rsi >= 70 ? 'var(--red)' : r.rsi <= 40 ? 'var(--text-dim)' : undefined }}>{fmt(r.rsi, 1)}</td>
            <td><ScoreBar v={r.score} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/* ============ WATCHLIST ============ */
function Watchlist({ query, rowStyle, onSelect, selected }) {
  const { sort, onSort, sorted } = useSort('added', 'desc');
  const rows = useMemo(() => {
    let r = SCREENER.watchlist;
    if (query.trim()) { const q = query.toLowerCase(); r = r.filter((x) => x.sym.toLowerCase().includes(q) || x.name.toLowerCase().includes(q)); }
    return sorted(r);
  }, [query, sort]);
  return (
    <table className="data">
      <thead>
        <tr>
          <Th k="sym" label="Symbol" sort={sort} onSort={onSort} left />
          <Th k="name" label="Name" sort={sort} onSort={onSort} left />
          <Th k="price" label="Last" sort={sort} onSort={onSort} />
          <Th k="chg" label="Chg %" sort={sort} onSort={onSort} />
          <Th k="target" label="Target" sort={sort} onSort={onSort} />
          <Th k="dist" label="To Tgt" sort={sort} onSort={onSort} />
          <th className="left">Note</th>
          <Th k="added" label="Added" sort={sort} onSort={onSort} />
        </tr>
      </thead>
      <tbody data-rowstyle={rowStyle}>
        {rows.map((r) => {
          const dist = ((r.target - r.price) / r.price) * 100;
          return (
            <tr key={r.sym} className={'watch' + (selected === r.sym ? ' sel' : '')} onClick={() => onSelect(r)}>
              <td className="left sigcell" style={{ paddingLeft: 14 }}><span className="sym">{r.sym}</span></td>
              <td className="left co">{r.name}</td>
              <td className="num">{fmt(r.price)}</td>
              <td className={'num ' + (r.chg >= 0 ? 'up' : 'down')}>{sign(r.chg)}</td>
              <td className="num">{fmt(r.target)}</td>
              <td className="num" style={{ color: dist <= 5 ? 'var(--green)' : 'var(--text-dim)' }}>{sign(dist)}</td>
              <td className="left co" style={{ maxWidth: 240, overflow: 'hidden', textOverflow: 'ellipsis' }}>{r.note}</td>
              <td className="num" style={{ color: 'var(--text-faint)' }}>{r.added}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

/* ============ HOLDINGS ============ */
function Holdings({ query, rowStyle, onSelect, selected }) {
  const { sort, onSort, sorted } = useSort('value', 'desc');
  const enriched = SCREENER.holdings.map((h) => {
    const value = h.shares * h.price;
    const cost = h.shares * h.cost;
    const pl = value - cost;
    const plpct = (pl / cost) * 100;
    return { ...h, value, pl, plpct };
  });
  const rows = useMemo(() => {
    let r = enriched;
    if (query.trim()) { const q = query.toLowerCase(); r = r.filter((x) => x.sym.toLowerCase().includes(q) || x.name.toLowerCase().includes(q)); }
    return sorted(r);
  }, [query, sort]);
  return (
    <table className="data">
      <thead>
        <tr>
          <Th k="sym" label="Symbol" sort={sort} onSort={onSort} left />
          <Th k="name" label="Name" sort={sort} onSort={onSort} left />
          <Th k="shares" label="Shares" sort={sort} onSort={onSort} />
          <Th k="cost" label="Avg Cost" sort={sort} onSort={onSort} />
          <Th k="price" label="Last" sort={sort} onSort={onSort} />
          <Th k="value" label="Mkt Value" sort={sort} onSort={onSort} />
          <Th k="pl" label="Unrl P/L" sort={sort} onSort={onSort} />
          <Th k="plpct" label="P/L %" sort={sort} onSort={onSort} />
        </tr>
      </thead>
      <tbody data-rowstyle={rowStyle}>
        {rows.map((r) => (
          <tr key={r.sym} className={(selected === r.sym ? 'sel' : '')} onClick={() => onSelect(r)}>
            <td className="left sigcell" style={{ paddingLeft: 14 }}><span className="sym">{r.sym}</span></td>
            <td className="left co">{r.name}</td>
            <td className="num">{r.shares}</td>
            <td className="num">{fmt(r.cost)}</td>
            <td className="num">{fmt(r.price)}</td>
            <td className="num">${(r.value / 1000).toFixed(1)}k</td>
            <td className={'num ' + (r.pl >= 0 ? 'up' : 'down')}>{(r.pl >= 0 ? '+' : '−')}${fmt(Math.abs(r.pl), 0)}</td>
            <td className={'num ' + (r.plpct >= 0 ? 'up' : 'down')}>{sign(r.plpct)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/* ============ SCAN LOG ============ */
function ScanLog() {
  const [filter, setFilter] = useState('all');
  const levels = ['all', 'info', 'warn', 'err', 'ok'];
  const rows = SCREENER.log.filter((l) => filter === 'all' || l.lvl === filter);
  return (
    <div className="logwrap">
      <div className="logfilter">
        <span style={{ fontSize: 11, color: 'var(--text-faint)', fontFamily: 'var(--mono)', marginRight: 4 }}>FILTER</span>
        {levels.map((lv) => (
          <span key={lv} className={'chip' + (filter === lv ? ' on' : '')} onClick={() => setFilter(lv)}>{lv.toUpperCase()}</span>
        ))}
        <span style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--text-faint)', fontFamily: 'var(--mono)' }}>{rows.length} lines</span>
      </div>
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
function ScanStrip() {
  const s = SCREENER.scan;
  const buys = s.filter((x) => x.signal === 'buy').length;
  const watch = s.filter((x) => x.signal === 'watch').length;
  return (
    <div className="strip">
      <div className="stat"><div className="stat-label">Universe</div><div className="stat-val">512</div><div className="stat-sub" style={{ color: 'var(--text-faint)' }}>S&P 500 + 12 ETFs</div></div>
      <div className="stat"><div className="stat-label">Evaluated</div><div className="stat-val">{s.length}</div><div className="stat-sub" style={{ color: 'var(--text-faint)' }}>passed pre-filter</div></div>
      <div className="stat"><div className="stat-label">Buy Candidates</div><div className="stat-val" style={{ color: 'var(--green)' }}>{buys}</div><div className="stat-sub up">score ≥ 75</div></div>
      <div className="stat"><div className="stat-label">Watch</div><div className="stat-val" style={{ color: 'var(--yellow)' }}>{watch}</div><div className="stat-sub" style={{ color: 'var(--yellow)' }}>near criteria</div></div>
      <div className="stat"><div className="stat-label">Last Scan</div><div className="stat-val" style={{ fontSize: 15 }}>14:32:07</div><div className="stat-sub" style={{ color: 'var(--text-faint)' }}>11.2s elapsed</div></div>
    </div>
  );
}
function HoldingsStrip() {
  const h = SCREENER.holdings;
  const value = h.reduce((a, x) => a + x.shares * x.price, 0);
  const cost = h.reduce((a, x) => a + x.shares * x.cost, 0);
  const pl = value - cost;
  const plpct = (pl / cost) * 100;
  const day = h.reduce((a, x) => a + x.shares * x.price * 0, 0);
  return (
    <div className="strip">
      <div className="stat"><div className="stat-label">Market Value</div><div className="stat-val">${(value / 1000).toFixed(1)}k</div><div className="stat-sub" style={{ color: 'var(--text-faint)' }}>{h.length} positions</div></div>
      <div className="stat"><div className="stat-label">Cost Basis</div><div className="stat-val">${(cost / 1000).toFixed(1)}k</div><div className="stat-sub" style={{ color: 'var(--text-faint)' }}>invested</div></div>
      <div className="stat"><div className="stat-label">Unrealized P/L</div><div className="stat-val up">+${(pl / 1000).toFixed(1)}k</div><div className="stat-sub up">{sign(plpct)}</div></div>
      <div className="stat"><div className="stat-label">Top Position</div><div className="stat-val" style={{ fontSize: 15 }}>NVDA</div><div className="stat-sub up">+108.7%</div></div>
    </div>
  );
}

Object.assign(window, {
  fmt, fmtMcap, sign, ICONS, SearchIcon,
  MarketScan, Watchlist, Holdings, ScanLog, ScanStrip, HoldingsStrip,
});
