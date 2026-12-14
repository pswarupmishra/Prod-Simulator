import { useEffect, useMemo, useRef, useState } from 'react'
import { init, use } from 'echarts/core'
import type { EChartsOption } from 'echarts'
import { BarChart, LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import './dataset-eda.css'

use([BarChart, LineChart, GridComponent, TooltipComponent, CanvasRenderer])

export type DatasetRow = { date: string } & Record<string, number | string | null>
type Kpi = { id: string; name: string; unit: string }
type Dataset = {
  dataset_code: string
  interval: string
  start_date: string
  end_date: string
  values: DatasetRow[]
}

function Chart({ options, label }: { options: EChartsOption; label: string }) {
  const element = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const chart = init(element.current!)
    chart.setOption(options)
    const observer = new ResizeObserver(() => chart.resize())
    observer.observe(element.current!)
    return () => {
      observer.disconnect()
      chart.dispose()
    }
  }, [options])
  return <div className="eda-chart" ref={element} role="img" aria-label={label} />
}

const format = (value: number) => value.toLocaleString(undefined, { maximumFractionDigits: 2 })

function quantile(sorted: number[], p: number) {
  const index = (sorted.length - 1) * p
  const lower = Math.floor(index)
  return sorted[lower] + (sorted[Math.ceil(index)] - sorted[lower]) * (index - lower)
}

function isNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value)
}

function correlation(rows: DatasetRow[], x: string, y: string) {
  const pairs = rows.flatMap(row => {
    const a = row[x], b = row[y]
    return isNumber(a) && isNumber(b) ? [[a, b]] : []
  })
  if (pairs.length < 3) return null
  const meanX = pairs.reduce((sum, pair) => sum + pair[0], 0) / pairs.length
  const meanY = pairs.reduce((sum, pair) => sum + pair[1], 0) / pairs.length
  let covariance = 0, varianceX = 0, varianceY = 0
  for (const [a, b] of pairs) {
    covariance += (a - meanX) * (b - meanY)
    varianceX += (a - meanX) ** 2
    varianceY += (b - meanY) ** 2
  }
  const denominator = Math.sqrt(varianceX) * Math.sqrt(varianceY)
  const r = covariance / denominator
  return Number.isFinite(r) ? { r: Math.max(-1, Math.min(1, r)), count: pairs.length } : null
}

export function DatasetEda({ dataset, kpis, onClose }: {
  dataset: Dataset
  kpis: Kpi[]
  onClose: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [kpiId, setKpiId] = useState(kpis[0]?.id ?? '')
  const kpi = kpis.find(item => item.id === kpiId) ?? kpis[0]
  const rows = useMemo(
    () => [...dataset.values].sort((a, b) => a.date.localeCompare(b.date)),
    [dataset.values],
  )
  useEffect(() => {
    const panel = dialog.current!
    panel.showModal()
    return () => panel.close()
  }, [])

  const id = kpi?.id ?? ''
  const series = rows.map(row => {
    const value = row[id]
    return isNumber(value) ? value : null
  })
  const values = series.filter(isNumber)
  const sorted = [...values].sort((a, b) => a - b)
  const min = sorted[0], max = sorted[sorted.length - 1]
  const q1 = quantile(sorted, .25), q3 = quantile(sorted, .75)
  const iqr = q3 - q1
  const outliers = sorted.length >= 4
    ? values.filter(value => value < q1 - 1.5 * iqr || value > q3 + 1.5 * iqr).length
    : null
  const binCount = !values.length || min === max ? 1 : Math.min(12, Math.ceil(Math.sqrt(values.length)))
  const width = binCount > 1 ? (max - min) / binCount : 0
  const bins = Array<number>(binCount).fill(0)
  for (const value of values) {
    bins[width ? Math.min(binCount - 1, Math.floor((value - min) / width)) : 0]++
  }
  const related = kpis.filter(item => item.id !== id).map(item => ({
    item,
    result: correlation(rows, id, item.id),
  }))
  const strongest = related.reduce<(typeof related)[number] | undefined>((best, entry) =>
    entry.result && (!best?.result || Math.abs(entry.result.r) > Math.abs(best.result.r))
      ? entry : best, undefined)

  const trend: EChartsOption = {
    tooltip: { trigger: 'axis', renderMode: 'richText' },
    grid: { left: 72, right: 22, top: 25, bottom: 36 },
    xAxis: { type: 'category', data: rows.map(row => row.date), axisLabel: { hideOverlap: true } },
    yAxis: { type: 'value', scale: true, name: kpi?.unit },
    series: [{ type: 'line', data: series, color: '#1464d2', showSymbol: rows.length <= 60 }],
  }
  const distribution: EChartsOption = {
    tooltip: { trigger: 'axis', renderMode: 'richText' },
    grid: { left: 55, right: 22, top: 25, bottom: 36 },
    xAxis: { type: 'category', data: bins.map((_, i) => width
      ? `${format(min + i * width)}–${format(i === binCount - 1 ? max : min + (i + 1) * width)}`
      : format(min)), axisLabel: { hideOverlap: true } },
    yAxis: { type: 'value', name: 'Rows', minInterval: 1 },
    series: [{ type: 'bar', data: bins, color: '#317e85' }],
  }

  return <dialog ref={dialog} className="dataset-eda" aria-labelledby="eda-title"
    onCancel={event => { event.preventDefault(); onClose() }}>
    <header>
      <div>
        <h2 id="eda-title">Exploratory data analysis</h2>
        <p>{dataset.dataset_code} · {rows.length} rows · {dataset.interval}</p>
        <p>{dataset.start_date} to {dataset.end_date}</p>
      </div>
      <button type="button" onClick={onClose} autoFocus aria-label="Close exploratory data analysis">×</button>
    </header>
    <div className="eda-body">
      <label className="eda-select">KPI
        <select value={id} onChange={event => setKpiId(event.target.value)} disabled={!kpis.length}>
          {kpis.map(item => <option key={item.id} value={item.id}>
            {item.name}{item.unit ? ` (${item.unit})` : ''}
          </option>)}
        </select>
      </label>
      {values.length ? <>
        <dl className="eda-stats">
          <div><dt>Mean</dt><dd>{format(values.reduce((sum, value) => sum + value, 0) / values.length)}</dd></div>
          <div><dt>Median</dt><dd>{format(quantile(sorted, .5))}</dd></div>
          <div><dt>Minimum</dt><dd>{format(min)}</dd></div>
          <div><dt>Maximum</dt><dd>{format(max)}</dd></div>
        </dl>
        <section><h3>Insights</h3><ul>
          <li>{values.length} of {rows.length} rows contain numeric values for this KPI.</li>
          {min === max && <li>This KPI is constant across the available values.</li>}
          {values.length > 1 && <li>First-to-last change: {format(values[values.length - 1] - values[0])} {kpi?.unit}.</li>}
          {outliers !== null && <li>{outliers} potential outliers using the 1.5 × IQR rule.</li>}
          {strongest?.result && <li>Strongest measured correlation: {strongest.item.name}
            {' '}(r = {strongest.result.r.toFixed(2)}, {strongest.result.count} paired rows).</li>}
        </ul></section>
        <section><h3>Trend over time</h3><Chart options={trend} label={`${kpi?.name} over time`} /></section>
        <section><h3>Value distribution</h3><Chart options={distribution} label={`${kpi?.name} histogram`} /></section>
        {related.length > 0 && <section><h3>Pearson correlations</h3>
          <p>Calculated from paired numeric rows. Requires at least three pairs and variation in both KPIs.</p>
          <table><thead><tr><th>KPI</th><th>r</th><th>Paired rows</th></tr></thead>
            <tbody>{related.map(({ item, result }) => <tr key={item.id}>
              <td>{item.name}</td><td>{result?.r.toFixed(2) ?? '—'}</td><td>{result?.count ?? '—'}</td>
            </tr>)}</tbody>
          </table>
        </section>}
      </> : <p>No numeric values are available for this KPI.</p>}
    </div>
  </dialog>
}
