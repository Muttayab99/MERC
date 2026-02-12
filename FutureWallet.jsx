// React hooks are available globally via CDN (see index.html)

// ─── API Configuration ────────────────────────────────────────────────────────
const API_URL = "http://localhost:5000";

// ─── Default Financial Configuration ──────────────────────────────────────────
const DEFAULT_CONFIG = {
  initial_balance: { USD: 10000 },
  income: [{ id: "salary", amount: 5000, currency: "USD", frequency_days: 30 }],
  expenses: [
    { id: "rent", amount: 1500, currency: "USD", frequency_days: 30, category: "housing" },
    { id: "food", amount: 500, currency: "USD", frequency_days: 7, category: "food" },
  ],
  assets: [{ id: "savings", name: "Savings Account", type: "yield", liquidity_tier: 1, purchase_value: 3000, current_value: 3000, currency: "USD", yield_rate: 0.04, sale_penalty: 0 }],
  liabilities: [{ name: "Car Loan", type: "loan", original_balance: 15000, remaining_balance: 12000, currency: "USD", due_date: "2028-01-01", interest_rate: 0.06, penalty_rate: 0.02 }],
  exchange_rates: [
    { date: "2026-01-01", from: "USD", to: "EUR", rate: 0.85 },
    { date: "2026-01-01", from: "USD", to: "GBP", rate: 0.75 },
  ],
};

let _configCounter = 0;
const uid = () => `_${++_configCounter}`;

// ─── Sparkline Component ──────────────────────────────────────────────────────
function Sparkline({ data, width = 120, height = 36, color = "#d4a24c", fill = true }) {
  const min = Math.min(...data), max = Math.max(...data), range = max - min || 1;
  const pts = data.map((v, i) => {
    const x = (i / (data.length - 1)) * width;
    const y = height - ((v - min) / range) * (height - 4) - 2;
    return `${x},${y}`;
  }).join(" ");
  const fillPath = `M0,${height} L${pts.split(" ").map(p => p).join(" L")} L${width},${height} Z`;
  return (
    <svg width={width} height={height} style={{ overflow: "visible" }}>
      {fill && (
        <defs>
          <linearGradient id={`sg-${color.replace("#", "")}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity="0.3" />
            <stop offset="100%" stopColor={color} stopOpacity="0" />
          </linearGradient>
        </defs>
      )}
      {fill && <polygon points={`0,${height} ${pts} ${width},${height}`} fill={`url(#sg-${color.replace("#", "")})`} />}
      <polyline points={pts} fill="none" stroke={color} strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

// ─── Ring Gauge ───────────────────────────────────────────────────────────────
function RingGauge({ value, max, size = 80, strokeWidth = 7, color, label, sublabel }) {
  const r = (size - strokeWidth * 2) / 2;
  const circ = 2 * Math.PI * r;
  const pct = Math.min(value / max, 1);
  const dash = pct * circ;
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 4 }}>
      <svg width={size} height={size} style={{ transform: "rotate(-90deg)" }}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#1e1e2a" strokeWidth={strokeWidth} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={strokeWidth}
          strokeDasharray={`${dash} ${circ}`} strokeLinecap="round"
          style={{ transition: "stroke-dasharray 1.2s cubic-bezier(0.34,1.56,0.64,1)" }} />
      </svg>
      <div style={{ marginTop: -size - 4, height: size, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
        <span style={{ fontSize: 16, fontWeight: 700, color: "#f0ead6", fontFamily: "'DM Mono', monospace", letterSpacing: "-0.5px" }}>{label}</span>
        {sublabel && <span style={{ fontSize: 9, color: "#6b6b7e", letterSpacing: "0.08em", textTransform: "uppercase", marginTop: 1 }}>{sublabel}</span>}
      </div>
    </div>
  );
}

// ─── Monte Carlo Fan Chart ────────────────────────────────────────────────────
function FanChart({ branches, main, width = 520, height = 160 }) {
  const allVals = [...branches.flat(), ...main];
  const min = Math.min(...allVals); const max = Math.max(...allVals); const range = max - min || 1;
  const len = main.length;
  const sample = (arr) => arr.filter((_, i) => i % Math.max(1, Math.floor(len / 80)) === 0);

  const toPath = (arr) => {
    const s = sample(arr);
    return s.map((v, i) => {
      const x = (i / (s.length - 1)) * width;
      const y = height - ((v - min) / range) * (height - 12) - 6;
      return `${x},${y}`;
    }).join(" ");
  };

  const mainS = sample(main);
  const mainPts = mainS.map((v, i) => {
    const x = (i / (mainS.length - 1)) * width;
    const y = height - ((v - min) / range) * (height - 12) - 6;
    return [x, y];
  });

  return (
    <svg width={width} height={height} style={{ overflow: "visible" }}>
      <defs>
        <linearGradient id="fanfill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#d4a24c" stopOpacity="0.06" />
          <stop offset="100%" stopColor="#d4a24c" stopOpacity="0.01" />
        </linearGradient>
      </defs>
      {branches.map((b, i) => (
        <polyline key={i} points={toPath(b)} fill="none"
          stroke={i % 3 === 0 ? "#d4a24c" : "#3a2e1a"}
          strokeWidth={i % 3 === 0 ? 0.8 : 0.5} strokeOpacity="0.35"
          strokeLinecap="round" strokeLinejoin="round" />
      ))}
      <polyline points={mainPts.map(([x, y]) => `${x},${y}`).join(" ")} fill="none"
        stroke="#d4a24c" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      {mainPts.length > 0 && (
        <circle cx={mainPts[mainPts.length - 1][0]} cy={mainPts[mainPts.length - 1][1]}
          r="4" fill="#d4a24c" />
      )}
    </svg>
  );
}

// ─── CSS Animations ───────────────────────────────────────────────────────────
const styles = `
  @import url('https://fonts.googleapis.com/css2?family=DM+Serif+Display:ital@0;1&family=DM+Mono:wght@300;400;500&family=Syne:wght@400;500;600;700;800&display=swap');

  * { box-sizing: border-box; margin: 0; padding: 0; }

  :root {
    --bg: #0b0b10;
    --surface: #111118;
    --surface2: #16161f;
    --border: #1e1e2a;
    --border2: #252535;
    --gold: #d4a24c;
    --gold2: #e8c06a;
    --goldDim: #8a6530;
    --text: #f0ead6;
    --textMid: #9494a8;
    --textDim: #4a4a5a;
    --green: #4ecb7f;
    --red: #e05a5a;
    --blue: #5a9ae0;
  }

  body { background: var(--bg); color: var(--text); font-family: 'Syne', sans-serif; overflow-x: hidden; }

  @keyframes fadeUp { from { opacity: 0; transform: translateY(18px); } to { opacity: 1; transform: translateY(0); } }
  @keyframes fadeIn { from { opacity: 0; } to { opacity: 1; } }
  @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.4; } }
  @keyframes shimmer { 0% { background-position: -200% 0; } 100% { background-position: 200% 0; } }
  @keyframes scanLine { 0% { transform: translateY(-100%); } 100% { transform: translateY(100vh); } }

  .fade-up { animation: fadeUp 0.6s cubic-bezier(0.23,1,0.32,1) both; }
  .fade-up-1 { animation-delay: 0.05s; }
  .fade-up-2 { animation-delay: 0.12s; }
  .fade-up-3 { animation-delay: 0.2s; }
  .fade-up-4 { animation-delay: 0.28s; }
  .fade-up-5 { animation-delay: 0.36s; }
  .fade-up-6 { animation-delay: 0.44s; }

  .card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    position: relative;
    overflow: hidden;
    transition: border-color 0.2s, box-shadow 0.2s;
  }
  .card:hover { border-color: var(--border2); box-shadow: 0 0 32px rgba(212,162,76,0.05); }
  .card::before {
    content: '';
    position: absolute;
    inset: 0;
    background: radial-gradient(ellipse at top left, rgba(212,162,76,0.04) 0%, transparent 60%);
    pointer-events: none;
  }

  .stat-label {
    font-size: 10px;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--textDim);
    font-family: 'DM Mono', monospace;
    font-weight: 500;
  }

  .stat-value {
    font-family: 'DM Mono', monospace;
    font-weight: 500;
    color: var(--text);
    letter-spacing: -0.5px;
  }

  .vibe-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 12px;
    border-radius: 100px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    font-family: 'DM Mono', monospace;
  }

  .vibe-Thriving { background: rgba(78,203,127,0.1); color: #4ecb7f; border: 1px solid rgba(78,203,127,0.2); }
  .vibe-Stable   { background: rgba(212,162,76,0.1);  color: #d4a24c; border: 1px solid rgba(212,162,76,0.2); }
  .vibe-Stressed { background: rgba(224,90,90,0.1);   color: #e05a5a; border: 1px solid rgba(224,90,90,0.2); }
  .vibe-Critical { background: rgba(180,40,40,0.15);  color: #ff6060; border: 1px solid rgba(180,40,40,0.3); }

  .nav-link {
    padding: 8px 16px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.04em;
    cursor: pointer;
    transition: all 0.15s;
    color: var(--textMid);
    border: 1px solid transparent;
    background: none;
  }
  .nav-link:hover { color: var(--text); }
  .nav-link.active { color: var(--gold); background: rgba(212,162,76,0.08); border-color: rgba(212,162,76,0.15); }

  .progress-bar {
    height: 4px;
    border-radius: 2px;
    background: var(--border);
    overflow: hidden;
  }
  .progress-fill {
    height: 100%;
    border-radius: 2px;
    transition: width 1s cubic-bezier(0.34,1.56,0.64,1);
  }

  .shock-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--red); animation: pulse 2s ease-in-out infinite; flex-shrink: 0; }
  .live-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--green); animation: pulse 2s ease-in-out infinite; flex-shrink: 0; }

  .grid-overlay {
    position: absolute;
    inset: 0;
    background-image: linear-gradient(rgba(255,255,255,0.015) 1px, transparent 1px),
      linear-gradient(90deg, rgba(255,255,255,0.015) 1px, transparent 1px);
    background-size: 32px 32px;
    pointer-events: none;
  }

  .scrollbar-hide::-webkit-scrollbar { display: none; }
  .scrollbar-hide { -ms-overflow-style: none; scrollbar-width: none; }

  .ticker-wrap {
    overflow: hidden;
    white-space: nowrap;
  }
  @keyframes tickerScroll {
    0% { transform: translateX(0); }
    100% { transform: translateX(-50%); }
  }
  .ticker-inner {
    display: inline-flex;
    animation: tickerScroll 28s linear infinite;
  }

  input[type=range] {
    -webkit-appearance: none;
    width: 100%;
    height: 4px;
    background: var(--border2);
    border-radius: 2px;
    outline: none;
  }
  input[type=range]::-webkit-slider-thumb {
    -webkit-appearance: none;
    width: 14px; height: 14px;
    border-radius: 50%;
    background: var(--gold);
    cursor: pointer;
    border: 2px solid var(--bg);
    transition: transform 0.15s;
  }
  input[type=range]::-webkit-slider-thumb:hover { transform: scale(1.3); }

  .tab-bar {
    display: flex;
    gap: 4px;
    padding: 4px;
    background: var(--surface2);
    border-radius: 10px;
    border: 1px solid var(--border);
  }
  .tab {
    padding: 6px 16px;
    border-radius: 7px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    cursor: pointer;
    transition: all 0.15s;
    color: var(--textDim);
    border: none;
    background: none;
  }
  .tab.active {
    background: var(--surface);
    color: var(--gold);
    box-shadow: 0 1px 4px rgba(0,0,0,0.4);
  }
  .tab:hover:not(.active) { color: var(--textMid); }

  .currency-tag {
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 10px;
    font-family: 'DM Mono', monospace;
    font-weight: 500;
    letter-spacing: 0.06em;
    background: rgba(212,162,76,0.08);
    color: var(--gold);
    border: 1px solid rgba(212,162,76,0.15);
  }

  @keyframes countUp {
    from { opacity: 0; transform: translateY(8px); }
    to { opacity: 1; transform: translateY(0); }
  }
  .count-anim { animation: countUp 0.5s cubic-bezier(0.23,1,0.32,1) both; }

  /* ── Configuration Panel ──────────────────────────────── */
  .fw-input {
    width: 100%;
    padding: 7px 10px;
    background: var(--surface2);
    border: 1px solid var(--border);
    border-radius: 6px;
    color: var(--text);
    font-family: 'DM Mono', monospace;
    font-size: 12px;
    outline: none;
    transition: border-color 0.15s;
  }
  .fw-input:focus { border-color: var(--gold); }
  .fw-input::placeholder { color: var(--textDim); }

  .fw-select {
    padding: 7px 10px;
    background: var(--surface2);
    border: 1px solid var(--border);
    border-radius: 6px;
    color: var(--text);
    font-family: 'DM Mono', monospace;
    font-size: 12px;
    outline: none;
    appearance: none;
    cursor: pointer;
  }
  .fw-select:focus { border-color: var(--gold); }

  .fw-btn {
    padding: 6px 14px;
    background: rgba(212,162,76,0.08);
    border: 1px solid rgba(212,162,76,0.18);
    border-radius: 6px;
    color: var(--gold);
    font-family: 'DM Mono', monospace;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.06em;
    cursor: pointer;
    transition: all 0.15s;
    text-transform: uppercase;
  }
  .fw-btn:hover { background: rgba(212,162,76,0.15); border-color: rgba(212,162,76,0.3); }

  .fw-btn-primary {
    background: var(--gold) !important;
    color: var(--bg) !important;
    border: none;
    padding: 12px 32px;
    font-size: 12px;
    font-weight: 700;
    border-radius: 8px;
    letter-spacing: 0.08em;
  }
  .fw-btn-primary:hover { background: var(--gold2) !important; }

  .fw-btn-danger {
    background: rgba(224,90,90,0.08);
    border-color: rgba(224,90,90,0.18);
    color: #e05a5a;
  }
  .fw-btn-danger:hover { background: rgba(224,90,90,0.18); }

  .config-item {
    background: var(--surface2);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 12px;
    margin-bottom: 8px;
    position: relative;
  }
  .config-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    margin-bottom: 6px;
  }
  .config-row-3 {
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    gap: 8px;
    margin-bottom: 6px;
  }
  .field-label {
    font-size: 9px;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--textDim);
    font-family: 'DM Mono', monospace;
    margin-bottom: 3px;
  }
  .config-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
  }
  .error-banner {
    background: rgba(224,90,90,0.1);
    border: 1px solid rgba(224,90,90,0.2);
    border-radius: 8px;
    padding: 12px 16px;
    margin-bottom: 16px;
    font-family: 'DM Mono', monospace;
    font-size: 12px;
    color: #e05a5a;
    display: flex;
    align-items: center;
    gap: 8px;
  }
`;

// ─── Formatters ───────────────────────────────────────────────────────────────
const fmt = (n) => new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(n);
const fmtPct = (n) => `${(n * 100).toFixed(1)}%`;
const fmtScore = (n) => Math.round(n).toString();

// ─── Ticker Data ──────────────────────────────────────────────────────────────
const tickers = [
  { sym: "USD/EUR", val: "0.8503", chg: "+0.12%" },
  { sym: "USD/GBP", val: "0.7891", chg: "-0.07%" },
  { sym: "USD/JPY", val: "153.20", chg: "+0.31%" },
  { sym: "USD/CHF", val: "0.8834", chg: "-0.04%" },
  { sym: "BTC/USD", val: "63,420", chg: "+1.82%" },
  { sym: "ETH/USD", val: "3,281", chg: "+0.95%" },
  { sym: "SPX", val: "5,148", chg: "+0.29%" },
  { sym: "GOLD", val: "2,041", chg: "+0.43%" },
];

// ─── Main App ─────────────────────────────────────────────────────────────────
function FutureWallet() {
  // ── Simulation params ──────────────────────────────
  const [seed, setSeed] = useState(42);
  const [simDays, setSimDays] = useState(365);
  const [startDate, setStartDate] = useState("2026-01-01");

  // ── Financial configuration ────────────────────────
  const [config, setConfig] = useState(DEFAULT_CONFIG);

  // ── UI state ───────────────────────────────────────
  const [activeTab, setActiveTab] = useState("overview");
  const [showConfig, setShowConfig] = useState(true);
  const [configSection, setConfigSection] = useState("balances");
  const [animKey, setAnimKey] = useState(0);

  // ── API state ──────────────────────────────────────
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  // ── Scenario Builder state ─────────────────────────
  const [branchDay, setBranchDay] = useState(90);
  const [branchMod, setBranchMod] = useState("remove_expense");  // modification type
  const [branchTarget, setBranchTarget] = useState("");           // which expense/income to modify
  const [branchResult, setBranchResult] = useState(null);
  const [branchLoading, setBranchLoading] = useState(false);

  // ── Onboarding wizard step ─────────────────────────
  const [onboardStep, setOnboardStep] = useState(0);
  const onboardSections = ["balances", "income", "expenses", "assets", "liabilities", "rates"];

  // ── Run simulation via backend API ─────────────────
  const runSimulation = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_URL}/api/simulate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          seed,
          start_date: startDate,
          num_days: simDays,
          num_branches: 10,
          ...config,
        }),
      });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.error || `Server error (${res.status})`);
      }
      const data = await res.json();
      if (data.error) throw new Error(data.error);
      setResult(data);
      setAnimKey((k) => k + 1);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [seed, simDays, startDate, config]);

  // No auto-run — user configures inputs first, then clicks RUN

  // ── Run scenario branch comparison ─────────────────
  const runBranch = useCallback(async () => {
    setBranchLoading(true);
    try {
      // Build branch config by modifying the base config
      const branchConfig = JSON.parse(JSON.stringify(config));
      if (branchMod === "remove_expense" && branchTarget) {
        branchConfig.expenses = branchConfig.expenses.filter(e => e.id !== branchTarget);
      } else if (branchMod === "remove_income" && branchTarget) {
        branchConfig.income = branchConfig.income.filter(e => e.id !== branchTarget);
      } else if (branchMod === "double_income") {
        branchConfig.income = branchConfig.income.map(e => ({ ...e, amount: e.amount * 2 }));
      } else if (branchMod === "halve_expenses") {
        branchConfig.expenses = branchConfig.expenses.map(e => ({ ...e, amount: e.amount * 0.5 }));
      } else if (branchMod === "no_assets") {
        branchConfig.assets = [];
      }
      const res = await fetch(`${API_URL}/api/branch`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          seed,
          start_date: startDate,
          num_days: simDays,
          branch_day: branchDay,
          base_config: config,
          branch_config: branchConfig,
        }),
      });
      if (!res.ok) { const errBody = await res.json().catch(() => ({})); throw new Error(errBody.error || `Branch error (${res.status})`); }
      const data = await res.json();
      if (data.error) throw new Error(data.error);
      setBranchResult(data);
    } catch (e) {
      setError(e.message);
    } finally {
      setBranchLoading(false);
    }
  }, [seed, simDays, startDate, config, branchDay, branchMod, branchTarget]);

  // ── Config updaters ────────────────────────────────
  const updateConfig = (key, value) => setConfig((c) => ({ ...c, [key]: value }));
  const addListItem = (key, item) => setConfig((c) => ({ ...c, [key]: [...c[key], { ...item, _key: uid() }] }));
  const removeListItem = (key, idx) => setConfig((c) => ({ ...c, [key]: c[key].filter((_, i) => i !== idx) }));
  const updateListItem = (key, idx, field, value) =>
    setConfig((c) => ({
      ...c,
      [key]: c[key].map((item, i) => (i === idx ? { ...item, [field]: value } : item)),
    }));

  // ── Derived sim object (matches original shape) ────
  const sim = result
    ? {
      balances: result.balances || [],
      credit: Math.round(result.output?.scores?.credit_score || 0),
      nav: result.output?.assets?.nav || 0,
      liquidRatio: result.output?.assets?.liquidity_ratio || 0,
      resilience: Math.round(result.output?.scores?.resilience_score || 0),
      vibe: result.output?.health?.financial_vibe || "Stable",
      shocks: (result.shocks || []).map((s) => ({
        day: s.day,
        amount: -(s.magnitude || 0),
        type: s.type,
      })),
      branches: result.branches || [],
      days: simDays,
    }
    : null;

  const vibeColor = { Thriving: "#4ecb7f", Stable: "#d4a24c", Stressed: "#e05a5a", Critical: "#ff4444" };
  const petEmoji = { Thriving: "🦁", Stable: "🐱", Stressed: "🐶", Critical: "🐾" };

  // No full-screen block — dashboard always renders.
  // When sim is null, the results sections show a "configure & run" prompt.

  const finalBalance = sim ? sim.balances[sim.balances.length - 1] : 0;
  const p5 = result?.monte_carlo?.p5 ?? 0;
  const p95 = result?.monte_carlo?.p95 ?? 0;
  const collapseCount = result?.monte_carlo?.collapse_count ?? 0;
  const collapsePct = result?.monte_carlo?.collapse_probability ?? 0;
  const numBranches = result?.monte_carlo?.num_branches ?? 10;

  // Downsample balance history for chart
  const chartData = sim ? sim.balances.filter((_, i) => i % Math.max(1, Math.floor(sim.balances.length / 80)) === 0) : [];

  return (
    <>
      <style>{styles}</style>
      <div style={{ minHeight: "100vh", background: "var(--bg)", position: "relative" }}>
        <div className="grid-overlay" />

        {/* TICKER */}
        <div style={{ borderBottom: "1px solid var(--border)", background: "var(--surface)", padding: "0" }}>
          <div className="ticker-wrap" style={{ padding: "8px 0" }}>
            <div className="ticker-inner">
              {[...tickers, ...tickers].map((t, i) => (
                <span key={i} style={{ display: "inline-flex", alignItems: "center", gap: 8, padding: "0 28px", borderRight: "1px solid var(--border)", fontSize: 11 }}>
                  <span style={{ fontFamily: "'DM Mono', monospace", color: "var(--textMid)", letterSpacing: "0.06em" }}>{t.sym}</span>
                  <span style={{ fontFamily: "'DM Mono', monospace", color: "var(--text)", fontWeight: 500 }}>{t.val}</span>
                  <span style={{ fontFamily: "'DM Mono', monospace", color: t.chg.startsWith("+") ? "#4ecb7f" : "#e05a5a", fontSize: 10 }}>{t.chg}</span>
                </span>
              ))}
            </div>
          </div>
        </div>

        {/* HEADER */}
        <div style={{ borderBottom: "1px solid var(--border)", background: "rgba(11,11,16,0.95)", backdropFilter: "blur(20px)", position: "sticky", top: 0, zIndex: 100 }}>
          <div style={{ maxWidth: 1200, margin: "0 auto", padding: "0 32px", display: "flex", alignItems: "center", justifyContent: "space-between", height: 60 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <div style={{ width: 28, height: 28, borderRadius: 8, background: "linear-gradient(135deg, #d4a24c, #8a6530)", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 14 }}>◈</div>
                <div>
                  <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 16, color: "var(--text)", letterSpacing: "0.02em" }}>MERC</div>
                  <div style={{ fontSize: 9, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.1em", textTransform: "uppercase", marginTop: -2 }}>Financial Projection Engine</div>
                </div>
              </div>
              <div style={{ width: 1, height: 24, background: "var(--border)", marginLeft: 8 }} />
              <div style={{ display: "flex", gap: 2 }}>
                {["overview", "scenarios", "shocks", "portfolio"].map(t => (
                  <button key={t} className={`nav-link ${activeTab === t ? "active" : ""}`} onClick={() => setActiveTab(t)}>
                    {t === "scenarios" ? "Scenario Builder" : t === "shocks" ? "Shock Timeline" : t === "portfolio" ? "Portfolio" : "Overview"}
                  </button>
                ))}
              </div>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
              <div className="live-dot" />
              <span style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: "var(--textDim)", letterSpacing: "0.08em" }}>LIVE SIM</span>
              <div style={{ padding: "6px 14px", background: "rgba(212,162,76,0.1)", border: "1px solid rgba(212,162,76,0.2)", borderRadius: 8, fontSize: 11, color: "var(--gold)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.06em" }}>
                MERC
              </div>
            </div>
          </div>
        </div>

        {/* CONTENT */}
        <div style={{ maxWidth: 1200, margin: "0 auto", padding: "32px 32px 80px" }}>

          {/* ERROR BANNER */}
          {error && (
            <div className="error-banner">
              <span>⚠</span>
              <span>{error}</span>
              <button className="fw-btn fw-btn-danger" style={{ marginLeft: "auto" }} onClick={() => setError(null)}>DISMISS</button>
            </div>
          )}

          {/* LOADING OVERLAY */}
          {loading && sim && (
            <div style={{ background: "rgba(11,11,16,0.75)", border: "1px solid var(--border)", borderRadius: 10, padding: "14px 24px", marginBottom: 16, display: "flex", alignItems: "center", gap: 12, backdropFilter: "blur(4px)" }}>
              <div className="live-dot" style={{ background: "var(--gold)" }} />
              <span style={{ fontSize: 11, fontFamily: "'DM Mono', monospace", color: "var(--gold)", letterSpacing: "0.1em", animation: "pulse 1s ease-in-out infinite" }}>COMPUTING...</span>
              <span style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: "var(--textDim)" }}>{simDays}d · seed #{seed}</span>
            </div>
          )}

          {/* CONFIGURATION PANEL */}
          <div className="fade-up" style={{ marginBottom: 20 }}>
            <div className="card" style={{ padding: showConfig ? 24 : 0, overflow: "hidden" }}>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: showConfig ? 0 : "14px 24px", cursor: "pointer" }} onClick={() => setShowConfig((v) => !v)}>
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <span style={{ fontFamily: "'DM Serif Display', serif", fontSize: 15, color: "var(--text)" }}>Financial Configuration</span>
                  <span style={{ fontSize: 10, color: "var(--textDim)", fontFamily: "'DM Mono', monospace" }}>{showConfig ? "▲ COLLAPSE" : "▼ EXPAND TO CONFIGURE"}</span>
                </div>
                <button className="fw-btn fw-btn-primary" style={{ padding: "8px 24px" }} onClick={(e) => { e.stopPropagation(); runSimulation(); }} disabled={loading}>
                  {loading ? "COMPUTING..." : "▶ RUN SIMULATION"}
                </button>
              </div>
              {showConfig && (
                <div style={{ marginTop: 16 }}>
                  {/* Sub-tabs */}
                  <div className="tab-bar" style={{ marginBottom: 16 }}>
                    {[
                      { key: "balances", label: "Balances" },
                      { key: "income", label: "Income" },
                      { key: "expenses", label: "Expenses" },
                      { key: "assets", label: "Assets" },
                      { key: "liabilities", label: "Liabilities" },
                      { key: "rates", label: "Rates" },
                    ].map((t) => (
                      <button key={t.key} className={`tab ${configSection === t.key ? "active" : ""}`} onClick={() => setConfigSection(t.key)}>
                        {t.label}
                      </button>
                    ))}
                  </div>

                  {/* BALANCES */}
                  {configSection === "balances" && (
                    <div>
                      <div className="config-header">
                        <span className="stat-label">Initial Balances by Currency</span>
                        <button className="fw-btn" onClick={() => updateConfig("initial_balance", { ...config.initial_balance, "": 0 })}>+ ADD</button>
                      </div>
                      {Object.entries(config.initial_balance).map(([cur, amt], i) => (
                        <div key={i} className="config-item">
                          <div className="config-row">
                            <div>
                              <div className="field-label">Currency</div>
                              <input className="fw-input" value={cur} placeholder="USD" onChange={(e) => {
                                const nb = { ...config.initial_balance };
                                const val = nb[cur]; delete nb[cur]; nb[e.target.value] = val;
                                updateConfig("initial_balance", nb);
                              }} />
                            </div>
                            <div>
                              <div className="field-label">Amount</div>
                              <input className="fw-input" type="number" value={amt} onChange={(e) => updateConfig("initial_balance", { ...config.initial_balance, [cur]: +e.target.value })} />
                            </div>
                          </div>
                          <button className="fw-btn fw-btn-danger" style={{ position: "absolute", top: 8, right: 8, padding: "2px 8px", fontSize: 9 }} onClick={() => {
                            const nb = { ...config.initial_balance }; delete nb[cur]; updateConfig("initial_balance", nb);
                          }}>✕</button>
                        </div>
                      ))}
                      <div className="config-row" style={{ marginTop: 12 }}>
                        <div>
                          <div className="field-label">Start Date</div>
                          <input className="fw-input" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
                        </div>
                        <div />
                      </div>
                    </div>
                  )}

                  {/* INCOME */}
                  {configSection === "income" && (
                    <div>
                      <div className="config-header">
                        <span className="stat-label">Income Sources</span>
                        <button className="fw-btn" onClick={() => addListItem("income", { id: `inc_${Date.now()}`, amount: 0, currency: "USD", frequency_days: 30 })}>+ ADD</button>
                      </div>
                      {config.income.map((inc, i) => (
                        <div key={inc._key || i} className="config-item">
                          <div className="config-row">
                            <div><div className="field-label">ID / Name</div><input className="fw-input" value={inc.id} onChange={(e) => updateListItem("income", i, "id", e.target.value)} /></div>
                            <div><div className="field-label">Amount</div><input className="fw-input" type="number" value={inc.amount} onChange={(e) => updateListItem("income", i, "amount", +e.target.value)} /></div>
                          </div>
                          <div className="config-row">
                            <div><div className="field-label">Currency</div><input className="fw-input" value={inc.currency} onChange={(e) => updateListItem("income", i, "currency", e.target.value)} /></div>
                            <div><div className="field-label">Frequency (days)</div><input className="fw-input" type="number" value={inc.frequency_days} onChange={(e) => updateListItem("income", i, "frequency_days", +e.target.value)} /></div>
                          </div>
                          <button className="fw-btn fw-btn-danger" style={{ position: "absolute", top: 8, right: 8, padding: "2px 8px", fontSize: 9 }} onClick={() => removeListItem("income", i)}>✕</button>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* EXPENSES */}
                  {configSection === "expenses" && (
                    <div>
                      <div className="config-header">
                        <span className="stat-label">Recurring Expenses</span>
                        <button className="fw-btn" onClick={() => addListItem("expenses", { id: `exp_${Date.now()}`, amount: 0, currency: "USD", frequency_days: 30, category: "other" })}>+ ADD</button>
                      </div>
                      {config.expenses.map((exp, i) => (
                        <div key={exp._key || i} className="config-item">
                          <div className="config-row">
                            <div><div className="field-label">ID / Name</div><input className="fw-input" value={exp.id} onChange={(e) => updateListItem("expenses", i, "id", e.target.value)} /></div>
                            <div><div className="field-label">Amount</div><input className="fw-input" type="number" value={exp.amount} onChange={(e) => updateListItem("expenses", i, "amount", +e.target.value)} /></div>
                          </div>
                          <div className="config-row-3">
                            <div><div className="field-label">Currency</div><input className="fw-input" value={exp.currency} onChange={(e) => updateListItem("expenses", i, "currency", e.target.value)} /></div>
                            <div><div className="field-label">Frequency (days)</div><input className="fw-input" type="number" value={exp.frequency_days} onChange={(e) => updateListItem("expenses", i, "frequency_days", +e.target.value)} /></div>
                            <div><div className="field-label">Category</div><input className="fw-input" value={exp.category} onChange={(e) => updateListItem("expenses", i, "category", e.target.value)} /></div>
                          </div>
                          <button className="fw-btn fw-btn-danger" style={{ position: "absolute", top: 8, right: 8, padding: "2px 8px", fontSize: 9 }} onClick={() => removeListItem("expenses", i)}>✕</button>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* ASSETS */}
                  {configSection === "assets" && (
                    <div>
                      <div className="config-header">
                        <span className="stat-label">Assets</span>
                        <button className="fw-btn" onClick={() => addListItem("assets", { id: `asset_${Date.now()}`, name: "", type: "yield", liquidity_tier: 1, purchase_value: 0, current_value: 0, currency: "USD", yield_rate: 0, sale_penalty: 0 })}>+ ADD</button>
                      </div>
                      {config.assets.map((a, i) => (
                        <div key={a._key || i} className="config-item">
                          <div className="config-row-3">
                            <div><div className="field-label">ID</div><input className="fw-input" value={a.id} onChange={(e) => updateListItem("assets", i, "id", e.target.value)} /></div>
                            <div><div className="field-label">Name</div><input className="fw-input" value={a.name} onChange={(e) => updateListItem("assets", i, "name", e.target.value)} /></div>
                            <div>
                              <div className="field-label">Type</div>
                              <select className="fw-input fw-select" value={a.type} onChange={(e) => updateListItem("assets", i, "type", e.target.value)}>
                                {["yield", "equity", "real_estate", "commodity", "crypto", "collectible", "other"].map((t) => <option key={t} value={t}>{t}</option>)}
                              </select>
                            </div>
                          </div>
                          <div className="config-row-3">
                            <div><div className="field-label">Purchase Value</div><input className="fw-input" type="number" value={a.purchase_value} onChange={(e) => updateListItem("assets", i, "purchase_value", +e.target.value)} /></div>
                            <div><div className="field-label">Current Value</div><input className="fw-input" type="number" value={a.current_value} onChange={(e) => updateListItem("assets", i, "current_value", +e.target.value)} /></div>
                            <div><div className="field-label">Currency</div><input className="fw-input" value={a.currency} onChange={(e) => updateListItem("assets", i, "currency", e.target.value)} /></div>
                          </div>
                          <div className="config-row-3">
                            <div><div className="field-label">Liquidity Tier (1-6)</div><input className="fw-input" type="number" min="1" max="6" value={a.liquidity_tier} onChange={(e) => updateListItem("assets", i, "liquidity_tier", +e.target.value)} /></div>
                            <div><div className="field-label">Yield Rate</div><input className="fw-input" type="number" step="0.01" value={a.yield_rate} onChange={(e) => updateListItem("assets", i, "yield_rate", +e.target.value)} /></div>
                            <div><div className="field-label">Sale Penalty</div><input className="fw-input" type="number" step="0.01" value={a.sale_penalty} onChange={(e) => updateListItem("assets", i, "sale_penalty", +e.target.value)} /></div>
                          </div>
                          <button className="fw-btn fw-btn-danger" style={{ position: "absolute", top: 8, right: 8, padding: "2px 8px", fontSize: 9 }} onClick={() => removeListItem("assets", i)}>✕</button>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* LIABILITIES */}
                  {configSection === "liabilities" && (
                    <div>
                      <div className="config-header">
                        <span className="stat-label">Liabilities</span>
                        <button className="fw-btn" onClick={() => addListItem("liabilities", { name: "", type: "loan", original_balance: 0, remaining_balance: 0, currency: "USD", due_date: "2028-01-01", interest_rate: 0, penalty_rate: 0 })}>+ ADD</button>
                      </div>
                      {config.liabilities.map((l, i) => (
                        <div key={l._key || i} className="config-item">
                          <div className="config-row-3">
                            <div><div className="field-label">Name</div><input className="fw-input" value={l.name} onChange={(e) => updateListItem("liabilities", i, "name", e.target.value)} /></div>
                            <div>
                              <div className="field-label">Type</div>
                              <select className="fw-input fw-select" value={l.type} onChange={(e) => updateListItem("liabilities", i, "type", e.target.value)}>
                                {["loan", "mortgage", "credit_card", "student_loan", "other"].map((t) => <option key={t} value={t}>{t}</option>)}
                              </select>
                            </div>
                            <div><div className="field-label">Currency</div><input className="fw-input" value={l.currency} onChange={(e) => updateListItem("liabilities", i, "currency", e.target.value)} /></div>
                          </div>
                          <div className="config-row-3">
                            <div><div className="field-label">Original Balance</div><input className="fw-input" type="number" value={l.original_balance} onChange={(e) => updateListItem("liabilities", i, "original_balance", +e.target.value)} /></div>
                            <div><div className="field-label">Remaining</div><input className="fw-input" type="number" value={l.remaining_balance} onChange={(e) => updateListItem("liabilities", i, "remaining_balance", +e.target.value)} /></div>
                            <div><div className="field-label">Due Date</div><input className="fw-input" type="date" value={l.due_date} onChange={(e) => updateListItem("liabilities", i, "due_date", e.target.value)} /></div>
                          </div>
                          <div className="config-row">
                            <div><div className="field-label">Interest Rate</div><input className="fw-input" type="number" step="0.01" value={l.interest_rate} onChange={(e) => updateListItem("liabilities", i, "interest_rate", +e.target.value)} /></div>
                            <div><div className="field-label">Penalty Rate</div><input className="fw-input" type="number" step="0.01" value={l.penalty_rate} onChange={(e) => updateListItem("liabilities", i, "penalty_rate", +e.target.value)} /></div>
                          </div>
                          <button className="fw-btn fw-btn-danger" style={{ position: "absolute", top: 8, right: 8, padding: "2px 8px", fontSize: 9 }} onClick={() => removeListItem("liabilities", i)}>✕</button>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* EXCHANGE RATES */}
                  {configSection === "rates" && (
                    <div>
                      <div className="config-header">
                        <span className="stat-label">Exchange Rates</span>
                        <button className="fw-btn" onClick={() => addListItem("exchange_rates", { date: startDate, from: "USD", to: "", rate: 1 })}>+ ADD</button>
                      </div>
                      {config.exchange_rates.map((r, i) => (
                        <div key={r._key || i} className="config-item">
                          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr 1fr", gap: 8 }}>
                            <div><div className="field-label">Date</div><input className="fw-input" type="date" value={r.date} onChange={(e) => updateListItem("exchange_rates", i, "date", e.target.value)} /></div>
                            <div><div className="field-label">From</div><input className="fw-input" value={r.from} onChange={(e) => updateListItem("exchange_rates", i, "from", e.target.value)} /></div>
                            <div><div className="field-label">To</div><input className="fw-input" value={r.to} onChange={(e) => updateListItem("exchange_rates", i, "to", e.target.value)} /></div>
                            <div><div className="field-label">Rate</div><input className="fw-input" type="number" step="0.0001" value={r.rate} onChange={(e) => updateListItem("exchange_rates", i, "rate", +e.target.value)} /></div>
                          </div>
                          <button className="fw-btn fw-btn-danger" style={{ position: "absolute", top: 8, right: 8, padding: "2px 8px", fontSize: 9 }} onClick={() => removeListItem("exchange_rates", i)}>✕</button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* ── TAB: OVERVIEW ── */}
          {activeTab === "overview" && (<>

            {/* ── RESULTS ── show only after simulation has run */}
            {!sim && !loading && (
              <div className="card fade-up" style={{ padding: "60px 40px", textAlign: "center", marginBottom: 20 }}>
                <div style={{ fontSize: 40, marginBottom: 16 }}>◈</div>
                <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 22, color: "var(--text)", marginBottom: 8 }}>Configure Your Financial Profile</div>
                <div style={{ fontSize: 12, color: "var(--textMid)", fontFamily: "'DM Mono', monospace", maxWidth: 520, margin: "0 auto 24px", lineHeight: 1.7, letterSpacing: "0.02em" }}>
                  Set your initial balances, income sources, expenses, assets, liabilities, and exchange rates above.<br />
                  Then click <span style={{ color: "var(--gold)", fontWeight: 700 }}>▶ RUN SIMULATION</span> to compute a high-fidelity financial projection.
                </div>
                <div style={{ display: "flex", justifyContent: "center", gap: 32, flexWrap: "wrap" }}>
                  {[
                    { icon: "💰", label: "Multi-Currency Balances", desc: "USD, EUR, GBP & more" },
                    { icon: "📈", label: "Income & Expenses", desc: "Recurring cashflow modeling" },
                    { icon: "🏦", label: "Assets & Liabilities", desc: "Portfolio + debt tracking" },
                    { icon: "🎲", label: "Monte Carlo Projection", desc: "Stochastic trajectory branches" },
                    { icon: "📊", label: "Credit & Risk Scores", desc: "CSt+1 evolution & SRI" },
                    { icon: "🔄", label: "Exchange Rates", desc: "Daily FX volatility" },
                  ].map((f, i) => (
                    <div key={i} style={{ width: 150, textAlign: "center" }}>
                      <div style={{ fontSize: 24, marginBottom: 6 }}>{f.icon}</div>
                      <div style={{ fontSize: 10, color: "var(--gold)", fontFamily: "'DM Mono', monospace", fontWeight: 600, letterSpacing: "0.06em", marginBottom: 2 }}>{f.label}</div>
                      <div style={{ fontSize: 9, color: "var(--textDim)", fontFamily: "'DM Mono', monospace" }}>{f.desc}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {loading && !sim && (
              <div className="card fade-up" style={{ padding: "60px 40px", textAlign: "center", marginBottom: 20 }}>
                <div style={{ color: "#d4a24c", fontFamily: "'DM Mono', monospace", fontSize: 14, letterSpacing: "0.1em", animation: "pulse 1.2s ease-in-out infinite", marginBottom: 12 }}>
                  RUNNING SIMULATION...
                </div>
                <div style={{ fontSize: 11, color: "#4a4a5a", fontFamily: "'DM Mono', monospace" }}>Computing {simDays}-day trajectory with 10 Monte Carlo branches · seed #{seed}</div>
              </div>
            )}

            {sim && (<>
              {/* HERO ROW */}
              <div key={`hero-${animKey}`} className="fade-up fade-up-1" style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr 1fr", gap: 16, marginBottom: 20 }}>

                {/* Balance Card */}
                <div className="card" style={{ gridColumn: "span 2", padding: 28 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 20 }}>
                    <div>
                      <div className="stat-label" style={{ marginBottom: 6 }}>Projected Balance (Expected)</div>
                      <div className={`stat-value count-anim`} style={{ fontSize: 36, color: "var(--text)", lineHeight: 1 }}>
                        {fmt(finalBalance)}
                        <span style={{ fontSize: 14, color: "var(--textMid)", marginLeft: 6, fontWeight: 400 }}>USD</span>
                      </div>
                    </div>
                    <div className={`vibe-badge vibe-${sim.vibe}`}>
                      <span>{petEmoji[sim.vibe]}</span>
                      {sim.vibe}
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: 20, marginBottom: 16, paddingBottom: 16, borderBottom: "1px solid var(--border)" }}>
                    <div>
                      <div className="stat-label" style={{ marginBottom: 4 }}>P5 Pessimistic</div>
                      <div style={{ fontFamily: "'DM Mono', monospace", fontSize: 14, color: collapsePct > 0.3 ? "#e05a5a" : "var(--textMid)" }}>{fmt(p5)}</div>
                    </div>
                    <div>
                      <div className="stat-label" style={{ marginBottom: 4 }}>P95 Optimistic</div>
                      <div style={{ fontFamily: "'DM Mono', monospace", fontSize: 14, color: "var(--green)" }}>{fmt(p95)}</div>
                    </div>
                    <div>
                      <div className="stat-label" style={{ marginBottom: 4 }}>Horizon</div>
                      <div style={{ fontFamily: "'DM Mono', monospace", fontSize: 14, color: "var(--textMid)" }}>{simDays}d</div>
                    </div>
                    <div>
                      <div className="stat-label" style={{ marginBottom: 4 }}>Seed</div>
                      <div style={{ fontFamily: "'DM Mono', monospace", fontSize: 14, color: "var(--gold)" }}>#{seed}</div>
                    </div>
                  </div>
                  <Sparkline data={chartData} width={380} height={48} color={finalBalance > 10000 ? "#4ecb7f" : "#d4a24c"} />
                </div>

                {/* Credit Score */}
                <div className="card" style={{ padding: 24, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 12 }}>
                  <div className="stat-label">Credit Score</div>
                  <RingGauge value={sim.credit} max={850} size={92}
                    color={sim.credit > 720 ? "#4ecb7f" : sim.credit > 600 ? "#d4a24c" : "#e05a5a"}
                    label={fmtScore(sim.credit)} sublabel="/ 850" />
                  <div style={{ fontSize: 11, fontFamily: "'DM Mono', monospace", color: sim.credit > 720 ? "#4ecb7f" : "#d4a24c", letterSpacing: "0.06em" }}>
                    {sim.credit > 720 ? "EXCELLENT" : sim.credit > 650 ? "GOOD" : "FAIR"}
                  </div>
                </div>

                {/* Resilience */}
                <div className="card" style={{ padding: 24, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 12 }}>
                  <div className="stat-label">Shock Resilience</div>
                  <RingGauge value={sim.resilience} max={100} size={92}
                    color={sim.resilience > 70 ? "#4ecb7f" : sim.resilience > 40 ? "#d4a24c" : "#e05a5a"}
                    label={fmtScore(sim.resilience)} sublabel="SRI" />
                  <div style={{ fontSize: 11, fontFamily: "'DM Mono', monospace", color: "var(--textDim)", letterSpacing: "0.06em" }}>
                    {sim.shocks.length} SHOCKS DETECTED
                  </div>
                </div>
              </div>

              {/* METRICS ROW */}
              <div key={`metrics-${animKey}`} className="fade-up fade-up-2" style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 16, marginBottom: 20 }}>
                {[
                  { label: "Net Asset Value", value: fmt(sim.nav), sub: "Portfolio NAV", color: "var(--gold)", trend: "+8.2%" },
                  { label: "Liquidity Ratio", value: fmtPct(sim.liquidRatio), sub: "Liquid / Total Assets", color: "#5a9ae0", trend: "IMMEDIATE+SAME-DAY" },
                  { label: "Collapse Probability", value: fmtPct(collapsePct), sub: `Monte Carlo × ${numBranches}`, color: collapsePct > 0.2 ? "#e05a5a" : "#4ecb7f", trend: `${collapseCount} / ${numBranches} branches` },
                  { label: "Simulation Days", value: simDays.toString(), sub: "Daily granularity", color: "var(--textMid)", trend: `${sim.shocks.length} shock events` },
                ].map((m, i) => (
                  <div key={i} className="card" style={{ padding: 20 }}>
                    <div className="stat-label" style={{ marginBottom: 8 }}>{m.label}</div>
                    <div className="stat-value" style={{ fontSize: 22, color: m.color, marginBottom: 6 }}>{m.value}</div>
                    <div style={{ fontSize: 10, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.06em" }}>{m.sub}</div>
                    <div style={{ marginTop: 6, fontSize: 10, color: "var(--textMid)", fontFamily: "'DM Mono', monospace" }}>{m.trend}</div>
                  </div>
                ))}
              </div>

              {/* MONTE CARLO + CONTROLS */}
              <div key={`mc-${animKey}`} className="fade-up fade-up-3" style={{ display: "grid", gridTemplateColumns: "1fr 320px", gap: 16, marginBottom: 20 }}>

                {/* Fan Chart */}
                <div className="card" style={{ padding: 28 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 }}>
                    <div>
                      <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 16, color: "var(--text)", marginBottom: 4 }}>Monte Carlo Projection</div>
                      <div className="stat-label">{numBranches} stochastic trajectories · Seed-deterministic</div>
                    </div>
                    <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                      <div style={{ width: 20, height: 2, background: "var(--gold)", borderRadius: 1 }} />
                      <span style={{ fontSize: 10, color: "var(--textDim)", fontFamily: "'DM Mono', monospace" }}>EXPECTED</span>
                      <div style={{ width: 20, height: 1, background: "var(--border2)", borderRadius: 1, marginLeft: 8 }} />
                      <span style={{ fontSize: 10, color: "var(--textDim)", fontFamily: "'DM Mono', monospace" }}>BRANCHES</span>
                    </div>
                  </div>
                  <div style={{ overflow: "hidden" }}>
                    <FanChart branches={sim.branches} main={chartData} width={520} height={160} />
                  </div>
                  <div style={{ display: "flex", justifyContent: "space-between", marginTop: 12 }}>
                    <span style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: "var(--textDim)" }}>Day 0</span>
                    <span style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: "var(--textDim)" }}>Day {simDays}</span>
                  </div>
                </div>

                {/* Controls */}
                <div className="card" style={{ padding: 24, display: "flex", flexDirection: "column", gap: 20 }}>
                  <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 16, color: "var(--text)" }}>Simulation Parameters</div>

                  <div>
                    <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 10 }}>
                      <div className="stat-label">Simulation Horizon</div>
                      <span style={{ fontFamily: "'DM Mono', monospace", fontSize: 12, color: "var(--gold)" }}>{simDays} days</span>
                    </div>
                    <input type="range" min={30} max={730} step={30} value={simDays} onChange={e => setSimDays(+e.target.value)} />
                    <div style={{ display: "flex", justifyContent: "space-between", marginTop: 4 }}>
                      <span style={{ fontSize: 9, color: "var(--textDim)", fontFamily: "'DM Mono', monospace" }}>1 MO</span>
                      <span style={{ fontSize: 9, color: "var(--textDim)", fontFamily: "'DM Mono', monospace" }}>2 YR</span>
                    </div>
                  </div>

                  <div>
                    <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 10 }}>
                      <div className="stat-label">Deterministic Seed</div>
                      <span style={{ fontFamily: "'DM Mono', monospace", fontSize: 12, color: "var(--gold)" }}>#{seed}</span>
                    </div>
                    <input type="range" min={1} max={999} step={1} value={seed} onChange={e => setSeed(+e.target.value)} />
                    <div style={{ display: "flex", justifyContent: "space-between", marginTop: 4 }}>
                      <span style={{ fontSize: 9, color: "var(--textDim)", fontFamily: "'DM Mono', monospace" }}>SEED 1</span>
                      <span style={{ fontSize: 9, color: "var(--textDim)", fontFamily: "'DM Mono', monospace" }}>SEED 999</span>
                    </div>
                  </div>

                  <div style={{ borderTop: "1px solid var(--border)", paddingTop: 16 }}>
                    <div className="stat-label" style={{ marginBottom: 12 }}>Financial Health Breakdown</div>
                    {[
                      { label: "Balance Health", pct: Math.min(1, (finalBalance / 15000)), color: "var(--gold)" },
                      { label: "Liquidity", pct: sim.liquidRatio, color: "#5a9ae0" },
                      { label: "Resilience", pct: sim.resilience / 100, color: "#4ecb7f" },
                    ].map((bar, i) => (
                      <div key={i} style={{ marginBottom: 10 }}>
                        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
                          <span style={{ fontSize: 10, color: "var(--textMid)", fontFamily: "'DM Mono', monospace" }}>{bar.label}</span>
                          <span style={{ fontSize: 10, color: bar.color, fontFamily: "'DM Mono', monospace" }}>{fmtPct(bar.pct)}</span>
                        </div>
                        <div className="progress-bar">
                          <div className="progress-fill" style={{ width: `${bar.pct * 100}%`, background: bar.color }} />
                        </div>
                      </div>
                    ))}
                  </div>

                  <div style={{ marginTop: 4 }}>
                    <button className="fw-btn fw-btn-primary" style={{ width: "100%" }} onClick={runSimulation} disabled={loading}>
                      {loading ? "COMPUTING..." : "▶ RUN SIMULATION"}
                    </button>
                  </div>

                  {loading && (
                    <div style={{ textAlign: "center", fontSize: 11, fontFamily: "'DM Mono', monospace", color: "var(--gold)", letterSpacing: "0.1em", animation: "pulse 1s ease-in-out infinite" }}>
                      COMPUTING...
                    </div>
                  )}
                </div>
              </div>

              {/* BOTTOM GRID */}
              <div key={`bottom-${animKey}`} className="fade-up fade-up-4" style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 16 }}>

                {/* Shock History */}
                <div className="card" style={{ padding: 24 }}>
                  <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 15, color: "var(--text)", marginBottom: 4 }}>Financial Shocks</div>
                  <div className="stat-label" style={{ marginBottom: 16 }}>Detected anomalies · {sim.shocks.length} events</div>
                  {sim.shocks.length === 0 ? (
                    <div style={{ color: "var(--green)", fontSize: 12, fontFamily: "'DM Mono', monospace", padding: "16px 0" }}>✓ No shocks detected</div>
                  ) : (
                    <div className="scrollbar-hide" style={{ maxHeight: 180, overflowY: "auto", display: "flex", flexDirection: "column", gap: 8 }}>
                      {sim.shocks.map((s, i) => (
                        <div key={i} style={{ display: "flex", alignItems: "center", gap: 10, padding: "8px 12px", background: "rgba(224,90,90,0.05)", border: "1px solid rgba(224,90,90,0.1)", borderRadius: 8 }}>
                          <div className="shock-dot" />
                          <div style={{ flex: 1 }}>
                            <div style={{ fontSize: 11, fontFamily: "'DM Mono', monospace", color: "var(--text)" }}>Day {s.day}</div>
                            <div style={{ fontSize: 10, color: "#e05a5a", fontFamily: "'DM Mono', monospace" }}>{s.type ? s.type.replace(/_/g, " ") : fmt(s.amount)}</div>
                          </div>
                          <div style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: "#e05a5a" }}>{fmt(s.amount)}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Asset Liquidity Tiers */}
                <div className="card" style={{ padding: 24 }}>
                  <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 15, color: "var(--text)", marginBottom: 4 }}>Liquidity Tiers</div>
                  <div className="stat-label" style={{ marginBottom: 16 }}>Asset classification · {result?.asset_details?.length || 0} assets</div>
                  {(() => {
                    const tierNames = { 1: "IMMEDIATE (Cash)", 2: "SAME-DAY (Savings)", 3: "SHORT-TERM (Bonds)", 4: "MEDIUM-TERM (Stocks)", 5: "LONG-TERM (RE)", 6: "LOCKED (Retirement)" };
                    const tierColors = { 1: "#4ecb7f", 2: "#5a9ae0", 3: "#d4a24c", 4: "#a07aec", 5: "#ec7a7a", 6: "#4a4a5a" };
                    const tierDays = { 1: "0d", 2: "1d", 3: "7d", 4: "30d", 5: "90d", 6: "365d" };
                    const assets = result?.asset_details || [];
                    const totalVal = assets.reduce((s, a) => s + a.current_value, 0) || 1;
                    const tierMap = {};
                    assets.forEach((a) => { tierMap[a.liquidity_tier] = (tierMap[a.liquidity_tier] || 0) + a.current_value; });
                    const tiers = Object.keys(tierNames).map((k) => ({ label: tierNames[k], pct: (tierMap[k] || 0) / totalVal, color: tierColors[k], days: tierDays[k] }));
                    return tiers.map((t, i) => (
                      <div key={i} style={{ marginBottom: 9 }}>
                        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4, alignItems: "center" }}>
                          <span style={{ fontSize: 10, color: "var(--textMid)", fontFamily: "'DM Mono', monospace" }}>{t.label}</span>
                          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                            <span style={{ fontSize: 9, color: "var(--textDim)", fontFamily: "'DM Mono', monospace" }}>{t.days}</span>
                            <span style={{ fontSize: 10, color: t.color, fontFamily: "'DM Mono', monospace" }}>{fmtPct(t.pct)}</span>
                          </div>
                        </div>
                        <div className="progress-bar">
                          <div className="progress-fill" style={{ width: `${t.pct * 100}%`, background: t.color }} />
                        </div>
                      </div>
                    ));
                  })()}
                </div>

                {/* Tax & Credit Summary */}
                <div className="card" style={{ padding: 24 }}>
                  <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 15, color: "var(--text)", marginBottom: 4 }}>Tax & Credit</div>
                  <div className="stat-label" style={{ marginBottom: 16 }}>Subsystem summaries</div>

                  <div style={{ background: "var(--surface2)", border: "1px solid var(--border)", borderRadius: 10, padding: 14, marginBottom: 12 }}>
                    <div className="stat-label" style={{ marginBottom: 8 }}>US Federal Tax Brackets (2026)</div>
                    {[
                      { range: "$0 – $11.6k", rate: "10%", active: finalBalance < 11600 },
                      { range: "$11.6k – $47.1k", rate: "12%", active: finalBalance >= 11600 && finalBalance < 47150 },
                      { range: "$47.1k – $100.5k", rate: "22%", active: finalBalance >= 47150 && finalBalance < 100525 },
                      { range: "$100.5k+", rate: "24%+", active: finalBalance >= 100525 },
                    ].map((b, i) => (
                      <div key={i} style={{ display: "flex", justifyContent: "space-between", padding: "4px 0", borderBottom: i < 3 ? "1px solid var(--border)" : "none" }}>
                        <span style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: b.active ? "var(--gold)" : "var(--textDim)" }}>{b.range}</span>
                        <span style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: b.active ? "var(--gold)" : "var(--textDim)", fontWeight: b.active ? 700 : 400 }}>{b.rate}</span>
                      </div>
                    ))}
                  </div>

                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
                    <div style={{ background: "var(--surface2)", border: "1px solid var(--border)", borderRadius: 8, padding: 10 }}>
                      <div className="stat-label" style={{ marginBottom: 4 }}>Cap Gains (ST)</div>
                      <div style={{ fontFamily: "'DM Mono', monospace", fontSize: 16, color: "#e05a5a" }}>22%</div>
                    </div>
                    <div style={{ background: "var(--surface2)", border: "1px solid var(--border)", borderRadius: 8, padding: 10 }}>
                      <div className="stat-label" style={{ marginBottom: 4 }}>Cap Gains (LT)</div>
                      <div style={{ fontFamily: "'DM Mono', monospace", fontSize: 16, color: "#4ecb7f" }}>15%</div>
                    </div>
                  </div>
                </div>
              </div>

              {/* OUTPUT PACKET PREVIEW */}
              <div key={`out-${animKey}`} className="fade-up fade-up-5" style={{ marginTop: 16 }}>
                <div className="card" style={{ padding: 24 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
                    <div>
                      <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 15, color: "var(--text)", marginBottom: 4 }}>Output Packet</div>
                      <div className="stat-label">Simulation engine output · JSON-ready</div>
                    </div>
                    <div className="currency-tag">v1.0 · DATAFEST'26</div>
                  </div>
                  <div className="scrollbar-hide" style={{ overflowX: "auto" }}>
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(7, 1fr)", gap: 12, minWidth: 900 }}>
                      {[
                        { key: "balance_expected", val: fmt(finalBalance), section: "finality" },
                        { key: "balance_p5", val: fmt(p5), section: "finality" },
                        { key: "balance_p95", val: fmt(p95), section: "finality" },
                        { key: "collapse_prob", val: fmtPct(collapsePct), section: "risk" },
                        { key: "financial_vibe", val: sim.vibe, section: "health" },
                        { key: "pet_state", val: result?.output?.health?.pet_state || "Content", section: "health" },
                        { key: "credit_score", val: fmtScore(sim.credit), section: "scores" },
                        { key: "resilience_score", val: fmtScore(sim.resilience), section: "scores" },
                        { key: "nav", val: fmt(sim.nav), section: "assets" },
                        { key: "liquidity_ratio", val: fmtPct(sim.liquidRatio), section: "assets" },
                        { key: "sim_days", val: simDays.toString(), section: "metadata" },
                        { key: "branches", val: numBranches.toString(), section: "metadata" },
                        { key: "seed", val: `#${seed}`, section: "metadata" },
                        { key: "sim_id", val: `${result?.simulation_id || "—"}`, section: "metadata" },
                      ].map((f, i) => (
                        <div key={i} style={{ background: "var(--surface2)", border: "1px solid var(--border)", borderRadius: 8, padding: "10px 12px" }}>
                          <div style={{ fontSize: 8, fontFamily: "'DM Mono', monospace", color: "var(--gold)", letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 4, opacity: 0.7 }}>{f.section}</div>
                          <div style={{ fontSize: 9, fontFamily: "'DM Mono', monospace", color: "var(--textDim)", letterSpacing: "0.06em", marginBottom: 4 }}>{f.key}</div>
                          <div style={{ fontSize: 13, fontFamily: "'DM Mono', monospace", color: "var(--text)", fontWeight: 500 }}>{f.val}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>

            </>)}

          </>)}
          {/* ── END TAB: OVERVIEW ── */}

          {/* ── TAB: SCENARIO BUILDER ── */}
          {activeTab === "scenarios" && (
            <div className="fade-up">
              <div className="card" style={{ padding: 28, marginBottom: 20 }}>
                <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 20, color: "var(--text)", marginBottom: 4 }}>Scenario Builder</div>
                <div className="stat-label" style={{ marginBottom: 20 }}>Compare "what-if" branches against your baseline trajectory</div>

                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr auto", gap: 16, alignItems: "end", marginBottom: 24 }}>
                  <div>
                    <div className="field-label">Branch Day</div>
                    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                      <input type="range" min={1} max={simDays} value={branchDay} onChange={e => setBranchDay(+e.target.value)} style={{ flex: 1 }} />
                      <span style={{ fontFamily: "'DM Mono', monospace", fontSize: 12, color: "var(--gold)", minWidth: 50 }}>Day {branchDay}</span>
                    </div>
                  </div>
                  <div>
                    <div className="field-label">Modification</div>
                    <select className="fw-input fw-select" value={branchMod} onChange={e => { setBranchMod(e.target.value); setBranchTarget(""); }}>
                      <option value="remove_expense">Remove an Expense</option>
                      <option value="remove_income">Remove an Income</option>
                      <option value="double_income">Double All Income</option>
                      <option value="halve_expenses">Halve All Expenses</option>
                      <option value="no_assets">Remove All Assets</option>
                    </select>
                  </div>
                  <div>
                    {(branchMod === "remove_expense" || branchMod === "remove_income") && (
                      <>
                        <div className="field-label">{branchMod === "remove_expense" ? "Expense" : "Income"} to Remove</div>
                        <select className="fw-input fw-select" value={branchTarget} onChange={e => setBranchTarget(e.target.value)}>
                          <option value="">-- Select --</option>
                          {(branchMod === "remove_expense" ? config.expenses : config.income).map((item, i) => (
                            <option key={i} value={item.id}>{item.id} ({fmt(item.amount)}/cycle)</option>
                          ))}
                        </select>
                      </>
                    )}
                  </div>
                  <button className="fw-btn fw-btn-primary" style={{ padding: "10px 28px" }} onClick={runBranch} disabled={branchLoading}>
                    {branchLoading ? "COMPUTING..." : "⚡ COMPARE"}
                  </button>
                </div>

                {!branchResult && !branchLoading && (
                  <div style={{ textAlign: "center", padding: "40px 0", color: "var(--textDim)", fontFamily: "'DM Mono', monospace", fontSize: 12 }}>
                    Select a modification and click COMPARE to see how your finances diverge
                  </div>
                )}

                {branchLoading && (
                  <div style={{ textAlign: "center", padding: "40px 0" }}>
                    <div style={{ color: "var(--gold)", fontFamily: "'DM Mono', monospace", fontSize: 13, letterSpacing: "0.1em", animation: "pulse 1.2s ease-in-out infinite" }}>
                      RUNNING BRANCH COMPARISON...
                    </div>
                    <div style={{ fontSize: 10, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", marginTop: 6 }}>Computing baseline + branch trajectories</div>
                  </div>
                )}
              </div>

              {branchResult && (
                <>
                  {/* Delta Summary Cards */}
                  <div className="fade-up" style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr 1fr", gap: 16, marginBottom: 20 }}>
                    <div className="card" style={{ padding: 20 }}>
                      <div className="stat-label" style={{ marginBottom: 8 }}>Baseline Final</div>
                      <div className="stat-value" style={{ fontSize: 22, color: "var(--gold)" }}>{fmt(branchResult.base.final_balance)}</div>
                      <div style={{ fontSize: 10, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", marginTop: 4 }}>Vibe: {branchResult.base.vibe}</div>
                    </div>
                    <div className="card" style={{ padding: 20 }}>
                      <div className="stat-label" style={{ marginBottom: 8 }}>Branch Final</div>
                      <div className="stat-value" style={{ fontSize: 22, color: "#5a9ae0" }}>{fmt(branchResult.branch.final_balance)}</div>
                      <div style={{ fontSize: 10, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", marginTop: 4 }}>Vibe: {branchResult.branch.vibe}</div>
                    </div>
                    <div className="card" style={{ padding: 20 }}>
                      <div className="stat-label" style={{ marginBottom: 8 }}>Balance Delta</div>
                      <div className="stat-value" style={{ fontSize: 22, color: branchResult.delta >= 0 ? "var(--green)" : "var(--red)" }}>
                        {branchResult.delta >= 0 ? "+" : ""}{fmt(branchResult.delta)}
                      </div>
                      <div style={{ fontSize: 10, color: branchResult.delta >= 0 ? "var(--green)" : "var(--red)", fontFamily: "'DM Mono', monospace", marginTop: 4 }}>
                        {branchResult.delta_pct >= 0 ? "+" : ""}{branchResult.delta_pct.toFixed(1)}%
                      </div>
                    </div>
                    <div className="card" style={{ padding: 20 }}>
                      <div className="stat-label" style={{ marginBottom: 8 }}>Credit Score Delta</div>
                      <div className="stat-value" style={{ fontSize: 22, color: branchResult.branch.credit_score >= branchResult.base.credit_score ? "var(--green)" : "var(--red)" }}>
                        {branchResult.branch.credit_score >= branchResult.base.credit_score ? "+" : ""}
                        {(branchResult.branch.credit_score - branchResult.base.credit_score).toFixed(0)}
                      </div>
                      <div style={{ fontSize: 10, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", marginTop: 4 }}>
                        {Math.round(branchResult.base.credit_score)} → {Math.round(branchResult.branch.credit_score)}
                      </div>
                    </div>
                  </div>

                  {/* Dual-line comparison chart */}
                  <div className="card fade-up" style={{ padding: 28, marginBottom: 20 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 }}>
                      <div>
                        <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 16, color: "var(--text)", marginBottom: 4 }}>Trajectory Comparison</div>
                        <div className="stat-label">Baseline vs. Branch over {simDays} days · branch at day {branchDay}</div>
                      </div>
                      <div style={{ display: "flex", gap: 16, alignItems: "center" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                          <div style={{ width: 20, height: 2, background: "var(--gold)" }} />
                          <span style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: "var(--textDim)" }}>BASELINE</span>
                        </div>
                        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                          <div style={{ width: 20, height: 2, background: "#5a9ae0" }} />
                          <span style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: "var(--textDim)" }}>BRANCH</span>
                        </div>
                      </div>
                    </div>
                    {(() => {
                      const base = branchResult.base.balances || [];
                      const br = branchResult.branch.balances || [];
                      const all = [...base, ...br];
                      const min = Math.min(...all); const max = Math.max(...all); const range = max - min || 1;
                      const w = 700, h = 180;
                      const toPath = (arr) => {
                        const s = arr.filter((_, i) => i % Math.max(1, Math.floor(arr.length / 120)) === 0);
                        return s.map((v, i) => {
                          const x = (i / (s.length - 1)) * w;
                          const y = h - ((v - min) / range) * (h - 16) - 8;
                          return `${x},${y}`;
                        }).join(" ");
                      };
                      const branchX = (branchDay / simDays) * w;
                      return (
                        <svg width={w} height={h} style={{ overflow: "visible" }}>
                          <line x1={branchX} y1={0} x2={branchX} y2={h} stroke="var(--border2)" strokeWidth="1" strokeDasharray="4 4" />
                          <text x={branchX + 4} y={12} fill="var(--textDim)" fontSize="9" fontFamily="'DM Mono', monospace">Day {branchDay}</text>
                          <polyline points={toPath(base)} fill="none" stroke="var(--gold)" strokeWidth="2" strokeLinecap="round" />
                          <polyline points={toPath(br)} fill="none" stroke="#5a9ae0" strokeWidth="2" strokeLinecap="round" />
                        </svg>
                      );
                    })()}
                    <div style={{ display: "flex", justifyContent: "space-between", marginTop: 8 }}>
                      <span style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: "var(--textDim)" }}>Day 0</span>
                      <span style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: "var(--textDim)" }}>Day {simDays}</span>
                    </div>
                  </div>

                  {/* Credit score comparison */}
                  <div className="card fade-up" style={{ padding: 28 }}>
                    <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 16, color: "var(--text)", marginBottom: 4 }}>Credit Score Evolution</div>
                    <div className="stat-label" style={{ marginBottom: 20 }}>Baseline vs. Branch credit trajectory</div>
                    {(() => {
                      const baseCr = branchResult.base.credit_history || [];
                      const brCr = branchResult.branch.credit_history || [];
                      const all = [...baseCr, ...brCr];
                      if (all.length === 0) return <div style={{ color: "var(--textDim)", fontFamily: "'DM Mono', monospace", fontSize: 11 }}>No credit data available</div>;
                      const min = Math.min(...all); const max = Math.max(...all); const range = max - min || 1;
                      const w = 700, h = 120;
                      const toPath = (arr) => {
                        const s = arr.filter((_, i) => i % Math.max(1, Math.floor(arr.length / 120)) === 0);
                        return s.map((v, i) => `${(i / (s.length - 1)) * w},${h - ((v - min) / range) * (h - 16) - 8}`).join(" ");
                      };
                      return (
                        <svg width={w} height={h} style={{ overflow: "visible" }}>
                          <polyline points={toPath(baseCr)} fill="none" stroke="var(--gold)" strokeWidth="1.5" strokeLinecap="round" />
                          <polyline points={toPath(brCr)} fill="none" stroke="#5a9ae0" strokeWidth="1.5" strokeLinecap="round" />
                        </svg>
                      );
                    })()}
                  </div>
                </>
              )}
            </div>
          )}
          {/* ── END TAB: SCENARIO BUILDER ── */}

          {/* ── TAB: SHOCK TIMELINE ── */}
          {activeTab === "shocks" && (
            <div className="fade-up">
              {!sim ? (
                <div className="card" style={{ padding: "60px 40px", textAlign: "center" }}>
                  <div style={{ fontSize: 32, marginBottom: 12 }}>⚡</div>
                  <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 18, color: "var(--text)", marginBottom: 8 }}>Run a Simulation First</div>
                  <div style={{ fontSize: 11, color: "var(--textDim)", fontFamily: "'DM Mono', monospace" }}>Shock data requires a completed simulation run</div>
                </div>
              ) : (
                <>
                  {/* Recovery Metrics Summary */}
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr 1fr", gap: 16, marginBottom: 20 }}>
                    {[
                      { label: "Recovery Slope", value: result?.recovery_metrics?.recovery_slope?.toFixed(4) || "N/A", sub: "Avg daily balance change post-shock", color: "var(--gold)", icon: "📈" },
                      { label: "Avg Recovery Time", value: result?.recovery_metrics?.average_recovery_time ? `${result.recovery_metrics.average_recovery_time.toFixed(0)}d` : "N/A", sub: "Days to recover from shock", color: "#5a9ae0", icon: "⏱" },
                      { label: "Shock Clustering", value: result?.recovery_metrics?.shock_clustering_density?.toFixed(4) || "N/A", sub: "Shocks per 90-day window", color: "#a07aec", icon: "🎯" },
                      { label: "Resilience Score", value: result?.recovery_metrics?.resilience_score?.toFixed(2) || "N/A", sub: "Composite recovery ability", color: "var(--green)", icon: "🛡" },
                    ].map((m, i) => (
                      <div key={i} className="card" style={{ padding: 20 }}>
                        <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 10 }}>
                          <span style={{ fontSize: 18 }}>{m.icon}</span>
                          <div className="stat-label">{m.label}</div>
                        </div>
                        <div className="stat-value" style={{ fontSize: 24, color: m.color, marginBottom: 4 }}>{m.value}</div>
                        <div style={{ fontSize: 9, color: "var(--textDim)", fontFamily: "'DM Mono', monospace" }}>{m.sub}</div>
                      </div>
                    ))}
                  </div>

                  {/* Shock Timeline Visualization */}
                  <div className="card" style={{ padding: 28, marginBottom: 20 }}>
                    <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 18, color: "var(--text)", marginBottom: 4 }}>Shock Event Timeline</div>
                    <div className="stat-label" style={{ marginBottom: 20 }}>{sim.shocks.length} detected anomalies over {simDays} days</div>

                    {sim.shocks.length === 0 ? (
                      <div style={{ textAlign: "center", padding: "40px 0" }}>
                        <div style={{ fontSize: 32, marginBottom: 8 }}>✨</div>
                        <div style={{ color: "var(--green)", fontFamily: "'DM Mono', monospace", fontSize: 13, fontWeight: 600 }}>No Shocks Detected</div>
                        <div style={{ color: "var(--textDim)", fontFamily: "'DM Mono', monospace", fontSize: 11, marginTop: 4 }}>Your financial trajectory remained stable throughout the simulation</div>
                      </div>
                    ) : (
                      <>
                        {/* Timeline bar */}
                        <div style={{ position: "relative", height: 60, marginBottom: 32, background: "var(--surface2)", borderRadius: 8, border: "1px solid var(--border)" }}>
                          {/* Day markers */}
                          {[0, 0.25, 0.5, 0.75, 1].map((pct, i) => (
                            <div key={i} style={{ position: "absolute", left: `${pct * 100}%`, top: 0, height: "100%", borderLeft: "1px solid var(--border)", zIndex: 1 }}>
                              <span style={{ position: "absolute", bottom: -16, left: -10, fontSize: 8, fontFamily: "'DM Mono', monospace", color: "var(--textDim)" }}>
                                D{Math.round(pct * simDays)}
                              </span>
                            </div>
                          ))}
                          {/* Shock markers */}
                          {sim.shocks.map((s, i) => {
                            const leftPct = (s.day / simDays) * 100;
                            const magnitude = Math.abs(s.amount || 0);
                            const size = Math.max(8, Math.min(24, magnitude / 100));
                            return (
                              <div key={i} style={{ position: "absolute", left: `${leftPct}%`, top: "50%", transform: "translate(-50%, -50%)", zIndex: 10 }}
                                title={`Day ${s.day}: ${s.type || "shock"} (${fmt(magnitude)})`}>
                                <div style={{ width: size, height: size, borderRadius: "50%", background: "rgba(224,90,90,0.8)", border: "2px solid #e05a5a", cursor: "pointer", transition: "transform 0.15s", boxShadow: "0 0 12px rgba(224,90,90,0.3)" }} />
                              </div>
                            );
                          })}
                        </div>

                        {/* Shock detail cards */}
                        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginTop: 8 }}>
                          {sim.shocks.map((s, i) => {
                            const shockData = (result?.shocks || [])[i] || {};
                            return (
                              <div key={i} style={{ background: "var(--surface2)", border: "1px solid rgba(224,90,90,0.15)", borderRadius: 10, padding: 16, display: "flex", gap: 14, alignItems: "flex-start" }}>
                                <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 4, minWidth: 50 }}>
                                  <div className="shock-dot" style={{ width: 10, height: 10 }} />
                                  <div style={{ fontFamily: "'DM Mono', monospace", fontSize: 16, fontWeight: 700, color: "var(--text)" }}>D{s.day}</div>
                                </div>
                                <div style={{ flex: 1 }}>
                                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
                                    <span style={{ fontSize: 12, fontFamily: "'DM Mono', monospace", fontWeight: 600, color: "#e05a5a", textTransform: "uppercase", letterSpacing: "0.06em" }}>
                                      {(s.type || "unknown").replace(/_/g, " ")}
                                    </span>
                                    <span style={{ fontSize: 14, fontFamily: "'DM Mono', monospace", fontWeight: 700, color: "#e05a5a" }}>
                                      {fmt(Math.abs(s.amount || shockData.magnitude || 0))}
                                    </span>
                                  </div>
                                  <div style={{ display: "flex", gap: 16 }}>
                                    <div>
                                      <div style={{ fontSize: 8, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.1em", textTransform: "uppercase" }}>MAGNITUDE</div>
                                      <div style={{ fontSize: 11, color: "var(--textMid)", fontFamily: "'DM Mono', monospace" }}>{(shockData.magnitude || Math.abs(s.amount) || 0).toFixed(2)}</div>
                                    </div>
                                    <div>
                                      <div style={{ fontSize: 8, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.1em", textTransform: "uppercase" }}>RECOVERY</div>
                                      <div style={{ fontSize: 11, color: shockData.recovery_days ? "var(--green)" : "var(--textDim)", fontFamily: "'DM Mono', monospace" }}>
                                        {shockData.recovery_days != null ? `${shockData.recovery_days}d` : "N/A"}
                                      </div>
                                    </div>
                                    <div>
                                      <div style={{ fontSize: 8, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.1em", textTransform: "uppercase" }}>DAY</div>
                                      <div style={{ fontSize: 11, color: "var(--textMid)", fontFamily: "'DM Mono', monospace" }}>{s.day} / {simDays}</div>
                                    </div>
                                  </div>
                                  {shockData.recovery_days != null && (
                                    <div style={{ marginTop: 8 }}>
                                      <div className="progress-bar" style={{ height: 3 }}>
                                        <div className="progress-fill" style={{ width: `${Math.min(100, (1 - shockData.recovery_days / simDays) * 100)}%`, background: "var(--green)" }} />
                                      </div>
                                    </div>
                                  )}
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </>
                    )}
                  </div>

                  {/* Balance trajectory with shock markers */}
                  {sim.shocks.length > 0 && (
                    <div className="card" style={{ padding: 28 }}>
                      <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 16, color: "var(--text)", marginBottom: 4 }}>Balance Trajectory with Shock Markers</div>
                      <div className="stat-label" style={{ marginBottom: 16 }}>Red lines indicate shock events</div>
                      {(() => {
                        const bals = sim.balances;
                        const min = Math.min(...bals); const max = Math.max(...bals); const range = max - min || 1;
                        const w = 800, h = 160;
                        const s = bals.filter((_, i) => i % Math.max(1, Math.floor(bals.length / 200)) === 0);
                        const pts = s.map((v, i) => `${(i / (s.length - 1)) * w},${h - ((v - min) / range) * (h - 16) - 8}`).join(" ");
                        return (
                          <svg width={w} height={h} style={{ overflow: "visible" }}>
                            <polyline points={pts} fill="none" stroke="var(--gold)" strokeWidth="1.5" strokeLinecap="round" />
                            {sim.shocks.map((shock, i) => {
                              const x = (shock.day / simDays) * w;
                              return <line key={i} x1={x} y1={0} x2={x} y2={h} stroke="rgba(224,90,90,0.6)" strokeWidth="1" strokeDasharray="3 3" />;
                            })}
                          </svg>
                        );
                      })()}
                    </div>
                  )}
                </>
              )}
            </div>
          )}
          {/* ── END TAB: SHOCK TIMELINE ── */}

          {/* ── TAB: PORTFOLIO DETAIL ── */}
          {activeTab === "portfolio" && (
            <div className="fade-up">
              {!sim ? (
                <div className="card" style={{ padding: "60px 40px", textAlign: "center" }}>
                  <div style={{ fontSize: 32, marginBottom: 12 }}>📊</div>
                  <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 18, color: "var(--text)", marginBottom: 8 }}>Run a Simulation First</div>
                  <div style={{ fontSize: 11, color: "var(--textDim)", fontFamily: "'DM Mono', monospace" }}>Asset portfolio data requires a completed simulation run</div>
                </div>
              ) : (
                <>
                  {/* Portfolio Summary Row */}
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr 1fr", gap: 16, marginBottom: 20 }}>
                    <div className="card" style={{ padding: 20 }}>
                      <div className="stat-label" style={{ marginBottom: 8 }}>Net Asset Value</div>
                      <div className="stat-value" style={{ fontSize: 26, color: "var(--gold)" }}>{fmt(sim.nav)}</div>
                      <div style={{ fontSize: 10, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", marginTop: 4 }}>Total portfolio value</div>
                    </div>
                    <div className="card" style={{ padding: 20 }}>
                      <div className="stat-label" style={{ marginBottom: 8 }}>Liquidity Ratio</div>
                      <div className="stat-value" style={{ fontSize: 26, color: "#5a9ae0" }}>{fmtPct(sim.liquidRatio)}</div>
                      <div style={{ fontSize: 10, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", marginTop: 4 }}>Liquid / Total assets</div>
                    </div>
                    <div className="card" style={{ padding: 20 }}>
                      <div className="stat-label" style={{ marginBottom: 8 }}>Total Assets</div>
                      <div className="stat-value" style={{ fontSize: 26, color: "var(--text)" }}>{result?.asset_details?.length || 0}</div>
                      <div style={{ fontSize: 10, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", marginTop: 4 }}>Tracked instruments</div>
                    </div>
                    <div className="card" style={{ padding: 20 }}>
                      <div className="stat-label" style={{ marginBottom: 8 }}>Total Unrealized P&L</div>
                      {(() => {
                        const totalUG = (result?.asset_details || []).reduce((s, a) => s + (a.unrealized_gains || 0), 0);
                        return (
                          <>
                            <div className="stat-value" style={{ fontSize: 26, color: totalUG >= 0 ? "var(--green)" : "var(--red)" }}>
                              {totalUG >= 0 ? "+" : ""}{fmt(totalUG)}
                            </div>
                            <div style={{ fontSize: 10, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", marginTop: 4 }}>Unrealized gains/losses</div>
                          </>
                        );
                      })()}
                    </div>
                  </div>

                  {/* Liquidity Tier Breakdown */}
                  <div className="card" style={{ padding: 24, marginBottom: 20 }}>
                    <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 16, color: "var(--text)", marginBottom: 4 }}>Liquidity Tier Distribution</div>
                    <div className="stat-label" style={{ marginBottom: 16 }}>Asset classification by liquidity speed</div>
                    {(() => {
                      const tierNames = { 1: "Immediate", 2: "Same-Day", 3: "Short-Term", 4: "Medium-Term", 5: "Long-Term", 6: "Locked" };
                      const tierColors = { 1: "#4ecb7f", 2: "#5a9ae0", 3: "#d4a24c", 4: "#a07aec", 5: "#ec7a7a", 6: "#6b6b7e" };
                      const assets = result?.asset_details || [];
                      const totalVal = assets.reduce((s, a) => s + a.current_value, 0) || 1;
                      const tierMap = {};
                      assets.forEach(a => { tierMap[a.liquidity_tier] = (tierMap[a.liquidity_tier] || 0) + a.current_value; });
                      return (
                        <>
                          <div style={{ display: "flex", height: 24, borderRadius: 6, overflow: "hidden", marginBottom: 12 }}>
                            {Object.keys(tierNames).map(k => {
                              const pct = ((tierMap[k] || 0) / totalVal) * 100;
                              return pct > 0 ? <div key={k} style={{ width: `${pct}%`, background: tierColors[k], transition: "width 0.5s" }} title={`${tierNames[k]}: ${fmtPct(pct / 100)}`} /> : null;
                            })}
                          </div>
                          <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
                            {Object.keys(tierNames).map(k => (
                              <div key={k} style={{ display: "flex", alignItems: "center", gap: 6 }}>
                                <div style={{ width: 8, height: 8, borderRadius: 2, background: tierColors[k] }} />
                                <span style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: "var(--textMid)" }}>{tierNames[k]}</span>
                                <span style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: "var(--textDim)" }}>{fmtPct((tierMap[k] || 0) / totalVal)}</span>
                              </div>
                            ))}
                          </div>
                        </>
                      );
                    })()}
                  </div>

                  {/* Per-Asset Cards */}
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16, marginBottom: 20 }}>
                    {(result?.asset_details || []).map((asset, i) => {
                      const gainPct = asset.purchase_value > 0 ? ((asset.current_value - asset.purchase_value) / asset.purchase_value) : 0;
                      const tierNames = { 1: "Immediate", 2: "Same-Day", 3: "Short-Term", 4: "Medium-Term", 5: "Long-Term", 6: "Locked" };
                      const tierColors = { 1: "#4ecb7f", 2: "#5a9ae0", 3: "#d4a24c", 4: "#a07aec", 5: "#ec7a7a", 6: "#6b6b7e" };
                      const typeIcons = { yield: "💰", equity: "📈", real_estate: "🏠", commodity: "🥇", crypto: "₿", collectible: "🎨", other: "📦", cash: "💵", volatile: "⚡" };
                      return (
                        <div key={i} className="card" style={{ padding: 20 }}>
                          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 14 }}>
                            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                              <div style={{ fontSize: 24 }}>{typeIcons[asset.type] || "📦"}</div>
                              <div>
                                <div style={{ fontSize: 14, fontWeight: 600, color: "var(--text)" }}>{asset.name || asset.id}</div>
                                <div style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: "var(--textDim)", textTransform: "uppercase", letterSpacing: "0.06em" }}>{asset.type} · {asset.currency}</div>
                              </div>
                            </div>
                            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                              <div style={{ width: 8, height: 8, borderRadius: 2, background: tierColors[asset.liquidity_tier] || "var(--textDim)" }} />
                              <span style={{ fontSize: 9, fontFamily: "'DM Mono', monospace", color: tierColors[asset.liquidity_tier] || "var(--textDim)" }}>
                                {tierNames[asset.liquidity_tier] || "?"}
                              </span>
                              {asset.is_locked && <span style={{ fontSize: 9, padding: "1px 6px", background: "rgba(107,107,126,0.15)", border: "1px solid rgba(107,107,126,0.3)", borderRadius: 4, color: "#6b6b7e", fontFamily: "'DM Mono', monospace" }}>🔒 LOCKED</span>}
                            </div>
                          </div>

                          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 12, marginBottom: 12 }}>
                            <div>
                              <div style={{ fontSize: 8, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.1em", textTransform: "uppercase", marginBottom: 2 }}>Current Value</div>
                              <div style={{ fontSize: 18, fontFamily: "'DM Mono', monospace", fontWeight: 600, color: "var(--text)" }}>{fmt(asset.current_value)}</div>
                            </div>
                            <div>
                              <div style={{ fontSize: 8, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.1em", textTransform: "uppercase", marginBottom: 2 }}>Purchase Value</div>
                              <div style={{ fontSize: 14, fontFamily: "'DM Mono', monospace", color: "var(--textMid)" }}>{fmt(asset.purchase_value)}</div>
                            </div>
                            <div>
                              <div style={{ fontSize: 8, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.1em", textTransform: "uppercase", marginBottom: 2 }}>Gain / Loss</div>
                              <div style={{ fontSize: 14, fontFamily: "'DM Mono', monospace", fontWeight: 600, color: gainPct >= 0 ? "var(--green)" : "var(--red)" }}>
                                {gainPct >= 0 ? "+" : ""}{(gainPct * 100).toFixed(1)}%
                              </div>
                            </div>
                          </div>

                          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr 1fr", gap: 8, padding: "10px 0", borderTop: "1px solid var(--border)" }}>
                            <div>
                              <div style={{ fontSize: 8, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.08em" }}>UNREALIZED</div>
                              <div style={{ fontSize: 12, fontFamily: "'DM Mono', monospace", color: (asset.unrealized_gains || 0) >= 0 ? "var(--green)" : "var(--red)" }}>
                                {(asset.unrealized_gains || 0) >= 0 ? "+" : ""}{fmt(asset.unrealized_gains || 0)}
                              </div>
                            </div>
                            <div>
                              <div style={{ fontSize: 8, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.08em" }}>REALIZED</div>
                              <div style={{ fontSize: 12, fontFamily: "'DM Mono', monospace", color: (asset.realized_gains || 0) >= 0 ? "var(--green)" : "var(--red)" }}>
                                {(asset.realized_gains || 0) >= 0 ? "+" : ""}{fmt(asset.realized_gains || 0)}
                              </div>
                            </div>
                            <div>
                              <div style={{ fontSize: 8, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.08em" }}>YIELD</div>
                              <div style={{ fontSize: 12, fontFamily: "'DM Mono', monospace", color: "var(--gold)" }}>{(asset.yield_rate * 100).toFixed(1)}%</div>
                            </div>
                            <div>
                              <div style={{ fontSize: 8, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.08em" }}>VOLATILITY</div>
                              <div style={{ fontSize: 12, fontFamily: "'DM Mono', monospace", color: "var(--textMid)" }}>{(asset.volatility * 100).toFixed(1)}%</div>
                            </div>
                          </div>

                          {(asset.lock_expiry || asset.sale_penalty > 0) && (
                            <div style={{ display: "flex", gap: 12, marginTop: 8, paddingTop: 8, borderTop: "1px solid var(--border)" }}>
                              {asset.lock_expiry && (
                                <div style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: "var(--textDim)" }}>
                                  🔒 Lock expires: <span style={{ color: "var(--textMid)" }}>{asset.lock_expiry}</span>
                                </div>
                              )}
                              {asset.sale_penalty > 0 && (
                                <div style={{ fontSize: 10, fontFamily: "'DM Mono', monospace", color: "var(--textDim)" }}>
                                  ⚠ Sale penalty: <span style={{ color: "#e05a5a" }}>{(asset.sale_penalty * 100).toFixed(1)}%</span>
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>

                  {/* Liabilities Section */}
                  {(result?.liability_details || []).length > 0 && (
                    <div className="card" style={{ padding: 24 }}>
                      <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 16, color: "var(--text)", marginBottom: 4 }}>Liabilities</div>
                      <div className="stat-label" style={{ marginBottom: 16 }}>Outstanding debts & obligations</div>
                      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
                        {(result?.liability_details || []).map((liab, i) => (
                          <div key={i} style={{ background: "var(--surface2)", border: "1px solid rgba(224,90,90,0.1)", borderRadius: 10, padding: 16 }}>
                            <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 10 }}>
                              <div style={{ fontSize: 13, fontWeight: 600, color: "var(--text)" }}>{liab.name}</div>
                              <span style={{ fontSize: 9, padding: "2px 8px", background: "rgba(224,90,90,0.08)", border: "1px solid rgba(224,90,90,0.15)", borderRadius: 4, color: "#e05a5a", fontFamily: "'DM Mono', monospace", textTransform: "uppercase" }}>{liab.type}</span>
                            </div>
                            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 8 }}>
                              <div>
                                <div style={{ fontSize: 8, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.08em" }}>REMAINING</div>
                                <div style={{ fontSize: 14, fontFamily: "'DM Mono', monospace", fontWeight: 600, color: "#e05a5a" }}>{fmt(liab.remaining_balance)}</div>
                              </div>
                              <div>
                                <div style={{ fontSize: 8, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.08em" }}>INTEREST</div>
                                <div style={{ fontSize: 14, fontFamily: "'DM Mono', monospace", color: "var(--textMid)" }}>{(liab.interest_rate * 100).toFixed(1)}%</div>
                              </div>
                              <div>
                                <div style={{ fontSize: 8, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", letterSpacing: "0.08em" }}>DUE</div>
                                <div style={{ fontSize: 11, fontFamily: "'DM Mono', monospace", color: "var(--textMid)" }}>{liab.due_date}</div>
                              </div>
                            </div>
                            <div style={{ marginTop: 8 }}>
                              <div className="progress-bar" style={{ height: 3 }}>
                                <div className="progress-fill" style={{ width: `${Math.max(0, (1 - liab.remaining_balance / (liab.original_balance || 1))) * 100}%`, background: "var(--green)" }} />
                              </div>
                              <div style={{ fontSize: 8, color: "var(--textDim)", fontFamily: "'DM Mono', monospace", marginTop: 2, textAlign: "right" }}>
                                {((1 - liab.remaining_balance / (liab.original_balance || 1)) * 100).toFixed(0)}% paid
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              )}
            </div>
          )}
          {/* ── END TAB: PORTFOLIO DETAIL ── */}

          {/* FOOTER */}
          <div className="fade-up fade-up-6" style={{ marginTop: 40, paddingTop: 24, borderTop: "1px solid var(--border)", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div style={{ display: "flex", gap: 24, alignItems: "center" }}>
              <div style={{ fontFamily: "'DM Serif Display', serif", fontSize: 13, color: "var(--textDim)" }}>MERC</div>
              <div style={{ fontSize: 10, color: "var(--textDim)", fontFamily: "'DM Mono', monospace" }}>High-Fidelity Financial Simulation Engine · v1.0</div>
            </div>
            <div style={{ display: "flex", gap: 16 }}>
              {["Currency Engine", "Portfolio Engine", "Credit Engine", "Tax Engine", "Memory System"].map((e, i) => (
                <div key={i} style={{ display: "flex", alignItems: "center", gap: 4 }}>
                  <div style={{ width: 5, height: 5, borderRadius: "50%", background: "#4ecb7f" }} />
                  <span style={{ fontSize: 9, fontFamily: "'DM Mono', monospace", color: "var(--textDim)", letterSpacing: "0.06em" }}>{e}</span>
                </div>
              ))}
            </div>
          </div>

        </div>
      </div>
    </>
  );
}
