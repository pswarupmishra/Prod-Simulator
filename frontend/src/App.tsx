import { FormEvent, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  BarChart3,
  Database,
  Factory,
  FileUp,
  Gauge,
  Menu,
  Play,
  Plus,
  Radio,
  RefreshCw,
  Settings2,
  Trash2,
  X,
} from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, ForecastRun, KPI, SourceType } from "./api";

type View = "overview" | "kpis" | "data" | "models" | "runs";
const nav: { id: View; label: string; icon: typeof Gauge }[] = [
  { id: "overview", label: "Command centre", icon: Gauge },
  { id: "kpis", label: "KPI catalogue", icon: Activity },
  { id: "data", label: "Data sources", icon: Database },
  { id: "models", label: "Forecast studio", icon: Settings2 },
  { id: "runs", label: "Simulation runs", icon: BarChart3 },
];

function App() {
  const [view, setView] = useState<View>("overview");
  const [open, setOpen] = useState(false);
  const summary = useQuery({ queryKey: ["summary"], queryFn: api.summary });
  return (
    <div className="shell">
      <aside className={open ? "sidebar open" : "sidebar"}>
        <div className="brand">
          <div className="brand-mark">
            <Factory size={24} />
          </div>
          <div>
            <b>PROD</b>
            <span>SIMULATOR</span>
          </div>
          <button className="mobile-close" onClick={() => setOpen(false)}>
            <X />
          </button>
        </div>
        <div className="workspace">
          <span>
            {summary.data?.demo_mode
              ? "INTERACTIVE DEMO"
              : "ACADEMIC WORKSPACE"}
          </span>
          <strong>{summary.data?.workspace ?? "Planning Lab"}</strong>
        </div>
        <nav>
          {nav.map((item) => (
            <button
              className={view === item.id ? "active" : ""}
              onClick={() => {
                setView(item.id);
                setOpen(false);
              }}
              key={item.id}
            >
              <item.icon size={19} />
              {item.label}
            </button>
          ))}
        </nav>
        <div className="license">
          <span>RESEARCH EDITION</span>
          <p>
            TimesFM 3.0
            <br />
            Non-commercial use
          </p>
        </div>
      </aside>
      <main>
        <header>
          <button className="menu" onClick={() => setOpen(true)}>
            <Menu />
          </button>
          <div>
            <span>PRODUCTION INTELLIGENCE</span>
            <h1>{nav.find((n) => n.id === view)?.label}</h1>
          </div>
          <div className="status">
            <i />
            System ready
          </div>
        </header>
        <div className="content">
          {view === "overview" && <Overview onNavigate={setView} />}{" "}
          {view === "kpis" && <Kpis />}
          {view === "data" && <DataSources />} {view === "models" && <Models />}{" "}
          {view === "runs" && <Runs />}
        </div>
      </main>
    </div>
  );
}

function Overview({ onNavigate }: { onNavigate: (v: View) => void }) {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["summary"], queryFn: api.summary });
  const { data: runs = [] } = useQuery({
    queryKey: ["runs"],
    queryFn: api.runs,
  });
  const clear = useMutation({
    mutationFn: api.clearDemo,
    onSuccess: () => qc.invalidateQueries(),
  });
  const load = useMutation({
    mutationFn: api.loadDemo,
    onSuccess: () => qc.invalidateQueries(),
  });
  function clearAll() {
    if (
      window.confirm(
        "Clear every KPI, observation, configuration and run in this demo workspace?",
      )
    )
      clear.mutate();
  }
  const latest = runs.find((r) => r.status === "complete");
  return (
    <>
      <section className="hero">
        <div>
          <span className="eyebrow">PLAN · SIMULATE · OPTIMISE</span>
          <h2>
            Make production decisions
            <br />
            <em>with foresight.</em>
          </h2>
          <p>
            Connect operational KPIs, test future assumptions and compare
            driver-informed production forecasts with an unbiased baseline.
          </p>
          <div className="hero-actions">
            <button className="primary" onClick={() => onNavigate("models")}>
              <Play size={17} />
              Build a simulation
            </button>
            {data?.demo_mode && (
              <>
                <button
                  className="hero-secondary danger"
                  onClick={clearAll}
                  disabled={clear.isPending}
                >
                  <Trash2 size={15} />
                  Clear all data
                </button>
                <button
                  className="hero-secondary"
                  onClick={() => load.mutate()}
                  disabled={load.isPending || Boolean(data.kpis)}
                >
                  <RefreshCw size={15} />{" "}
                  {load.isPending ? "Running TimesFM…" : "Load demo data"}
                </button>
              </>
            )}
          </div>
          {(clear.error || load.error) && (
            <p className="hero-error">{(clear.error || load.error)?.message}</p>
          )}
        </div>
        <div className="hero-grid" />
      </section>
      <div className="metrics">
        <Metric
          label="Configured KPIs"
          value={data?.kpis ?? 0}
          suffix="signals"
        />
        <Metric
          label="Historical observations"
          value={data?.data_points ?? 0}
          suffix="data points"
        />
        <Metric
          label="Forecast models"
          value={data?.forecast_configs ?? 0}
          suffix="configurations"
        />
      </div>
      <section className="panel">
        <div className="panel-head">
          <div>
            <span>LATEST OUTPUT</span>
            <h3>Production outlook</h3>
          </div>
          <button className="text-button" onClick={() => onNavigate("runs")}>
            View all runs →
          </button>
        </div>
        {latest ? (
          <RunChart run={latest} />
        ) : (
          <Empty
            title="No simulation yet"
            text="Configure KPIs and build your first target-versus-drivers model."
          />
        )}
      </section>
    </>
  );
}

function Metric({
  label,
  value,
  suffix,
}: {
  label: string;
  value: number;
  suffix: string;
}) {
  return (
    <div className="metric">
      <span>{label}</span>
      <strong>{value.toLocaleString()}</strong>
      <small>{suffix}</small>
    </div>
  );
}

function Kpis() {
  const qc = useQueryClient();
  const { data: kpis = [] } = useQuery({
    queryKey: ["kpis"],
    queryFn: api.kpis,
  });
  const { data: sparklines = {} } = useQuery({
    queryKey: ["sparklines"],
    queryFn: api.sparklines,
  });
  const [show, setShow] = useState(false);
  const create = useMutation({
    mutationFn: api.createKpi,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["kpis"] });
      qc.invalidateQueries({ queryKey: ["summary"] });
      setShow(false);
    },
  });
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    create.mutate({
      name: String(f.get("name")),
      code: String(f.get("code")),
      unit: String(f.get("unit")),
      description: String(f.get("description")),
      frequency: String(f.get("frequency")),
      source_type: String(f.get("source_type")) as SourceType,
      source_config: {},
    });
  }
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <span>MASTER DATA</span>
          <h3>KPI catalogue</h3>
          <p>
            Define every measurable signal once, then reuse it across models.
          </p>
        </div>
        <button className="primary" onClick={() => setShow(!show)}>
          <Plus size={17} />
          New KPI
        </button>
      </div>
      {show && (
        <form className="form-grid inset" onSubmit={submit}>
          <label>
            Name
            <input name="name" required placeholder="Production output" />
          </label>
          <label>
            Code
            <input
              name="code"
              required
              pattern="[a-z][a-z0-9_]*"
              placeholder="production_output"
            />
          </label>
          <label>
            Unit
            <input name="unit" placeholder="tonnes" />
          </label>
          <label>
            Frequency
            <select name="frequency">
              <option>daily</option>
              <option>weekly</option>
              <option>monthly</option>
              <option>hourly</option>
            </select>
          </label>
          <label>
            Default source
            <select name="source_type">
              <option>manual</option>
              <option>csv</option>
              <option>api</option>
            </select>
          </label>
          <label className="wide">
            Description
            <input name="description" placeholder="Finished steel production" />
          </label>
          <div className="wide actions">
            <button
              className="secondary"
              type="button"
              onClick={() => setShow(false)}
            >
              Cancel
            </button>
            <button className="primary" disabled={create.isPending}>
              Create KPI
            </button>
          </div>
          {create.error && <p className="error wide">{create.error.message}</p>}
        </form>
      )}
      <div className="table">
        <div className="tr kpi-row heading">
          <span>KPI</span>
          <span>Recent trend</span>
          <span>Code</span>
          <span>Frequency</span>
          <span>Source</span>
          <span>Unit</span>
        </div>
        {kpis.map((k) => (
          <div className="tr kpi-row" key={k.id}>
            <span>
              <b>{k.name}</b>
              <small>{k.description || "No description"}</small>
            </span>
            <Sparkline data={sparklines[k.id] || []} />
            <code>{k.code}</code>
            <span>{k.frequency}</span>
            <span className={`pill ${k.source_type}`}>{k.source_type}</span>
            <span>{k.unit || "—"}</span>
          </div>
        ))}
      </div>
      {!kpis.length && (
        <Empty
          title="No KPIs defined"
          text="Create the target and driver metrics for your production model."
        />
      )}
    </section>
  );
}

function DataSources() {
  const qc = useQueryClient();
  const { data: kpis = [] } = useQuery({
    queryKey: ["kpis"],
    queryFn: api.kpis,
  });
  const [kpi, setKpi] = useState("");
  const [mode, setMode] = useState<SourceType>("manual");
  const [message, setMessage] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setMessage("");
    const f = new FormData(e.currentTarget);
    try {
      if (!kpi) throw new Error("Select a KPI");
      if (mode === "manual")
        await api.manual(kpi, [
          {
            observed_at: new Date(String(f.get("date"))).toISOString(),
            value: Number(f.get("value")),
          },
        ]);
      if (mode === "csv") {
        const body = new FormData();
        body.set("file", f.get("file")!);
        body.set("date_column", String(f.get("date_column")));
        body.set("value_column", String(f.get("value_column")));
        await api.csv(kpi, body);
      }
      if (mode === "api")
        await api.pullApi(kpi, {
          url: f.get("url"),
          records_path: f.get("records_path"),
          date_path: f.get("api_date"),
          value_path: f.get("api_value"),
          headers: {},
        });
      setMessage("Data ingested successfully.");
      qc.invalidateQueries({ queryKey: ["summary"] });
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Import failed");
    }
  }
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <span>INGESTION HUB</span>
          <h3>Connect KPI data</h3>
          <p>Load actuals and future plan values from controlled sources.</p>
        </div>
      </div>
      <div className="source-layout">
        <div className="source-tabs">
          {(["manual", "csv", "api"] as SourceType[]).map((m) => (
            <button
              className={mode === m ? "active" : ""}
              onClick={() => setMode(m)}
              key={m}
            >
              {m === "manual" ? <Plus /> : m === "csv" ? <FileUp /> : <Radio />}
              <b>
                {m === "api"
                  ? "API connector"
                  : m === "csv"
                    ? "CSV upload"
                    : "Manual entry"}
              </b>
              <span>
                {m === "manual"
                  ? "Add one observation"
                  : m === "csv"
                    ? "Import a time series"
                    : "Fetch HTTPS JSON"}
              </span>
            </button>
          ))}
        </div>
        <form className="source-form" onSubmit={submit}>
          <label>
            KPI
            <select
              value={kpi}
              onChange={(e) => setKpi(e.target.value)}
              required
            >
              <option value="">Select KPI…</option>
              {kpis.map((k) => (
                <option value={k.id} key={k.id}>
                  {k.name} ({k.unit || "no unit"})
                </option>
              ))}
            </select>
          </label>
          {mode === "manual" && (
            <>
              <label>
                Date & time
                <input name="date" type="datetime-local" required />
              </label>
              <label>
                Value
                <input name="value" type="number" step="any" required />
              </label>
            </>
          )}
          {mode === "csv" && (
            <>
              <label>
                CSV file
                <input name="file" type="file" accept=".csv" required />
              </label>
              <div className="two">
                <label>
                  Date column
                  <input name="date_column" defaultValue="date" />
                </label>
                <label>
                  Value column
                  <input name="value_column" defaultValue="value" />
                </label>
              </div>
            </>
          )}
          {mode === "api" && (
            <>
              <label>
                HTTPS endpoint
                <input
                  name="url"
                  type="url"
                  placeholder="https://api.example.edu/data"
                  required
                />
              </label>
              <label>
                Records path
                <input
                  name="records_path"
                  placeholder="data.results (optional)"
                />
              </label>
              <div className="two">
                <label>
                  Date path
                  <input name="api_date" defaultValue="date" />
                </label>
                <label>
                  Value path
                  <input name="api_value" defaultValue="value" />
                </label>
              </div>
            </>
          )}
          <button className="primary" type="submit">
            {mode === "api" ? "Fetch now" : "Import data"}
          </button>
          {message && (
            <p className={message.includes("success") ? "success" : "error"}>
              {message}
            </p>
          )}
        </form>
      </div>
    </section>
  );
}

function Models() {
  type PlanMode = "forecast" | "manual" | "random";
  const qc = useQueryClient();
  const { data: kpis = [] } = useQuery({
    queryKey: ["kpis"],
    queryFn: api.kpis,
  });
  const { data: configs = [] } = useQuery({
    queryKey: ["configs"],
    queryFn: api.configs,
  });
  const { data: summary } = useQuery({
    queryKey: ["summary"],
    queryFn: api.summary,
  });
  const [target, setTarget] = useState("");
  const [drivers, setDrivers] = useState<string[]>([]);
  const [horizon, setHorizon] = useState(30);
  const [modes, setModes] = useState<Record<string, PlanMode>>({});
  const [manualValues, setManualValues] = useState<Record<string, string>>({});
  const [prepared, setPrepared] = useState<
    Record<string, { mode: string; values: number[] }>
  >({});
  const [preparing, setPreparing] = useState(false);
  const [planError, setPlanError] = useState("");
  const create = useMutation({
    mutationFn: api.createConfig,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["configs"] }),
  });
  const run = useMutation({
    mutationFn: api.run,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["runs"] }),
  });
  function toggleDriver(id: string, checked: boolean) {
    setDrivers((current) =>
      checked ? [...current, id] : current.filter((item) => item !== id),
    );
    setPrepared((current) => {
      const next = { ...current };
      delete next[id];
      return next;
    });
  }
  function setMode(id: string, mode: PlanMode) {
    setModes((current) => ({ ...current, [id]: mode }));
    setPrepared((current) => {
      const next = { ...current };
      delete next[id];
      return next;
    });
  }
  async function preparePlans(forceRandom = false) {
    setPlanError("");
    setPreparing(true);
    try {
      if (!target || !drivers.length)
        throw new Error("Choose X and at least one Y variable first.");
      const results = await Promise.all(
        drivers.map(async (id) => {
          const mode: PlanMode = forceRandom
            ? "random"
            : modes[id] || "forecast";
          const values =
            mode === "manual"
              ? (manualValues[id] || "")
                  .split(/[\s,;]+/)
                  .filter(Boolean)
                  .map(Number)
              : undefined;
          if (values?.some((value) => !Number.isFinite(value)))
            throw new Error(
              `${kpis.find((k) => k.id === id)?.name}: enter numbers separated by commas or new lines.`,
            );
          if (mode === "manual" && values?.length !== horizon)
            throw new Error(
              `${kpis.find((k) => k.id === id)?.name}: enter exactly ${horizon} future values.`,
            );
          const result = await api.futurePlan(id, {
            target_kpi_id: target,
            horizon,
            mode,
            values,
          });
          return [id, { mode: result.mode, values: result.values }] as const;
        }),
      );
      setPrepared(Object.fromEntries(results));
      if (forceRandom)
        setModes((current) => ({
          ...current,
          ...Object.fromEntries(drivers.map((id) => [id, "random"])),
        }));
      qc.invalidateQueries({ queryKey: ["sparklines"] });
      qc.invalidateQueries({ queryKey: ["summary"] });
    } catch (err) {
      setPlanError(
        err instanceof Error ? err.message : "Could not prepare Y forecasts",
      );
    } finally {
      setPreparing(false);
    }
  }
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    create.mutate({
      name: f.get("name"),
      target_kpi_id: target,
      driver_kpi_ids: drivers,
      horizon,
      positive_target: Boolean(f.get("positive")),
    });
  }
  const allReady =
    drivers.length > 0 &&
    drivers.every((id) => prepared[id]?.values.length === horizon);
  return (
    <>
      <section className="panel">
        <div className="panel-head">
          <div>
            <span>MODEL DESIGNER</span>
            <h3>Define X and Y</h3>
            <p>
              Select a target X, then prepare each Y variable using TimesFM or
              your own planning assumptions.
            </p>
          </div>
        </div>
        <form className="model-form" onSubmit={submit}>
          <div className="xy">
            <div className="target-box">
              <span>TARGET · X</span>
              <select
                value={target}
                onChange={(e) => {
                  setTarget(e.target.value);
                  setDrivers((d) => d.filter((id) => id !== e.target.value));
                  setPrepared({});
                }}
                required
              >
                <option value="">Choose target KPI…</option>
                {kpis.map((k) => (
                  <option value={k.id} key={k.id}>
                    {k.name}
                  </option>
                ))}
              </select>
              <small>The outcome TimesFM will forecast</small>
            </div>
            <div className="arrow">←</div>
            <div className="driver-box">
              <span>DRIVERS · Y</span>
              <div className="checks">
                {kpis
                  .filter((k) => k.id !== target)
                  .map((k) => (
                    <label key={k.id}>
                      <input
                        type="checkbox"
                        checked={drivers.includes(k.id)}
                        onChange={(e) => toggleDriver(k.id, e.target.checked)}
                      />
                      {k.name}
                    </label>
                  ))}
              </div>
              <small>Known historical and future input signals</small>
            </div>
          </div>
          {drivers.length > 0 && (
            <div className="plan-builder">
              <div className="plan-head">
                <div>
                  <span>Y FORECAST INPUTS</span>
                  <h4>Prepare the forecasting period</h4>
                  <p>Choose an individual forecast method for every driver.</p>
                </div>
                {summary?.demo_mode && (
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => preparePlans(true)}
                    disabled={preparing}
                  >
                    <RefreshCw size={15} />
                    Randomly populate all Y
                  </button>
                )}
              </div>
              {drivers.map((id) => {
                const kpi = kpis.find((item) => item.id === id);
                const mode = modes[id] || "forecast";
                const result = prepared[id];
                return (
                  <div className="plan-row" key={id}>
                    <div className="plan-kpi">
                      <b>{kpi?.name}</b>
                      <span>
                        {kpi?.unit || "value"} · {horizon} periods
                      </span>
                    </div>
                    <label>
                      Planning method
                      <select
                        value={mode}
                        onChange={(e) =>
                          setMode(id, e.target.value as PlanMode)
                        }
                      >
                        <option value="forecast">
                          TimesFM individual forecast
                        </option>
                        <option value="manual">Manual forecast</option>
                        {summary?.demo_mode && (
                          <option value="random">Random demo values</option>
                        )}
                      </select>
                    </label>
                    {mode === "manual" && (
                      <label className="manual-series">
                        Future values
                        <textarea
                          value={manualValues[id] || ""}
                          onChange={(e) => {
                            setManualValues((current) => ({
                              ...current,
                              [id]: e.target.value,
                            }));
                            setPrepared((current) => {
                              const next = { ...current };
                              delete next[id];
                              return next;
                            });
                          }}
                          placeholder={`Enter ${horizon} values, separated by commas or new lines`}
                        />
                      </label>
                    )}
                    <div className={result ? "plan-ready ready" : "plan-ready"}>
                      {result ? (
                        <>
                          <b>{result.values.length} values ready</b>
                          <span>
                            {result.mode === "forecast"
                              ? "TimesFM"
                              : result.mode === "manual"
                                ? "Manual"
                                : "Random demo"}{" "}
                            ·{" "}
                            {Math.min(...result.values).toLocaleString(
                              undefined,
                              { maximumFractionDigits: 1 },
                            )}
                            –
                            {Math.max(...result.values).toLocaleString(
                              undefined,
                              { maximumFractionDigits: 1 },
                            )}
                          </span>
                        </>
                      ) : (
                        <>
                          <b>Not prepared</b>
                          <span>Select a method, then prepare Y plans</span>
                        </>
                      )}
                    </div>
                  </div>
                );
              })}
              <div className="plan-actions">
                <button
                  type="button"
                  className="secondary"
                  onClick={() => preparePlans()}
                  disabled={preparing}
                >
                  {preparing ? "Preparing Y forecasts…" : "Prepare Y plans"}
                </button>
                {allReady && (
                  <span className="ready-note">
                    All driver values are ready for simulation.
                  </span>
                )}
              </div>
              {planError && <p className="error">{planError}</p>}
            </div>
          )}
          <div className="form-grid">
            <label>
              Configuration name
              <input
                name="name"
                placeholder="Monthly production plan"
                required
              />
            </label>
            <label>
              Forecast horizon
              <input
                name="horizon"
                type="number"
                min="1"
                max="1000"
                value={horizon}
                onChange={(e) => {
                  setHorizon(Number(e.target.value));
                  setPrepared({});
                }}
                required
              />
            </label>
            <label className="check">
              <input name="positive" type="checkbox" defaultChecked />
              Target cannot be negative
            </label>
            <div className="actions">
              <button
                className="primary"
                disabled={!target || !allReady || create.isPending}
              >
                Save configuration
              </button>
            </div>
          </div>
          {!allReady && drivers.length > 0 && (
            <p className="form-hint">
              Prepare all Y plans before saving the configuration.
            </p>
          )}
          {create.error && <p className="error">{create.error.message}</p>}
        </form>
      </section>
      <section className="panel">
        <div className="panel-head">
          <div>
            <span>SAVED MODELS</span>
            <h3>Ready to simulate</h3>
          </div>
        </div>
        <div className="cards">
          {configs.map((c) => (
            <article key={c.id}>
              <div className="model-icon">
                <Activity />
              </div>
              <div>
                <b>{c.name}</b>
                <span>
                  {c.horizon} periods · {c.driver_kpi_ids.length} drivers
                </span>
                <small>{c.model_name}</small>
              </div>
              <button
                className="primary"
                onClick={() => run.mutate(c.id)}
                disabled={run.isPending}
              >
                <Play size={15} />
                Run
              </button>
            </article>
          ))}
        </div>
        {!configs.length && (
          <Empty
            title="No model configurations"
            text="Choose X and Y above to save your first model."
          />
        )}
      </section>
    </>
  );
}

function Runs() {
  const { data: runs = [] } = useQuery({
    queryKey: ["runs"],
    queryFn: api.runs,
    refetchInterval: 5000,
  });
  const selected = runs.find((r) => r.status === "complete");
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <span>SCENARIO HISTORY</span>
          <h3>Simulation runs</h3>
          <p>Auditable outputs from each saved model execution.</p>
        </div>
      </div>
      {selected && <RunChart run={selected} />}
      <div className="table runs">
        <div className="tr heading">
          <span>Run</span>
          <span>Created</span>
          <span>Status</span>
          <span>Result</span>
        </div>
        {runs.map((r) => (
          <div className="tr" key={r.id}>
            <code>{r.id.slice(0, 8)}</code>
            <span>{new Date(r.created_at).toLocaleString()}</span>
            <span className={`pill ${r.status}`}>{r.status}</span>
            <span>
              {r.error || (r.result ? `${r.result.dates.length} periods` : "—")}
            </span>
          </div>
        ))}
      </div>
      {!runs.length && (
        <Empty
          title="No runs recorded"
          text="Run a saved forecast configuration to generate results."
        />
      )}
    </section>
  );
}

function RunChart({ run }: { run: ForecastRun }) {
  const data = useMemo(
    () =>
      run.result?.dates.map((date, i) => ({
        date: new Date(date).toLocaleDateString(undefined, {
          month: "short",
          day: "numeric",
        }),
        baseline: run.result!.baseline[i],
        informed: run.result!.with_drivers[i],
      })) ?? [],
    [run],
  );
  return (
    <div className="chart">
      <ResponsiveContainer width="100%" height={360}>
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="#dce3eb" />
          <XAxis dataKey="date" tick={{ fontSize: 11 }} />
          <YAxis tick={{ fontSize: 11 }} />
          <Tooltip />
          <Legend />
          <Line
            type="monotone"
            dataKey="baseline"
            name="Without Y"
            stroke="#8493a5"
            strokeDasharray="7 5"
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="informed"
            name="With Y plan"
            stroke="#ef7c00"
            strokeWidth={3}
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
function Sparkline({ data }: { data: { date: string; value: number }[] }) {
  if (!data.length) return <span className="no-data">No data</span>;
  return (
    <div className="spark">
      <ResponsiveContainer width="100%" height={42}>
        <LineChart data={data}>
          <Line
            type="monotone"
            dataKey="value"
            stroke="#ef7c00"
            strokeWidth={1.8}
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
      <small>
        {data[data.length - 1].value.toLocaleString(undefined, {
          maximumFractionDigits: 1,
        })}
      </small>
    </div>
  );
}
function Empty({ title, text }: { title: string; text: string }) {
  return (
    <div className="empty">
      <div>
        <Factory />
      </div>
      <b>{title}</b>
      <p>{text}</p>
    </div>
  );
}

export default App;
