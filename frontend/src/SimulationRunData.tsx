import {useEffect, useRef, useState} from 'react'
import {BrandStrip} from './Branding'
import {PredictionChart} from './PredictionChart'
import {RunCorrelation} from './RunCorrelation'
import {SegmentAnalysis} from './SegmentAnalysis'
import {RangeValidation} from './RangeValidation'
import {ModelParametersDialog,defaultParameters,type Parameters} from './ModelParameters'
import {apiFetch, PermissionButton} from './Access'
import type {DatasetRow} from './DatasetEda'
import './simulation-run-data.css'

type Kpi={id:string;name:string;unit:string;data_type:string}
type Prediction={id:string;prediction_code:string;status:'complete';created_at:string;created_by:string;values:{date:string;[key:string]:string|{min:number;median:number;max:number}}[];manifest?:{model:string;parameters?:Parameters}}
type PredictionSummary=Omit<Prediction,'values'>
type Props={run:{id:string;name:string;run_code:string;description:string;values:DatasetRow[]};dataset:{values:DatasetRow[];mapping?:{x_kpis:Kpi[];y_kpis:Kpi[]}};simulationName:string;simulationId:string;archived?:boolean}
export function SimulationRunDataPanel({run,dataset,simulationName,simulationId,archived=false}:Props){
 const scrollRef=useRef<HTMLDivElement>(null)
 const [open,setOpen]=useState(false),[filter,setFilter]=useState('all'),[tab,setTab]=useState<'data'|'predictions'|'correlation'|'segments'|'validation'>('data'),[prediction,setPrediction]=useState<Prediction|null>(null),[predictions,setPredictions]=useState<PredictionSummary[]>([]),[selectedId,setSelectedId]=useState(''),[busy,setBusy]=useState(false),[loading,setLoading]=useState(false),[detailLoading,setDetailLoading]=useState(false),[error,setError]=useState('')
 const requestKey=useRef<string|null>(null)
 const [graph,setGraph]=useState(false)
 const [page,setPage]=useState(1),[pageSize,setPageSize]=useState(10)
 useEffect(()=>setPage(1),[open,filter,tab,selectedId,pageSize])
 const [reportBusy,setReportBusy]=useState(false)
 const [parameters,setParameters]=useState<Parameters>({...defaultParameters}),[parametersOpen,setParametersOpen]=useState(false)
 useEffect(()=>{setParameters({...defaultParameters,...prediction?.manifest?.parameters});requestKey.current=null},[prediction?.id])
 const x=dataset.mapping?.x_kpis||[],y=dataset.mapping?.y_kpis||[]
 const endpoint=`/api/v1/simulations/${encodeURIComponent(simulationId)}/input-runs/${encodeURIComponent(run.id)}/predictions`
 const headers={'X-Data-Mode':localStorage.getItem('vizflow-data-mode')??'primary'}
 useEffect(()=>{if(scrollRef.current)scrollRef.current.scrollTop=0},[open,filter,tab,selectedId,page,pageSize])
 useEffect(()=>{
  if(!open)return
  const controller=new AbortController()
  setLoading(true);setError('')
  apiFetch(endpoint,{headers,signal:controller.signal}).then(async response=>{
   const body=await response.json().catch(()=>({detail:'Unable to load predictions.'}))
   if(!response.ok)throw new Error(typeof body.detail==='string'?body.detail:'Unable to load predictions.')
   if(!controller.signal.aborted){setPredictions(body.items);setSelectedId(current=>body.items.some((item:PredictionSummary)=>item.id===current)?current:body.items[0]?.id??'')}
  }).catch(reason=>{if(!controller.signal.aborted)setError(reason.message)}).finally(()=>{if(!controller.signal.aborted)setLoading(false)})
  return()=>controller.abort()
 },[open,endpoint])
 useEffect(()=>{
  if(!open||!selectedId){setPrediction(null);return}
  const controller=new AbortController()
  setDetailLoading(true);setPrediction(null)
  apiFetch(`${endpoint}/${encodeURIComponent(selectedId)}`,{headers,signal:controller.signal}).then(async response=>{
   const body=await response.json().catch(()=>({detail:'Unable to load the selected prediction.'}))
   if(!response.ok)throw new Error(typeof body.detail==='string'?body.detail:'Unable to load the selected prediction.')
   if(!controller.signal.aborted)setPrediction(body)
  }).catch(reason=>{if(!controller.signal.aborted)setError(reason.message)}).finally(()=>{if(!controller.signal.aborted)setDetailLoading(false)})
  return()=>controller.abort()
 },[open,endpoint,selectedId])
 useEffect(()=>{if(!open)return;const close=(event:KeyboardEvent)=>{if(event.key==='Escape'){if(parametersOpen)setParametersOpen(false);else setOpen(false)}};window.addEventListener('keydown',close);return()=>window.removeEventListener('keydown',close)},[open,parametersOpen])
 async function predict(){
  setBusy(true);setError('')
  try{
   requestKey.current??=crypto.randomUUID()
   const response=await apiFetch(endpoint,{method:'POST',headers:{...headers,'Content-Type':'application/json','Idempotency-Key':requestKey.current},body:JSON.stringify({parameters})})
   const body=await response.json().catch(()=>({detail:'Prediction service unavailable. Please try again.'}))
   if(!response.ok)throw new Error(typeof body.detail==='string'?body.detail:'Prediction failed. No forecast values were saved.')
   setPrediction(body);setPredictions(current=>[body,...current.filter(item=>item.id!==body.id)]);setSelectedId(body.id);setTab('predictions');requestKey.current=null
  }catch(reason){setError(reason instanceof Error?reason.message:'Unable to reach the prediction service.')}
  finally{setBusy(false)}
 }
 async function downloadReport(){
  if(!prediction||reportBusy)return
  setReportBusy(true);setError('')
  try{
   const response=await apiFetch(`${endpoint}/${encodeURIComponent(prediction.id)}/report`,{headers})
   if(!response.ok){const body=await response.json().catch(()=>({detail:'Unable to generate the management report.'}));throw new Error(typeof body.detail==='string'?body.detail:'Unable to generate the management report.')}
   const blob=await response.blob()
   const url=URL.createObjectURL(blob),link=document.createElement('a')
   link.href=url;link.download=`${prediction.prediction_code}-management-report.pdf`;link.click()
   setTimeout(()=>URL.revokeObjectURL(url),10000)
  }catch(reason){setError(reason instanceof Error?reason.message:'Unable to download the report.')}
  finally{setReportBusy(false)}
 }
 const rows=[...dataset.values.map(row=>({source:'Historical',row})),...run.values.map(row=>({source:'Simulation',row}))].sort((a,b)=>a.row.date.localeCompare(b.row.date))
 const filteredRows=rows.filter(item=>filter==='all'||item.source===filter)
 const pageCount=Math.max(1,Math.ceil(filteredRows.length/pageSize)),currentPage=Math.min(page,pageCount)
 const pageRows=filteredRows.slice((currentPage-1)*pageSize,currentPage*pageSize)
 const predicted=new Map(prediction?.values.map(row=>[row.date,row])??[])
 const format=(value:unknown)=>typeof value==='number'?value.toLocaleString(undefined,{maximumFractionDigits:4}):value==null?'—':String(value)
 return <><button className="run-data-button" type="button" aria-haspopup="dialog" onClick={()=>{setFilter('all');setTab('data');setGraph(false);setOpen(true)}}>Data</button>{open&&<div className="dataset-explore-backdrop"><section className={`dataset-explore-panel run-combined-data ${tab==='predictions'&&graph?'graph-mode':''}`} role="dialog" aria-modal="true" aria-label={`Data for ${run.name||run.run_code}`}>
  <BrandStrip/><header><div><h2>{run.name||run.run_code} · Data</h2><p>{simulationName} · {run.run_code}</p></div><button type="button" aria-label="Close run data" onClick={()=>setOpen(false)}>×</button></header>
  <p hidden={tab==='predictions'&&graph}>{run.description}</p><div className="run-data-summary"><span><strong>{dataset.values.length}</strong> historical periods</span><span><strong>{run.values.length}</strong> simulation periods</span><span><strong>{x.length}</strong> X predictors · <strong>{y.length}</strong> Y predictions</span></div>
  <div className="run-prediction-tabs" role="tablist" aria-label="Run data and predictions">{(['data','validation','segments','correlation','predictions'] as const).map(value=><button type="button" role="tab" key={value} aria-selected={tab===value} aria-controls={`run-${run.id}-${value}`} id={`run-${run.id}-${value}-tab`} onClick={()=>setTab(value)}>{value==='data'?'Data':value==='correlation'?'Correlation':value==='segments'?'Segment analysis':value==='validation'?'Validation':`Predictions (${predictions.length})`}</button>)}</div>
  {(tab==='data'||tab==='predictions')&&<>
  <div className="run-data-toolbar">{tab==='predictions'&&graph?<span className="prediction-chart-scope">Full timeline · historical + simulation periods</span>:<div className="run-data-filters" role="group" aria-label="Data source filter">{[['all','All data'],['Historical','Historical'],['Simulation','Simulation']].map(([value,label])=><button key={value} type="button" aria-pressed={filter===value} onClick={()=>setFilter(value)}>{label}</button>)}</div>}
  <div className="prediction-run-actions"><PermissionButton operation="forecast.run" className="primary run-predict-button" type="button" disabled={busy||loading||detailLoading||archived} onClick={predict}>{busy?'Running VizFlow AI…':predictions.length?'Rerun prediction':'Run prediction'}</PermissionButton><button type="button" className="model-parameters-button" aria-label="Model Parameters" title="Model Parameters" disabled={busy||loading||detailLoading} onClick={()=>setParametersOpen(true)}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><path d="m9 3-1 3-3 1-2 3 2 2-1 3 3 2 1 3h4l1-3 3-1 2-3-2-2 1-3-3-2-1-3z"/><circle cx="10" cy="11.5" r="3"/></svg></button></div></div>
  {parametersOpen&&<ModelParametersDialog value={parameters} saved={prediction?.manifest?.parameters} code={prediction?.prediction_code} onClose={()=>setParametersOpen(false)} onApply={value=>{setParameters(value);requestKey.current=null;setParametersOpen(false)}}/>}
  {tab==='predictions'&&<label className="saved-prediction-picker">Saved prediction runs<select aria-label="Saved prediction run" disabled={!predictions.length||loading} value={selectedId} onChange={event=>{setError('');setSelectedId(event.target.value)}}>{!predictions.length&&<option value="">No predictions saved yet</option>}{predictions.map(item=><option key={item.id} value={item.id}>{item.prediction_code} · {new Date(item.created_at).toLocaleString()} · {item.created_by}</option>)}</select></label>}
  <p className="run-prediction-note" hidden={tab==='predictions'&&graph}>{tab==='predictions'?'Y predictions: Min (P10) – Median (P50) – Max (P90). These are uncertainty estimates, not guaranteed extrema.':'Historical actuals and saved simulation X inputs. View forecast results in the Predictions tab.'} Each prediction uses saved historical X/Y and future X inputs with its selected model parameters; previous results are retained.</p>
  {(busy||loading)&&<p role="status">{busy?'Generating multivariate predictions from historical X/Y and saved future X inputs. The first model load can take longer.':'Loading saved predictions…'}</p>}
  {error&&<p className="error-text" role="alert">{error} <button type="button" onClick={()=>{setError('');setOpen(false)}}>Close and retry</button></p>}
  {tab==='predictions'&&detailLoading&&<p role="status">Loading selected prediction…</p>}
  {tab==='predictions'&&prediction&&<div className="selected-prediction-bar"><p className="success-text" role="status">{prediction.prediction_code} · {new Date(prediction.created_at).toLocaleString()} · {prediction.created_by}</p><div className="prediction-report-actions"><button type="button" className="prediction-view-toggle" aria-label={graph?'Show prediction data table':'Show prediction graph'} aria-pressed={graph} title={graph?'Return to the data grid':'View historical and predicted values as a line graph'} onClick={()=>setGraph(current=>!current)}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><path d="M4 3v17h17M7 15l4-5 4 3 6-8"/><path d="M17 5h4v4"/></svg>{graph?'Data table':'Graph'}</button><button type="button" className="prediction-view-toggle" disabled={reportBusy||detailLoading} onClick={downloadReport} title="Download deterministic management report as a printable PDF"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><path d="M14 3H5v18h14V8zM14 3v5h5M8 12h8M8 16h8"/></svg>{reportBusy?'Preparing report…':'Report'}</button></div></div>}
  {tab==='predictions'&&!loading&&!predictions.length&&<p>No saved predictions. Click Run prediction to create the first prediction run.</p>}
  <div className={tab==='predictions'&&graph?'prediction-chart-scroll':'dataset-explore-scroll'} ref={scrollRef} role="tabpanel" id={`run-${run.id}-${tab}`} aria-labelledby={`run-${run.id}-${tab}-tab`}>{tab==='predictions'&&graph?(prediction?<PredictionChart history={dataset.values} inputs={run.values} predictions={prediction.values} x={x} y={y} code={prediction.prediction_code}/>:<p>Loading selected prediction chart…</p>):<table className="run-prediction-table"><thead><tr><th rowSpan={tab==='predictions'?2:1}>Source</th><th rowSpan={tab==='predictions'?2:1}>Date</th>{x.map(kpi=><th rowSpan={tab==='predictions'?2:1} key={kpi.id}><span>X · Predictor</span>{kpi.name}<small>{kpi.unit||kpi.data_type}</small></th>)}{y.map(kpi=><th colSpan={tab==='predictions'?3:1} key={kpi.id}><span>Y · {tab==='predictions'?'Prediction':'Actual / Output'}</span>{kpi.name}<small>{kpi.unit||kpi.data_type}</small></th>)}</tr>{tab==='predictions'&&<tr>{y.flatMap(kpi=>['Min · P10','Median · P50','Max · P90'].map(label=><th className="prediction-subheader" key={`${kpi.id}-${label}`}>{label}</th>))}</tr>}</thead><tbody>{pageRows.map(({source,row})=><tr className={source==='Simulation'?'simulation-data-row':''} key={`${source}-${row.date}`}><th><span className={`run-source-badge ${source.toLowerCase()}`}>{source}</span></th><th>{row.date}</th>{x.map(kpi=><td key={kpi.id}>{format(row[kpi.id])}</td>)}{y.map(kpi=>{
   if(tab==='data')return <td key={kpi.id}>{source==='Historical'?format(row[kpi.id]):'—'}</td>
   if(source==='Historical')return <td className="historical-actual" colSpan={3} key={kpi.id}><span>Actual</span> {format(row[kpi.id])}</td>
   const value=predicted.get(row.date)?.[kpi.id]
   const band=typeof value==='object'?value:null
   return (['min','median','max'] as const).map(level=><td key={`${kpi.id}-${level}`} className={`prediction-value ${level}`}>{band?format(band[level]):<span className="run-prediction-pending">Pending</span>}</td>)
  })}</tr>)}</tbody></table>}</div>
  {!(tab==='predictions'&&graph)&&<nav className="run-grid-pagination" aria-label="Data grid pagination"><span>{filteredRows.length?`${(currentPage-1)*pageSize+1}–${Math.min(currentPage*pageSize,filteredRows.length)}`:'0'} of {filteredRows.length} rows</span><label>Rows per page <select value={pageSize} onChange={event=>setPageSize(Number(event.target.value))}>{[10,25,50,100].map(size=><option key={size} value={size}>{size}</option>)}</select></label><button type="button" disabled={currentPage===1} onClick={()=>setPage(currentPage-1)}>Previous</button><span>Page {currentPage} of {pageCount}</span><button type="button" disabled={currentPage===pageCount} onClick={()=>setPage(currentPage+1)}>Next</button></nav>}
  </>}
  {tab==='correlation'&&<div role="tabpanel" id={`run-${run.id}-correlation`} aria-labelledby={`run-${run.id}-correlation-tab`}>
   <label className="saved-prediction-picker">Saved prediction runs<select aria-label="Correlation prediction run" disabled={!predictions.length||loading} value={selectedId} onChange={event=>{setError('');setSelectedId(event.target.value)}}>{!predictions.length&&<option value="">No predictions saved yet</option>}{predictions.map(item=><option key={item.id} value={item.id}>{item.prediction_code} · {new Date(item.created_at).toLocaleString()}</option>)}</select></label>
   {(loading||detailLoading)&&<p role="status">Loading correlation data…</p>}{error&&<p role="alert" className="error-text">{error}</p>}
   <RunCorrelation history={dataset.values} inputs={run.values} predictions={detailLoading?undefined:prediction?.values} x={x} y={y} code={prediction?.prediction_code}/>
  </div>}
  <div hidden={tab!=='segments'} role="tabpanel" id={`run-${run.id}-segments`} aria-labelledby={`run-${run.id}-segments-tab`}><SegmentAnalysis endpoint={`${endpoint.replace(/\/predictions$/,'')}/segment-analysis`} x={x} y={y} total={dataset.values.length} parameters={parameters} archived={archived}/></div>
  <div hidden={tab!=='validation'} role="tabpanel" id={`run-${run.id}-validation`} aria-labelledby={`run-${run.id}-validation-tab`}><RangeValidation history={dataset.values} x={x} y={y} endpoint={`${endpoint.replace(/\/predictions$/,'')}/validation`} parameters={parameters} archived={archived}/></div>
 </section></div>}</>
}
