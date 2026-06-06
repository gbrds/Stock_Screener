// Mock data for the personal stock screener.
// Mixed US large-cap equities + ETFs. Numbers are illustrative.

// signal: 'buy' (passes screen), 'watch' (near criteria), 'none'
window.SCREENER = (function () {
  const scan = [
    { sym: 'NVDA', name: 'NVIDIA Corp',          sector: 'Semiconductors',  price: 121.44, chg: 3.21,  mcap: 2980, vol: 312, rvol: 1.8, pe: 64.2, rsi: 71.4, score: 94, signal: 'buy' },
    { sym: 'AVGO', name: 'Broadcom Inc',         sector: 'Semiconductors',  price: 178.02, chg: 2.04,  mcap: 832,  vol: 41,  rvol: 1.4, pe: 49.1, rsi: 63.8, score: 88, signal: 'buy' },
    { sym: 'MSFT', name: 'Microsoft Corp',       sector: 'Software',        price: 428.13, chg: 0.92,  mcap: 3180, vol: 22,  rvol: 0.9, pe: 36.7, rsi: 58.1, score: 81, signal: 'buy' },
    { sym: 'META', name: 'Meta Platforms',       sector: 'Internet',        price: 563.27, chg: 1.47,  mcap: 1430, vol: 18,  rvol: 1.1, pe: 28.4, rsi: 61.2, score: 79, signal: 'buy' },
    { sym: 'GOOGL',name: 'Alphabet Inc A',       sector: 'Internet',        price: 174.55, chg: 0.61,  mcap: 2150, vol: 29,  rvol: 1.0, pe: 24.9, rsi: 55.3, score: 76, signal: 'buy' },
    { sym: 'AMD',  name: 'Advanced Micro Dev',   sector: 'Semiconductors',  price: 158.74, chg: 2.88,  mcap: 256,  vol: 58,  rvol: 1.6, pe: 201.3,rsi: 67.0, score: 72, signal: 'watch' },
    { sym: 'AAPL', name: 'Apple Inc',            sector: 'Hardware',        price: 227.48, chg: -0.34, mcap: 3460, vol: 47,  rvol: 0.8, pe: 34.5, rsi: 49.7, score: 68, signal: 'watch' },
    { sym: 'COST', name: 'Costco Wholesale',     sector: 'Retail',          price: 902.61, chg: 0.78,  mcap: 400,  vol: 2,   rvol: 0.7, pe: 54.8, rsi: 60.4, score: 66, signal: 'watch' },
    { sym: 'AMZN', name: 'Amazon.com Inc',       sector: 'Internet',        price: 186.40, chg: -0.52, mcap: 1940, vol: 38,  rvol: 0.9, pe: 43.2, rsi: 47.9, score: 63, signal: 'watch' },
    { sym: 'JPM',  name: 'JPMorgan Chase',       sector: 'Financials',      price: 221.18, chg: 0.34,  mcap: 631,  vol: 9,   rvol: 0.8, pe: 12.1, rsi: 56.6, score: 61, signal: 'watch' },
    { sym: 'XLK',  name: 'Tech Select SPDR',     sector: 'ETF',             price: 232.07, chg: 1.12,  mcap: 71,   vol: 6,   rvol: 1.0, pe: 0,    rsi: 59.0, score: 58, signal: 'watch' },
    { sym: 'LLY',  name: 'Eli Lilly & Co',       sector: 'Pharma',          price: 782.55, chg: -1.21, mcap: 743,  vol: 4,   rvol: 1.2, pe: 88.0, rsi: 41.3, score: 54, signal: 'none' },
    { sym: 'TSLA', name: 'Tesla Inc',            sector: 'Autos',           price: 248.98, chg: -2.13, mcap: 794,  vol: 96,  rvol: 1.9, pe: 71.6, rsi: 38.2, score: 47, signal: 'none' },
    { sym: 'WMT',  name: 'Walmart Inc',          sector: 'Retail',          price: 80.34,  chg: 0.21,  mcap: 646,  vol: 17,  rvol: 0.7, pe: 30.2, rsi: 52.8, score: 45, signal: 'none' },
    { sym: 'XOM',  name: 'Exxon Mobil',          sector: 'Energy',          price: 118.72, chg: -0.88, mcap: 524,  vol: 14,  rvol: 0.9, pe: 14.0, rsi: 44.1, score: 42, signal: 'none' },
    { sym: 'SPY',  name: 'S&P 500 SPDR',         sector: 'ETF',             price: 571.34, chg: 0.44,  mcap: 558,  vol: 41,  rvol: 0.9, pe: 0,    rsi: 54.0, score: 40, signal: 'none' },
    { sym: 'KO',   name: 'Coca-Cola Co',         sector: 'Staples',         price: 71.09,  chg: 0.12,  mcap: 306,  vol: 12,  rvol: 0.6, pe: 27.1, rsi: 50.2, score: 38, signal: 'none' },
    { sym: 'NFLX', name: 'Netflix Inc',          sector: 'Internet',        price: 701.35, chg: 1.83,  mcap: 301,  vol: 4,   rvol: 1.3, pe: 47.7, rsi: 64.9, score: 57, signal: 'watch' },
    { sym: 'CRM',  name: 'Salesforce Inc',       sector: 'Software',        price: 269.44, chg: -0.41, mcap: 259,  vol: 6,   rvol: 0.8, pe: 47.0, rsi: 46.5, score: 44, signal: 'none' },
    { sym: 'ADBE', name: 'Adobe Inc',            sector: 'Software',        price: 512.88, chg: -1.02, mcap: 227,  vol: 3,   rvol: 0.9, pe: 39.8, rsi: 39.7, score: 41, signal: 'none' },
  ];

  const watchlist = [
    { sym: 'AMD',  name: 'Advanced Micro Dev', sector: 'Semiconductors', price: 158.74, chg: 2.88,  target: 175.00, note: 'Break above 160 = entry', added: '04-21' },
    { sym: 'AAPL', name: 'Apple Inc',          sector: 'Hardware',       price: 227.48, chg: -0.34, target: 240.00, note: 'Wait for RSI > 55',      added: '04-18' },
    { sym: 'NFLX', name: 'Netflix Inc',        sector: 'Internet',       price: 701.35, chg: 1.83,  target: 730.00, note: 'Momentum, earnings 07-18',added: '04-15' },
    { sym: 'COST', name: 'Costco Wholesale',   sector: 'Retail',         price: 902.61, chg: 0.78,  target: 940.00, note: 'Rich valuation, watch',   added: '04-11' },
    { sym: 'JPM',  name: 'JPMorgan Chase',     sector: 'Financials',     price: 221.18, chg: 0.34,  target: 235.00, note: 'Rate-cut beneficiary',    added: '04-09' },
  ];

  const holdings = [
    { sym: 'MSFT', name: 'Microsoft Corp', shares: 42,  cost: 312.40, price: 428.13, sector: 'Software' },
    { sym: 'NVDA', name: 'NVIDIA Corp',    shares: 120, cost: 58.20,  price: 121.44, sector: 'Semiconductors' },
    { sym: 'GOOGL',name: 'Alphabet Inc A', shares: 60,  cost: 138.90, price: 174.55, sector: 'Internet' },
    { sym: 'JPM',  name: 'JPMorgan Chase', shares: 35,  cost: 198.10, price: 221.18, sector: 'Financials' },
    { sym: 'XOM',  name: 'Exxon Mobil',    shares: 50,  cost: 104.55, price: 118.72, sector: 'Energy' },
    { sym: 'KO',   name: 'Coca-Cola Co',   shares: 80,  cost: 60.15,  price: 71.09,  sector: 'Staples' },
  ];

  const log = [
    { t: '14:32:07.214', lvl: 'ok',   msg: 'Scan completed — 512 symbols evaluated, 5 buy candidates' },
    { t: '14:32:07.198', lvl: 'info', msg: 'Ranking by composite score (momentum 0.4 / value 0.3 / vol 0.3)' },
    { t: '14:32:06.880', lvl: 'warn', msg: 'AMD: P/E 201.3 exceeds value threshold — flagged watch' },
    { t: '14:32:05.402', lvl: 'info', msg: 'Fetched fundamentals batch 4/4 (128 symbols)' },
    { t: '14:32:03.991', lvl: 'err',  msg: 'Timeout fetching quote: BRK.B — retry 1/3' },
    { t: '14:32:03.118', lvl: 'info', msg: 'Fetched fundamentals batch 3/4 (128 symbols)' },
    { t: '14:32:01.764', lvl: 'info', msg: 'Applying technical filters: RSI(14), 50/200 SMA cross' },
    { t: '14:32:00.330', lvl: 'info', msg: 'Fetched fundamentals batch 2/4 (128 symbols)' },
    { t: '14:31:58.902', lvl: 'warn', msg: 'TSLA: RSI 38.2 below momentum floor — excluded' },
    { t: '14:31:57.551', lvl: 'info', msg: 'Fetched fundamentals batch 1/4 (128 symbols)' },
    { t: '14:31:56.004', lvl: 'ok',   msg: 'Universe loaded: S&P 500 + 12 ETFs (512 symbols)' },
    { t: '14:31:55.870', lvl: 'info', msg: 'Scan started by user — profile "Momentum + Value"' },
  ];

  return { scan, watchlist, holdings, log };
})();
