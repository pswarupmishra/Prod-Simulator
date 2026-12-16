import {useEffect, useState, type ComponentType} from 'react'
import type {EChartsOption} from 'echarts'
import {apiFetch} from './Access'

type Component = {name:string; estimated:boolean; reason:string; strength?:number; amplitude?:number; profile?:{phase:number;value:number}[]}
type Result = {observations:number; cadence_days:number; components:Component[]; rows:{date:string;actual:number;trend:number;fitted:number}[]}
export function ProphetEda({datasetId,kpi,Chart}:{datasetId?:string;kpi:{id:string;name:string;unit:string};Chart:ComponentType<{options:EChartsOption;label:string}>}) {
  const [result,setResult]=useState<Result|null>(null)
  const [error,setError]=useState('')
  const [loading,setLoading]=useState(false)
  const [requested,setRequested]=useState(false)
  useEffect(()=>{setRequested(false);setResult(null);setError('');setLoading(false)},[datasetId,kpi.id])
  useEffect(()=>{
    if(!requested||!datasetId)return
    const controller=new AbortController()
    setLoading(true);setError('')
    apiFetch(`/api/v1/historical-datasets/${encodeURIComponent(datasetId)}/eda/prophet?kpi_id=${encodeURIComponent(kpi.id)}`,{signal:controller.signal,headers:{'X-Data-Mode':localStorage.getItem('vizflow-data-mode')??'primary'}})
      .then(async response=>{const body=await response.json().catch(()=>({detail:'Analysis temporarily unavailable. Please try again.'}));if(!response.ok)throw new Error(typeof body.detail==='string'?body.detail:'Analysis unavailable');return body as Result})
      .then(data=>{if(!controller.signal.aborted)setResult(data)})
      .catch(reason=>{if(!controller.signal.aborted)setError(reason.message)})
      .finally(()=>{if(!controller.signal.aborted)setLoading(false)})
    return()=>controller.abort()
  },[requested,datasetId,kpi.id])
  const chart=(labels:string[],series:EChartsOption['series']):EChartsOption=>({tooltip:{trigger:'axis',valueFormatter:value=>typeof value==='number'?value.toLocaleString(undefined,{maximumFractionDigits:2}):String(value)},legend:{bottom:0},grid:{left:65,right:20,top:25,bottom:65},xAxis:{type:'category',data:labels},yAxis:{type:'value',name:kpi.unit},series})
  return <section className="prophet-eda">
    <h3>VizFlow AI · Trend & seasonality</h3>
    <p>Decompose saved historical {kpi.name} values using their actual timestamp spacing. This is exploratory analysis, not a future forecast or proof of seasonality.</p>
    {!requested&&<button type="button" disabled={!datasetId} onClick={()=>setRequested(true)}>Analyze trend & seasonality</button>}
    {!datasetId&&<p>Save this dataset before running VizFlow AI analysis.</p>}
    {loading&&<p role="status">Fitting VizFlow AI to the historical observations…</p>}
    {error&&<p role="alert">{error} <button type="button" onClick={()=>setRequested(false)}>Reset analysis</button></p>}
    {result&&<>
      <p>{result.observations} numeric observations · Observed median interval: {result.cadence_days.toLocaleString(undefined,{maximumFractionDigits:3})} days. Missing values are excluded; no missing periods are invented.</p>
      <Chart label={`${kpi.name} VizFlow AI trend and fitted history`} options={chart(result.rows.map(row=>row.date.replace('T00:00:00','')),[
        {name:'Actual',type:'line',showSymbol:false,data:result.rows.map(row=>row.actual),itemStyle:{color:'#a4b4d3'},lineStyle:{color:'#a4b4d3',width:1}},
        {name:'Trend',type:'line',showSymbol:false,data:result.rows.map(row=>row.trend),itemStyle:{color:'#c71618'},lineStyle:{color:'#c71618',width:3}},
        {name:'Fitted',type:'line',showSymbol:false,data:result.rows.map(row=>row.fitted),itemStyle:{color:'#213a8f'},lineStyle:{color:'#213a8f',width:2}}
      ])}/>
      <div className="prophet-table"><table><thead><tr><th>Cycle</th><th>Availability</th><th>Fitted strength*</th><th>Peak-to-peak effect</th></tr></thead><tbody>{result.components.map(component=><tr key={component.name}><th>{component.name}</th><td>{component.estimated?'Estimated':'Not estimated'}<small>{component.reason}</small></td><td>{component.strength===undefined?'—':`${Math.round(component.strength*100)}%`}</td><td>{component.amplitude?.toLocaleString(undefined,{maximumFractionDigits:2})??'—'} {component.estimated?kpi.unit:''}</td></tr>)}</tbody></table></div>
      <p><small>*Variance-based component strength is descriptive, not a statistical significance test. Monthly means a 30.44-day cycle. Yearly profiles show month-of-year averages; daily profiles show hour of day. Sparse or irregular observations can obscure patterns.</small></p>
      <div className="prophet-profiles">{result.components.filter(component=>component.estimated).map(component=><div key={component.name}><h4>{component.name[0].toUpperCase()+component.name.slice(1)} seasonal effect</h4><Chart label={`${component.name} seasonal contribution`} options={chart(component.profile!.map(point=>component.name==='weekly'?['Mon','Tue','Wed','Thu','Fri','Sat','Sun'][point.phase]:component.name==='yearly'?['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][point.phase-1]:String(point.phase)),[{name:'Seasonal contribution',type:'line',data:component.profile!.map(point=>point.value),lineStyle:{color:'#213a8f'}}])}/></div>)}</div>
    </>}
  </section>
}
