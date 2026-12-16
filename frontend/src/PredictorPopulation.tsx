import {useEffect,useRef,useState} from 'react'
import {apiFetch} from './Access'

export type SeriesContext={simulationId:string;kpiId:string;dates:string[]}
export async function monteCarloPaths(history:number[],periods:number,simulations:number,onProgress:(done:number)=>void,cancelled:()=>boolean,random= Math.random){
 if(!history.length||history.some(v=>!Number.isFinite(v)))throw new Error('No valid historical observations are available for Monte Carlo sampling.')
 if(!Number.isInteger(simulations)||simulations<100||simulations>100000||simulations*periods>5000000)throw new Error('Use 100–100,000 simulations and at most 5 million total simulated data points.')
 const chosen=Math.floor(random()*simulations),result:number[]=[]
 for(let start=0;start<simulations;start+=100){
  if(cancelled())throw new Error('Population cancelled.')
  const end=Math.min(start+100,simulations)
  for(let path=start;path<end;path++)for(let t=0;t<periods;t++){const value=history[Math.floor(random()*history.length)];if(path===chosen)result[t]=value}
  onProgress(end)
  await new Promise(resolve=>setTimeout(resolve,0))
 }
 return result
}
export function PredictorPopulation({mode,history,series,onApply,onBusy}:{mode:'timeseries'|'mc';history:number[];series:SeriesContext;onApply:(values:number[])=>void;onBusy:(busy:boolean)=>void}){
 const [count,setCount]=useState(1000),[done,setDone]=useState(0),[busy,setBusy]=useState(false),[error,setError]=useState('')
 const cancelled=useRef(false),controller=useRef<AbortController|null>(null)
 useEffect(()=>()=>{cancelled.current=true;controller.current?.abort()},[])
 async function populate(){
  cancelled.current=false;setBusy(true);onBusy(true);setError('');setDone(0)
  try{
   let values:number[]
   if(mode==='mc')values=await monteCarloPaths(history,series.dates.length,count,setDone,()=>cancelled.current)
   else{
    controller.current=new AbortController()
    const response=await apiFetch(`/api/v1/simulations/${encodeURIComponent(series.simulationId)}/predictor-series`,{method:'POST',headers:{'Content-Type':'application/json','X-Data-Mode':localStorage.getItem('vizflow-data-mode')??'primary'},body:JSON.stringify({kpi_id:series.kpiId,dates:series.dates}),signal:controller.current.signal})
    const body=await response.json();if(!response.ok)throw new Error(typeof body.detail==='string'?body.detail:'Unable to predict this KPI series.')
    if(JSON.stringify(body.dates)!==JSON.stringify(series.dates))throw new Error('Prediction dates do not match this grid. Reload and try again.')
    values=body.values
   }
   if(!Array.isArray(values)||values.length!==series.dates.length||values.some(v=>typeof v!=='number'||!Number.isFinite(v)))throw new Error('Generated values do not match the grid. No values were replaced.')
   if(!cancelled.current)onApply(values)
  }catch(e){if(!cancelled.current)setError(e instanceof Error?e.message:'Unable to populate values.')}
  finally{if(!cancelled.current){setBusy(false);onBusy(false)}}
 }
 return <section className="predictor-population"><h4>{mode==='timeseries'?'VizFlow AI · Time Series Prediction':'Monte Carlo · Historical bootstrap'}</h4><p>{series.dates.length} periods · {series.dates[0]} – {series.dates.at(-1)}</p>
 <p>{mode==='timeseries'?'Forecasts this X KPI independently from its timestamped historical series and fills the median forecast. No future predictors are needed. Min/max distribution controls do not clip model forecasts.':'Draws each period independently from historical observations (with replacement). Generates an ensemble and fills one randomly selected path. This preserves the empirical marginal distribution, not trend, seasonality or relationships between KPIs. Distribution min/max controls are not applied.'}</p>
 {mode==='mc'&&<><p>{history.length} historical observations available.</p><label>Number of simulations<input type="number" min="100" max="100000" step="100" value={count} disabled={busy} onChange={e=>setCount(Number(e.target.value))}/></label></>}
 {busy&&<div className="population-progress" role="status"><div className="population-progress-label"><strong>{mode==='mc'?`${done.toLocaleString()} / ${count.toLocaleString()} simulations`:'VizFlow AI is forecasting your KPI…'}</strong><span>{mode==='mc'?`${Math.round(done/count*100)}%`:'Processing'}</span></div><div className={`population-progress-track ${mode==='timeseries'?'indeterminate':''}`} role="progressbar" aria-label={mode==='mc'?'Monte Carlo progress':'Time series prediction progress'} aria-valuemin={0} aria-valuemax={mode==='mc'?count:100} aria-valuenow={mode==='mc'?done:undefined}><span style={mode==='mc'?{width:`${done/count*100}%`}:undefined}/></div><p>{mode==='mc'?'Generating historical-bootstrap paths…':'Loading the model and generating the forecast. First use may take longer. No percentage estimate is available.'}</p></div>}
 {error&&<p className="error-text" role="alert">{error}</p>}
 <p>Replaces this column only. Values remain editable; save the simulation run to persist them.</p><button className="primary population-start" type="button" disabled={busy||!series.dates.length||(mode==='mc'&&!history.length)} onClick={populate}>{busy?'Populating…':mode==='mc'?'Run MC and populate column':'Predict and populate column'}</button></section>
}
