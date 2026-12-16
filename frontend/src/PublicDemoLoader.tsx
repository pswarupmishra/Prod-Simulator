import {useState} from 'react'
import {apiFetch,PermissionButton} from './Access'
import './public-demo.css'
export function PublicDemoLoader({busy,onBusy,onLoaded}:{busy:boolean;onBusy:(value:boolean)=>void;onLoaded:()=>void}){
 const [loading,setLoading]=useState(false),[message,setMessage]=useState(''),[error,setError]=useState('')
 async function load(){onBusy(true);setLoading(true);setMessage('');setError('');try{
  const response=await apiFetch('/api/v1/demo/public-examples',{method:'POST'})
  const body=await response.json();if(!response.ok)throw new Error(typeof body.detail==='string'?body.detail:'Unable to load public examples.')
  setMessage(`${body.added_scenarios?'Loaded':'Already loaded'}: ${body.scenarios} scenarios, ${body.mapping_count} mappings, ${body.kpis} KPIs, ${body.datasets} datasets, ${body.groups} groups, ${body.simulations} simulations and ${body.runs} named input runs. Existing data was retained.`)
  onLoaded()
 }catch(e){setError(e instanceof Error?e.message:'Unable to load public examples.')}finally{setLoading(false);onBusy(false)}}
 return <><OperationsDemoLoader busy={busy} onBusy={onBusy} onLoaded={onLoaded}/><section className="demo-database public-demo-loader" aria-label="Public-data example pack"><div className="demo-db-head"><div><span>PUBLIC-DATA EXAMPLES</span><h2>Steel energy planning laboratory</h2><p>Five complete six-KPI scenarios with four business questions each, 25 simulations and 100 prepared input runs.</p></div></div>
 <div className="demo-contents"><h3>Complete workflow populated</h3>{['Library contexts','KPI configuration','KPI Library','KPI mappings','Scenarios','Historical datasets','Simulation groups','Simulations and input runs'].map(label=><span key={label}>{label}</span>)}</div>
 <p>Examples: electricity demand, reactive-energy balance, load mix, power quality and operating stability. Compare 7, 14, 30, 45 and 60-day horizons with 365, 183 and 90-day historical windows.</p>
 <p>Adds to Demo SQLite only. Does not delete existing data or modify the primary database. Safe to load again without duplicates. Switch Admin settings to Demo to explore Production / PUBLIC-UCI / the selected planning process / DAEWOO-Reference.</p>
 <p><a href="https://archive.ics.uci.edu/dataset/851/steel+industry+energy+consumption" target="_blank" rel="noreferrer">UCI Steel Industry Energy Consumption</a> · Sathishkumar V E, Shin &amp; Cho (2021), CC BY 4.0. All five examples reuse the same public reference facility; these are not JSW plant measurements. Future inputs are hypothetical sensitivities, not causal savings estimates.</p>
 <p>History and input runs are preloaded. Open a run’s Data panel and select Run prediction to generate AI results, graphs and reports. The loader does not fabricate prediction values.</p>
 {message&&<p role="status" className="simulation-success">{message}</p>}{error&&<p role="alert" className="config-error">{error}</p>}{loading&&<progress aria-label="Loading public examples"/>}
 <div className="demo-actions"><PermissionButton operation="demo.manage" type="button" className="primary" disabled={busy} onClick={load}>{loading?'Loading public examples…':'Load public-data examples'}</PermissionButton></div></section></>
}

const sources=[
 ['Mobility demand planning','Capital-Bikeshare','365 days · 2012','Temperature index, humidity, wind → casual, registered and total rentals','275/bike+sharing+dataset'],
 ['Building energy planning','Belgium-Low-Energy-House','136 days · 2016','Outdoor temperature, humidity, wind → appliance energy, lighting energy and indoor temperature','374/appliances+energy+prediction'],
 ['Air quality outlook','Beijing-Aotizhongxin','180 days · 2013','Temperature, pressure, wind → PM2.5, PM10 and NO2','501/beijing+multi+site+air+quality+data'],
 ['Transport capacity planning','Minnesota-I94-Station301','365 days · 2017–2018','Temperature, rainfall, cloud cover → mean traffic, peak traffic and variability','492/metro+interstate+traffic+volume'],
]
function OperationsDemoLoader({busy,onBusy,onLoaded}:{busy:boolean;onBusy:(value:boolean)=>void;onLoaded:()=>void}){
 const [loading,setLoading]=useState(false),[message,setMessage]=useState(''),[error,setError]=useState('')
 async function load(){onBusy(true);setLoading(true);setMessage('');setError('');try{
  const response=await apiFetch('/api/v1/demo/public-operations',{method:'POST'}),body=await response.json()
  if(!response.ok)throw new Error(typeof body.detail==='string'?body.detail:'Unable to load cross-industry demos.')
  setMessage(`${body.added_scenarios?'Loaded':'Already loaded'}: ${body.sources} distinct public sources, ${body.scenarios} scenarios, ${body.kpis} KPIs, ${body.mapping_count} mappings, ${body.datasets} datasets, ${body.groups} groups, ${body.simulations} simulations and ${body.runs} named input runs. Existing data was retained.`)
  onLoaded()
 }catch(e){setError(e instanceof Error?e.message:'Unable to load cross-industry demos.')}finally{setLoading(false);onBusy(false)}}
 return <section className="demo-database public-demo-loader" aria-label="Cross-industry public demos">
 <div className="demo-db-head"><div><span>FOUR NEW PUBLIC SOURCES</span><h2>Cross-industry simulation laboratory</h2><p>Four distinct datasets, 24 KPIs, four scenarios, 20 simulations and 80 prepared input runs. Together with steel energy below: five public sources.</p></div></div>
 <div className="table-scroll"><table><thead><tr><th>Scenario / reference context</th><th>Historical window</th><th>Six-KPI mapping · X → Y</th></tr></thead><tbody>{sources.map(([name,plant,history,kpis,url])=><tr key={plant}><td><a href={`https://archive.ics.uci.edu/dataset/${url}`} target="_blank" rel="noreferrer">{name}</a><small className="access-meta">{plant}</small></td><td>{history}</td><td>{kpis}</td></tr>)}</tbody></table></div>
 <p>Loads all workflow stages into Demo only: configuration, library contexts, KPI library, mappings, scenarios, historical datasets, groups, simulations and named input runs. Repeat loading does not create duplicates or replace existing data.</p>
 <p>Explore Production / PUBLIC-UCI, then choose a process and its reference plant shown above. Each scenario asks four planning questions; runs compare baseline, first-driver, second-driver and combined sensitivities over 7, 14 and 30-day horizons.</p>
 <p>UCI sources: Fanaee-T (2013), Candanedo (2017), Chen (2017), Hogue (2019), CC BY 4.0. These are public reference measurements, not JSW plant data. Preprocessing and source checksums are recorded in dataset descriptions. Air-quality and traffic means can use partial-day coverage (at least 18 hours); retained windows are consecutive, with no imputation. Bike rental totals equal casual plus registered rentals.</p>
 <p>Future inputs are hypothetical weekday-based sensitivities, not causal impact estimates. No prediction values are fabricated: open a prepared run and select Run prediction to generate VizFlow AI results.</p>
 {message&&<p role="status" className="simulation-success">{message}</p>}{error&&<p role="alert" className="config-error">{error}</p>}{loading&&<progress aria-label="Loading cross-industry demos"/>}
 <div className="demo-actions"><PermissionButton operation="demo.manage" type="button" className="primary" disabled={busy||loading} onClick={load}>{loading?'Loading cross-industry demos…':'Load cross-industry demos'}</PermissionButton></div>
 </section>
}
