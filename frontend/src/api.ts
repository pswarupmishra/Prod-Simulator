export type SourceType = "manual" | "csv" | "api";
export type KPI = {
  id: string;
  name: string;
  code: string;
  unit: string;
  description: string;
  frequency: string;
  source_type: SourceType;
  source_config: Record<string, unknown>;
  created_at: string;
};
export type ForecastConfig = {
  id: string;
  name: string;
  target_kpi_id: string;
  driver_kpi_ids: string[];
  horizon: number;
  model_name: string;
  positive_target: boolean;
  created_at: string;
};
export type ForecastRun = {
  id: string;
  config_id: string;
  status: string;
  result: null | {
    dates: string[];
    baseline: number[];
    with_drivers: number[];
  };
  error: string | null;
  created_at: string;
};
export type SparkPoint = { date: string; value: number };

const WORKSPACE = "00000000-0000-0000-0000-000000000001";
const BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set("X-Workspace-Id", WORKSPACE);
  if (init?.body && !(init.body instanceof FormData))
    headers.set("Content-Type", "application/json");
  const response = await fetch(`${BASE}${path}`, { ...init, headers });
  if (!response.ok) {
    const error = await response
      .json()
      .catch(() => ({ detail: response.statusText }));
    throw new Error(error.detail ?? "Request failed");
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

export const api = {
  summary: () =>
    request<{
      kpis: number;
      data_points: number;
      forecast_configs: number;
      workspace: string;
      demo_mode: boolean;
    }>("/summary"),
  resetDemo: () =>
    request<{ kpis: number; values: number; configs: number; runs: number }>(
      "/demo/reset",
      { method: "POST" },
    ),
  clearDemo: () =>
    request<{ kpis: number; values: number; configs: number; runs: number }>(
      "/demo/data",
      { method: "DELETE" },
    ),
  loadDemo: () =>
    request<{ kpis: number; values: number; configs: number; runs: number }>(
      "/demo/load",
      { method: "POST" },
    ),
  kpis: () => request<KPI[]>("/kpis"),
  sparklines: () =>
    request<Record<string, SparkPoint[]>>("/kpis/sparklines?points=30"),
  createKpi: (body: Omit<KPI, "id" | "created_at">) =>
    request<KPI>("/kpis", { method: "POST", body: JSON.stringify(body) }),
  manual: (id: string, values: { observed_at: string; value: number }[]) =>
    request(`/kpis/${id}/values/manual`, {
      method: "POST",
      body: JSON.stringify({ values }),
    }),
  futurePlan: (
    id: string,
    body: {
      target_kpi_id: string;
      horizon: number;
      mode: "forecast" | "manual" | "random";
      values?: number[];
    },
  ) =>
    request<{
      kpi_id: string;
      mode: string;
      dates: string[];
      values: number[];
    }>(`/kpis/${id}/future-plan`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  csv: (id: string, form: FormData) =>
    request(`/kpis/${id}/values/csv`, { method: "POST", body: form }),
  pullApi: (id: string, body: object) =>
    request(`/kpis/${id}/values/api`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  configs: () => request<ForecastConfig[]>("/forecast-configs"),
  createConfig: (body: object) =>
    request<ForecastConfig>("/forecast-configs", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  runs: () => request<ForecastRun[]>("/forecast-runs"),
  run: (id: string) =>
    request<ForecastRun>(`/forecast-configs/${id}/runs`, { method: "POST" }),
};
