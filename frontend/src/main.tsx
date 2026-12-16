import {Breadcrumbs} from './Breadcrumbs'
import {useDatabaseConfig} from './useDatabaseConfig'
import {SolutionOverview} from './SolutionOverview'
import {PublicDemoLoader} from './PublicDemoLoader'
import {PracticalGuide} from './PracticalGuide'
import {DatabaseSettings} from './DatabaseSettings'
import {WorkspaceContext,WorkspacePicker} from './Workspace'
import {SimulationRunDataPanel} from './SimulationRunData'
import React from 'react'
import {BrandStrip} from './Branding'
import {AuthProvider,AccountMenu,AccessLink,PermissionButton,useCan,useAuth,apiFetch as fetch} from './Access'
import {UserManagement} from './UserManagement'
import ReactDOM from 'react-dom/client'
import './styles.css'
import './config.css'
import './scope.css'
import './mapping.css'
import './scenario.css'
import './dataset-tools.css'
import './simulation-list.css'
import './simulation-runs.css'
import './distribution-picker.css'
import './simulation-run-data.css'
import {DistributionPicker} from './DistributionPicker'
import {UserGuide} from './UserGuide'
import { DatasetEda, type DatasetRow } from './DatasetEda'
import './minimal.css'
import './saas.css'
import './compact.css'

type KPI = {id:string;code:string;name:string;category:string;data_type:string;unit:string;min_value:number|null;max_value:number|null;average_value:number|null;aggregation:string}
type LibraryResponse = {items:KPI[];total:number;filters:{categories:string[];data_types:string[]}}
type Option = {id:string;value:string;label:string}
type SimulationVariables = {version:number;max_x:number;max_y:number;created_at:string|null;edited_at:string|null}
type Config = {workspace:Option[];category:Option[];data_type:Option[];unit:Option[];site:Option[];process:Option[];plant:Option[];simulation_variables:SimulationVariables;allowed_contexts?:{workspace:string;site:string;process:string;plant:string}[]}
type ConfigKind = 'workspace'|'category'|'data_type'|'unit'|'site'|'process'|'plant'
type SavedMap = {id:string;map_id:string;version:number;name:string;description:string;x_kpis:KPI[];y_kpis:KPI[];created_by:string;created_at:string;edited_at:string}
type Scenario = {id:string;name:string;site:string;process:string;plant:string;horizon_days:number;targets:string[];created_at:string}
type ScenarioDefinition = {id:string;scenario_id:string;name:string;description:string;version:number;created_by:string;created_at:string;edited_at:string;mapping:SavedMap;latest_mapping_version:number|null;inconsistent:boolean}
type HistoricalDataset = {values:DatasetRow[];id:string;dataset_code:string;description:string;scenario_definition_id:string;start_date:string;end_date:string;interval:string;row_count:number;source:string;created_at:string;edited_at:string}
type SimulationItem = {id:string;is_archived:boolean;name:string;description:string;position:number;dataset:HistoricalDataset;created_at:string;edited_at:string}
type SimulationDataset = HistoricalDataset & {scenario?:{id:string;name:string;description:string;version:number};mapping?:SavedMap}
type SimulationGroup = {id:string;name:string;description:string;created_by:string;created_at:string;edited_at:string;simulations:SimulationItem[]}
type Draft = {name:string;code:string;category:string;data_type:string;unit:string;min_value:string;max_value:string;average_value:string}
type DataMode = 'primary'|'demo'
type DemoStatus = {database:string;path:string;kpis:number;mappings:number;scenarios:number;observations:number;historical_datasets?:number;simulations?:number;input_runs?:number;data_rows?:number}
const initialDataMode=(localStorage.getItem('vizflow-data-mode')==='demo'?'demo':'primary') as DataMode
const headers:Record<string,string>={'Content-Type':'application/json','X-Data-Mode':initialDataMode}
const emptyConfig:Config={workspace:[],category:[],data_type:[],unit:[],site:[],process:[],plant:[],simulation_variables:{version:1,max_x:10,max_y:10,created_at:null,edited_at:null}}
const blank:Draft={name:'',code:'',category:'',data_type:'',unit:'',min_value:'',max_value:'',average_value:''}
const display=(value:number|null,unit:string)=>value==null?'—':`${value.toLocaleString()}${unit?` ${unit}`:''}`
const isoDate=(date:Date)=>date.toISOString().slice(0,10)
function periodDates(start:string,end:string,interval:string){
  if(!start||!end||start>end)return []
  const first=new Date(`${start}T00:00:00Z`),last=new Date(`${end}T00:00:00Z`),dates:string[]=[]
  for(let index=0;index<5000;index++){
    let current:Date
    if(interval==='day'){current=new Date(first);current.setUTCDate(first.getUTCDate()+index)}
    else {const step=interval==='month'?1:interval==='quarter'?3:12;const month=first.getUTCMonth()+step*index;const year=first.getUTCFullYear()+Math.floor(month/12);const normalized=((month%12)+12)%12;const finalDay=new Date(Date.UTC(year,normalized+1,0)).getUTCDate();current=new Date(Date.UTC(year,normalized,Math.min(first.getUTCDate(),finalDay)))}
    if(current>last)break
    dates.push(isoDate(current))
  }
  return dates
}
function csvRows(text:string){return text.replace(/^\uFEFF/,'').trim().split(/\r?\n/).map(line=>{const cells:string[]=[];let value='',quoted=false;for(let index=0;index<line.length;index++){const char=line[index];if(char==='"'){if(quoted&&line[index+1]==='"'){value+='"';index++}else quoted=!quoted}else if(char===','&&!quoted){cells.push(value.trim());value=''}else value+=char}cells.push(value.trim());return cells})}
const csvCell=(value:string)=>/[",\n]/.test(value)?`"${value.replaceAll('"','""')}"`:value

function Navigation({page}:{page:string}){
  return <>
<div className="topbar">
<div className="header-main">
<div className="brand">
<img className="jsw-logo" src="/jsw-steel-logo.svg" alt="JSW Steel" width="160" height="50"/>
<div className="brand-product" aria-label="Vizflow OpsSim - GenAI Operational Simulator"><strong>Vizflow <span>OpsSim</span></strong><span className="brand-tagline">GenAI Operational Simulator</span></div>
</div>
<div className="top-actions">
<AccountMenu/>
</div>
</div>
</div>
    <aside>
<div className="project">
<span className="project-icon">JSW</span>
<div>
<strong>VizFlow OpsSim</strong>
<small>GenAI Ops Simulator</small>
</div>
</div>
<nav aria-label="Primary navigation">
<div className={`nav-parent ${page==='workbook'?'expanded':''}`}>
<AccessLink href="#workbook"><span>▦</span>Overview</AccessLink>
<div className="nav-submenu"><AccessLink className={page==='workbook'?'active':''} href="#workbook"><span>└</span>Workbook</AccessLink></div>
</div>
<div className={`nav-parent ${page==='scenario'||page==='data-creation'?'expanded':''}`}>
<AccessLink href="#scenario-creation">
<span>◆</span>Planning</AccessLink>
<div className="nav-submenu">
<AccessLink className={page==='scenario'?'active':''} href="#scenario-creation">
<span>└</span>Scenario Creation</AccessLink>
<AccessLink className={page==='data-creation'?'active':''} href="#data-creation">
<span>└</span>Data Creation</AccessLink>
</div>
</div>
<div className={`nav-parent ${page==='simulation-creation'||page==='simulation-list'?'expanded':''}`}>
<AccessLink href="#simulation-creation">
<span>⌁</span>Forecast runs</AccessLink>
<div className="nav-submenu">
<AccessLink className={page==='simulation-creation'?'active':''} href="#simulation-creation">
<span>└</span>Simulations Creation</AccessLink>
<AccessLink className={page==='simulation-list'?'active':''} href="#simulation-list"><span>└</span>Simulation List</AccessLink>
</div>
</div>
</nav>
<nav className="documentation-nav" aria-label="Documentation navigation"><div className={`nav-parent ${['user-guide','solution-overview','practical-guide'].includes(page)?'expanded':''}`}><AccessLink href="#solution-overview"><span>▣</span>Documentation</AccessLink><div className="nav-submenu"><AccessLink className={page==='solution-overview'?'active':''} href="#solution-overview"><span>└</span>Solution Overview</AccessLink><AccessLink className={page==='practical-guide'?'active':''} href="#practical-guide"><span>└</span>A practical guide</AccessLink><AccessLink className={page==='user-guide'?'active':''} href="#user-guide"><span>└</span>User Guide</AccessLink></div></div></nav>
<div className="nav-group">
<span>PROJECT SETTINGS</span>
<AccessLink className={page==='data'?'active':''} href="#data">
<span>⚙</span>KPI configuration</AccessLink>
<AccessLink className={page==='library'?'active':''} href="#library">
<span>≡</span>KPI Library</AccessLink>
<AccessLink className={page==='mapping'?'active':''} href="#mapping">
<span>⇄</span>KPI Mapping</AccessLink>
</div>
<div className="nav-group admin-group">
<span>ADMIN</span>
<div className={`nav-parent ${page==='admin'||page==='demo-setup'?'expanded':''}`}>
<AccessLink className={page==='admin'?'active':''} href="#admin-settings"><span>⚙</span>Admin settings</AccessLink>
<div className="nav-submenu">
<AccessLink className={page==='demo-setup'?'active':''} href="#demo-setup"><span>└</span>Demo setup</AccessLink>
</div></div>
<AccessLink className={page==='user-management'?'active':''} href="#user-management"><span>♙</span>User Management</AccessLink>
</div>
<div className="workspace">
<small>Developed by</small>
<strong>VJNR MoM Team</strong>
</div>
</aside>
</>
}

function LegacyScenarioCreationPage({config,site,process,plant,setSite,setProcess,setPlant}:{config:Config;site:string;process:string;plant:string;setSite:(value:string)=>void;setProcess:(value:string)=>void;setPlant:(value:string)=>void}){
  const [kpis,setKpis]=React.useState<KPI[]>([]),[scenarios,setScenarios]=React.useState<Scenario[]>([]),[name,setName]=React.useState(''),[targets,setTargets]=React.useState<string[]>([]),[horizon,setHorizon]=React.useState('30'),[cutoff,setCutoff]=React.useState(()=>{const day=new Date();day.setDate(day.getDate()-1);return day.toISOString().slice(0,10)}),[error,setError]=React.useState(''),[saved,setSaved]=React.useState('')
  const load=React.useCallback(async()=>{if(!site||!process||!plant)return;const params=new URLSearchParams({site,process,plant});const [library,existing]=await Promise.all([fetch(`/api/v1/kpis?${params}`,{headers}).then(r=>r.json()),fetch(`/api/v1/scenarios?${params}`,{headers}).then(r=>r.json())]);setKpis(library.items);setScenarios(existing.items)},[site,process,plant])
  React.useEffect(()=>{setTargets([]);setError('');setSaved('');load()},[load])
  function toggleTarget(code:string){setTargets(current=>current.includes(code)?current.filter(item=>item!==code):current.length<3?[...current,code]:current)}
  async function createScenario(event:React.FormEvent){event.preventDefault();setError('');setSaved('');const response=await fetch('/api/v1/scenarios',{method:'POST',headers,body:JSON.stringify({name,unit_id:'HSM-2',site,process,plant,set_version:1,cutoff,history_days:365,horizon_days:Number(horizon),targets,plan:{}})});const body=await response.json();if(!response.ok){setError(body.detail?.code==='duplicate_scenario_name'?'A scenario with this name already exists in this library context.':'Unable to create the scenario. Check the selected targets and dates.');return}setName('');setTargets([]);setSaved(`Scenario created · ${body.scenario_id}`);await load()}
  return <main id="scenario-creation">
<Breadcrumbs/>
<header>
<div>
<h1>Scenario Creation</h1>
<p className="subtitle">Create a uniquely named scenario within a KPI Library context.</p>
</div>
</header>
<section className="scenario-context">
<div>
<span>LIBRARY CONTEXT</span>
<strong>{site} · {process} · {plant}</strong>
</div>
<WorkspacePicker/><label>Site<select value={site} onChange={e=>setSite(e.target.value)}>{config.site.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
<label>Process<select value={process} onChange={e=>setProcess(e.target.value)}>{config.process.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
<label>Plant<select value={plant} onChange={e=>setPlant(e.target.value)}>{config.plant.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
</section>
<form className="scenario-form" onSubmit={createScenario}>
<div className="scenario-fields">
<label>Scenario name<input required value={name} onChange={e=>setName(e.target.value)} placeholder="e.g. Monthly production plan"/>
<small>A UUID is generated automatically.</small>
</label>
<label>Cut-off date<input required type="date" value={cutoff} onChange={e=>setCutoff(e.target.value)}/>
</label>
<label>Planning horizon<input required type="number" min="1" max="1000" value={horizon} onChange={e=>setHorizon(e.target.value)}/>
<small>Days</small>
</label>
</div>
<div className="scenario-targets">
<div>
<h2>Prediction targets</h2>
<p>Select exactly three KPIs from this library context.</p>
</div>
<span>{targets.length}/3 selected</span>
<div className="target-grid">{kpis.map(kpi=>
<label className={targets.includes(kpi.code)?'selected':''} key={kpi.id}>
<input type="checkbox" checked={targets.includes(kpi.code)} onChange={()=>toggleTarget(kpi.code)}/>
<span>{kpi.name.slice(0,2).toUpperCase()}</span>
<div>
<strong>{kpi.name}</strong>
<small>{kpi.code} · {kpi.unit}</small>
</div>
</label>)}</div>
</div>{error&&<div className="scenario-message error">{error}</div>}{saved&&<div className="scenario-message success">{saved}</div>}<div className="scenario-actions">
<button className="primary" disabled={!name.trim()||targets.length!==3}>Create scenario</button>
</div>
</form>
<section className="scenario-list">
<div>
<h2>Scenarios in this context</h2>
<span>{scenarios.length}</span>
</div>{scenarios.length?scenarios.map(item=>
<article key={item.id}>
<div>
<strong>{item.name}</strong>
<small>ID {item.id}</small>
</div>
<span>{item.targets.length} targets</span>
<span>{item.horizon_days} days</span>
<time>{new Date(item.created_at).toLocaleDateString()}</time>
</article>):<p>No scenarios have been created for this context.</p>}</section>
</main>}

function ScenarioCreationPage({config,site,process,plant,setSite,setProcess,setPlant}:{config:Config;site:string;process:string;plant:string;setSite:(value:string)=>void;setProcess:(value:string)=>void;setPlant:(value:string)=>void}){
  const [maps,setMaps]=React.useState<SavedMap[]>([]),[scenarios,setScenarios]=React.useState<ScenarioDefinition[]>([]),[selected,setSelected]=React.useState<SavedMap|null>(null),[editing,setEditing]=React.useState<ScenarioDefinition|null>(null),[showBuilder,setShowBuilder]=React.useState(false),[name,setName]=React.useState(''),[description,setDescription]=React.useState(''),[error,setError]=React.useState(''),[saved,setSaved]=React.useState('')
  const load=React.useCallback(async(reset=true)=>{if(!site||!process||!plant)return;const params=new URLSearchParams({site,process,plant});const [mappingData,scenarioData]=await Promise.all([fetch(`/api/v1/kpi-maps?${params}`,{headers}).then(r=>r.json()),fetch(`/api/v1/scenario-definitions?${params}`,{headers}).then(r=>r.json())]);setMaps(mappingData.items);setScenarios(scenarioData.items);if(reset){setSelected(null);setEditing(null);setShowBuilder(false);setName('');setDescription('');setError('');setSaved('')}},[site,process,plant])
  React.useEffect(()=>{load()},[load])
  function chooseMap(item:SavedMap){setSelected(item);setError('');setSaved('')}
  function drop(event:React.DragEvent){event.preventDefault();const id=event.dataTransfer.getData('text/map-version-id');const item=maps.find(map=>map.id===id);if(item)chooseMap(item)}
  function editScenario(item:ScenarioDefinition){setEditing(item);setShowBuilder(true);setName(item.name);setDescription(item.description);setSelected(item.mapping);setError('');setSaved('');window.scrollTo({top:300,behavior:'smooth'})}
  function reset(){setEditing(null);setShowBuilder(false);setSelected(null);setName('');setDescription('');setError('')}
  async function save(event:React.FormEvent){event.preventDefault();if(!selected)return;setError('');setSaved('');const url=editing?`/api/v1/scenario-definitions/${editing.scenario_id}`:'/api/v1/scenario-definitions';const response=await fetch(url,{method:editing?'PUT':'POST',headers,body:JSON.stringify({name,description,site,process,plant,kpi_map_version_id:selected.id})});const body=await response.json();if(!response.ok){const messages:Record<string,string>={duplicate_scenario_name:'A scenario with this name already exists in this context.',no_scenario_changes:'Change the name, description, or select the latest mapping before saving a new version.',mapping_outside_library_context:'Select a mapping from this library context.'};setError(messages[body.detail?.code]||'Unable to save this scenario.');return}await load();setSaved(`${editing?'Scenario version created':'Scenario created'} · ${body.scenario_id} · v${body.version}`)}
  const mapCard=(item:SavedMap)=>
<article className="scenario-map-card" key={item.id} draggable onDragStart={e=>e.dataTransfer.setData('text/map-version-id',item.id)} onClick={()=>chooseMap(item)}>
<span>⇄</span>
<div>
<strong>{item.name}</strong>
<small>Map v{item.version} · {item.x_kpis.length} X · {item.y_kpis.length} Y</small>
</div>
</article>
  return <main id="scenario-creation">
<Breadcrumbs/>
<header>
<div>
<h1>Scenario Creation</h1>
<p className="subtitle">Build a versioned scenario from a KPI mapping in this library context.</p>
</div>
{!showBuilder&&<PermissionButton operation="scenario.manage" className="primary" onClick={()=>{setShowBuilder(true);setSaved('')}}>Create scenario</PermissionButton>}
</header>
<section className="scenario-context">
<div>
<span>LIBRARY CONTEXT</span>
<strong>{site} · {process} · {plant}</strong>
</div>
<WorkspacePicker/><label>Site<select value={site} onChange={e=>setSite(e.target.value)}>{config.site.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
<label>Process<select value={process} onChange={e=>setProcess(e.target.value)}>{config.process.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
<label>Plant<select value={plant} onChange={e=>setPlant(e.target.value)}>{config.plant.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
</section>
{showBuilder&&<>
<div className="scenario-builder">
<section className="mapping-source">
<div className="builder-title">
<h2>KPI mappings</h2>
<p>Drag a mapping into the scenario.</p>
</div>
<div>{maps.map(mapCard)}{!maps.length&&<p className="builder-empty">No mappings are saved for this context.</p>}</div>
</section>
<section className={`mapping-selection ${selected?'has-map':''}`} onDragOver={e=>e.preventDefault()} onDrop={drop}>
<div className="builder-title">
<h2>Scenario mapping</h2>
<p>Drop the mapping used by this scenario.</p>
</div>{selected?<div className="selected-map">
<span>⇄</span>
<div>
<strong>{selected.name}</strong>
<small>Map version {selected.version}</small>
</div>
<PermissionButton operation="scenario.manage" aria-label="Remove selected mapping" onClick={()=>setSelected(null)}>×</PermissionButton>
</div>:<div className="scenario-drop">
<strong>Drop KPI mapping here</strong>
<span>Or click a mapping in the left panel</span>
</div>}</section>
</div>{selected&&<section className="scenario-variables">
<div>
<div className="variables-head">
<span className="variable-badge x">X</span>
<h2>Predictor variables</h2>
</div>{selected.x_kpis.map(kpi=>
<div className="scenario-variable" key={kpi.id}>
<strong>{kpi.name}</strong>
<small>{kpi.code} · {kpi.unit}</small>
</div>)}</div>
<div>
<div className="variables-head">
<span className="variable-badge y">Y</span>
<h2>Prediction variables</h2>
</div>{selected.y_kpis.map(kpi=>
<div className="scenario-variable" key={kpi.id}>
<strong>{kpi.name}</strong>
<small>{kpi.code} · {kpi.unit}</small>
</div>)}</div>
</section>}<form className={`scenario-save ${editing?'editing':''}`} onSubmit={save}><div className="scenario-edit">
<strong>{editing?`Editing ${editing.name}`:'Create scenario'}</strong>
<span>{editing?`Saving creates scenario version ${editing.version+1}.`:'Select a KPI mapping and describe the scenario.'}</span>
<PermissionButton operation="scenario.manage" type="button" onClick={reset}>{editing?'Cancel edit':'Close'}</PermissionButton>
</div><label>Scenario name<input required value={name} onChange={e=>setName(e.target.value)} placeholder="e.g. Monthly production plan"/>
<small>A UUID is generated automatically.</small>
</label><label className="description-field">Description<textarea required minLength={25} maxLength={1000} value={description} onChange={e=>setDescription(e.target.value)} placeholder="Describe the purpose and assumptions of this scenario."/><small>{description.length}/25 minimum characters</small></label>{error&&<div className="scenario-message error">{error}</div>}{saved&&<div className="scenario-message success">{saved}</div>}<PermissionButton operation="scenario.manage" className="primary" disabled={!name.trim()||description.trim().length<25||!selected}>{editing?'Save new version':'Save scenario'}</PermissionButton>
</form>
 </>}
{saved&&!showBuilder&&<div className="scenario-message success scenario-created-message">{saved}</div>}
<section className="scenario-definitions">
<div className="saved-title">
<h2>Saved scenarios</h2>
<span>{scenarios.length}</span>
</div>{scenarios.length?scenarios.map(item=>
<article className={item.inconsistent?'inconsistent':''} key={item.id}>
<div>
<strong>{item.name}</strong>
<small>ID {item.scenario_id} · scenario v{item.version}</small>
<p>{item.description}</p>
<small>Created {new Date(item.created_at).toLocaleString()} · Edited {new Date(item.edited_at).toLocaleString()}</small>
</div>
<span>{item.mapping.name} · map v{item.mapping.version}</span>{item.inconsistent?<span className="inconsistent-badge">Mapping updated to v{item.latest_mapping_version||'—'}</span>:<span className="consistent-badge">Consistent</span>}<PermissionButton operation="scenario.manage" className="secondary compact" onClick={()=>editScenario(item)}>Edit</PermissionButton>
</article>):<p>No scenarios have been saved for this context.</p>}</section>
</main>
}

function ConfigPage({config,reload}:{config:Config;reload:()=>Promise<void>}){
  const [adding,setAdding]=React.useState<ConfigKind|null>(null),[value,setValue]=React.useState(''),[label,setLabel]=React.useState(''),[error,setError]=React.useState(''),[simulationSaved,setSimulationSaved]=React.useState(''),[maxX,setMaxX]=React.useState(config.simulation_variables.max_x),[maxY,setMaxY]=React.useState(config.simulation_variables.max_y)
  React.useEffect(()=>{setMaxX(config.simulation_variables.max_x);setMaxY(config.simulation_variables.max_y)},[config.simulation_variables])
  const meta:Record<ConfigKind,{title:string;description:string;placeholder:string}>={workspace:{title:'Workspaces',description:'Separate operational data and user access by business function.',placeholder:'e.g. Quality'},category:{title:'Categories',description:'Group KPIs for browsing and reporting.',placeholder:'e.g. Safety'},data_type:{title:'Data types',description:'Control how KPI values are interpreted.',placeholder:'e.g. Boolean'},unit:{title:'Units',description:'Standardize measurement units.',placeholder:'e.g. kg/t'},site:{title:'Sites',description:'Manufacturing locations and complexes.',placeholder:'e.g. Dolvi'},process:{title:'Processes',description:'Production processes available at a site.',placeholder:'e.g. Cold Rolling'},plant:{title:'Plants',description:'Individual plants or operating units.',placeholder:'e.g. SMS1'}}
  async function add(kind:ConfigKind){setError('');const normalized=kind==='data_type'?(label||value).toLowerCase().replace(/\s+/g,'_'):value;const response=await fetch('/api/v1/kpi-config',{method:'POST',headers,body:JSON.stringify({kind,value:normalized,label:value})});if(!response.ok){setError('That option already exists.');return}setAdding(null);setValue('');setLabel('');await reload()}
  async function remove(option:Option){setError('');const response=await fetch(`/api/v1/kpi-config/${option.id}`,{method:'DELETE',headers});if(response.status===409){setError(`“${option.label}” is used by a KPI and cannot be removed.`);return}await reload()}
  async function saveSimulationVariables(){setError('');setSimulationSaved('');const response=await fetch('/api/v1/simulation-variables',{method:'PUT',headers,body:JSON.stringify({max_x:maxX,max_y:maxY})});const body=await response.json();if(!response.ok){setError(body.detail?.code==='no_simulation_variable_changes'?'Change at least one limit before saving.':'Unable to save simulation variable limits.');return}await reload();setSimulationSaved(`Version ${body.version} is now active.`)}
  const cards=(kinds:ConfigKind[])=>
<div className="config-grid">{kinds.map(kind=>
<section className="config-card" key={kind}>
<div className="config-head">
<div>
<h2>{meta[kind].title}</h2>
<p>{meta[kind].description}</p>
</div>
<PermissionButton operation="configuration.manage" className="secondary compact" onClick={()=>{setAdding(kind);setValue('');setLabel('');setError('')}}>Add</PermissionButton>
</div>
<div className="option-list">{config[kind].map(option=>
<div className="option-row" key={option.id}>
<span className={`option-icon ${kind}`}>{kind==='category'?'●':kind==='data_type'?'123':kind==='site'?'S':kind==='process'?'P':kind==='plant'?'PL':'↔'}</span>
<div>
<strong>{option.label}</strong>{option.value!==option.label&&<small>{option.value||'No value'}</small>}</div>
<PermissionButton operation="configuration.manage" aria-label={`Delete ${option.label}`} onClick={()=>remove(option)}>×</PermissionButton>
</div>)}</div>{adding===kind&&<div className="inline-add">
<label>Display name<input autoFocus value={value} onChange={e=>setValue(e.target.value)} placeholder={meta[kind].placeholder}/>
</label>{kind==='data_type'&&<label>Internal value <span>Optional</span>
<input value={label} onChange={e=>setLabel(e.target.value)} placeholder="Uses display name by default"/>
</label>}<div>
<PermissionButton operation="configuration.manage" className="secondary" onClick={()=>setAdding(null)}>Cancel</PermissionButton>
<PermissionButton operation="configuration.manage" className="primary" disabled={!value.trim()} onClick={()=>add(kind)}>Add option</PermissionButton>
</div>
</div>}</section>)}</div>
  return <main id="data">
<Breadcrumbs/>
<header>
<div>
<h1>Project configuration</h1>
<p className="subtitle">Manage the dimensions and values used by KPI libraries in this project.</p>
</div>
</header>{error&&<div className="config-error">{error}</div>}<section className="settings-section">
<h2>KPI configuration</h2>
<p>Values available when people create or edit KPIs.</p>{cards(['category','data_type','unit'])}</section>
<section className="settings-section">
<h2>Workspace configuration</h2><p>Workspaces are part of library context and user access. Existing libraries belong to Production.</p>{cards(['workspace'])}</section><section className="settings-section"><h2>Site configuration</h2>
<p>Each KPI Library is mapped to one unique combination of site, process, and plant.</p>{cards(['site','process','plant'])}</section>
<section className="settings-section simulation-settings">
<h2>Simulation Variables</h2>
<p>Set the maximum number of predictors and predictions allowed in every KPI mapping. Saving a change creates a new version; only the latest version is used.</p>
<div className="simulation-card">
<div className="simulation-version"><span>ACTIVE VERSION</span><strong>v{config.simulation_variables.version}</strong>{config.simulation_variables.edited_at&&<small>Updated {new Date(config.simulation_variables.edited_at).toLocaleString()}</small>}</div>
<label>Max X <span>Predictors</span><input type="number" min="1" max="1000" value={maxX} onChange={e=>setMaxX(Number(e.target.value))}/></label>
<label>Max Y <span>Predictions</span><input type="number" min="1" max="1000" value={maxY} onChange={e=>setMaxY(Number(e.target.value))}/></label>
<PermissionButton operation="configuration.manage" className="primary" disabled={maxX<1||maxY<1||(maxX===config.simulation_variables.max_x&&maxY===config.simulation_variables.max_y)} onClick={saveSimulationVariables}>Save new version</PermissionButton>
{simulationSaved&&<div className="simulation-success">{simulationSaved}</div>}
</div></section>
</main>
}

function ScopePicker({config,site,process,plant,setSite,setProcess,setPlant}:{config:Config;site:string;process:string;plant:string;setSite:(value:string)=>void;setProcess:(value:string)=>void;setPlant:(value:string)=>void}){
  return <section className="scope-picker" aria-label="KPI Library context">
<div>
<span>LIBRARY CONTEXT</span>
<strong>{site||'Site'} · {process||'Process'} · {plant||'Plant'}</strong>
</div>
<WorkspacePicker/><label>Site<select value={site} onChange={e=>setSite(e.target.value)}>{config.site.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
<label>Process<select value={process} onChange={e=>setProcess(e.target.value)}>{config.process.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
<label>Plant<select value={plant} onChange={e=>setPlant(e.target.value)}>{config.plant.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
</section>
}

function LibraryPage({config,site,process,plant}:{config:Config;site:string;process:string;plant:string}){
  const [data,setData]=React.useState<LibraryResponse>({items:[],total:0,filters:{categories:[],data_types:[]}}),[query,setQuery]=React.useState(''),[category,setCategory]=React.useState(''),[dataType,setDataType]=React.useState(''),[loading,setLoading]=React.useState(true),[formOpen,setFormOpen]=React.useState(false),[draft,setDraft]=React.useState<Draft>(blank),[error,setError]=React.useState(''),[saving,setSaving]=React.useState(false)
  const load=React.useCallback(async()=>{setLoading(true);const params=new URLSearchParams();if(query.trim())params.set('q',query.trim());if(category)params.set('category',category);if(dataType)params.set('data_type',dataType);if(site)params.set('site',site);if(process)params.set('process',process);if(plant)params.set('plant',plant);const response=await fetch(`/api/v1/kpis?${params}`,{headers});setData(await response.json());setLoading(false)},[query,category,dataType,site,process,plant])
  React.useEffect(()=>{const timer=setTimeout(load,180);return()=>clearTimeout(timer)},[load])
  const update=(field:keyof Draft,value:string)=>setDraft(current=>({...current,[field]:value}))
  function openForm(){setError('');setDraft({...blank,category:config.category[0]?.value||'',data_type:config.data_type[0]?.value||'',unit:config.unit[0]?.value||''});setFormOpen(true)}
  async function createKpi(event:React.FormEvent){event.preventDefault();setError('');setSaving(true);const numeric=(value:string)=>value===''?null:Number(value);const response=await fetch('/api/v1/kpis',{method:'POST',headers,body:JSON.stringify({...draft,site,process,plant,min_value:numeric(draft.min_value),max_value:numeric(draft.max_value),average_value:numeric(draft.average_value)})});if(!response.ok){const body=await response.json();setError(body.detail?.code==='duplicate_kpi_code'?'That KPI code is already in use.':'Check the values and try again.');setSaving(false);return}setFormOpen(false);setSaving(false);await load()}
  return <>
<main id="library">
<Breadcrumbs/>
<header>
<div>
<h1>KPI Library</h1>
<p className="subtitle">Find and manage the measures used across planning and forecasting.</p>
</div>
<PermissionButton operation="library.manage" className="primary" onClick={openForm}>Add KPI</PermissionButton>
</header>
<section className="toolbar" aria-label="KPI filters">
<label className="search">
<span>⌕</span>
<input aria-label="Search KPIs" placeholder="Search by KPI name, code, or category" value={query} onChange={e=>setQuery(e.target.value)}/>
<kbd>⌘ K</kbd>
</label>
<select aria-label="Filter by category" value={category} onChange={e=>setCategory(e.target.value)}>
<option value="">All categories</option>{config.category.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
<select aria-label="Filter by data type" value={dataType} onChange={e=>setDataType(e.target.value)}>
<option value="">All data types</option>{config.data_type.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</section>
<div className="result-summary">
<strong>{loading?'Searching…':`${data.total} KPI${data.total===1?'':'s'}`}</strong>
<span>{query||category||dataType?'matching the current filters':'available in this library'}</span>
</div>
<section className="table-wrap">
<table>
<thead>
<tr>
<th>KPI</th>
<th>Category</th>
<th>Data type</th>
<th>Minimum</th>
<th>Maximum</th>
<th>Average</th>
<th aria-label="Actions"/>
</tr>
</thead>
<tbody>{data.items.map(kpi=>
<tr key={kpi.id}>
<td>
<div className="kpi-name">
<span>{kpi.name.slice(0,2).toUpperCase()}</span>
<div>
<strong>{kpi.name}</strong>
<small>{kpi.code} · ID {kpi.id.slice(0,8)}</small>
</div>
</div>
</td>
<td>
<span className="pill">{kpi.category}</span>
</td>
<td>
<span className="type">123</span>{kpi.data_type}</td>
<td>{display(kpi.min_value,kpi.unit)}</td>
<td>{display(kpi.max_value,kpi.unit)}</td>
<td>{display(kpi.average_value,kpi.unit)}</td>
<td>
<PermissionButton operation="library.manage" className="icon" aria-label={`More actions for ${kpi.name}`}>•••</PermissionButton>
</td>
</tr>)}</tbody>
</table>{!loading&&data.items.length===0&&<div className="empty">
<strong>No KPIs found</strong>
<span>Try a different search or clear a filter.</span>
</div>}</section>
<footer>
<span>Database: SQLite</span>
<span>Schema is PostgreSQL-ready</span>
</footer>
</main>{formOpen&&<div className="overlay" role="presentation" onMouseDown={e=>{if(e.target===e.currentTarget)setFormOpen(false)}}>
<form className="drawer" onSubmit={createKpi}><BrandStrip/>
<div className="drawer-head">
<div>
<p className="eyebrow">NEW DEFINITION</p>
<h2>Add KPI</h2>
<p>The internal ID will be generated automatically.</p>
</div>
<PermissionButton operation="library.manage" type="button" className="close" onClick={()=>setFormOpen(false)}>×</PermissionButton>
</div>
<div className="fields">
<label className="wide">KPI name<input autoFocus required value={draft.name} onChange={e=>update('name',e.target.value)} placeholder="e.g. Line utilization"/>
</label>
<label className="wide">KPI code<input required pattern="[a-z][a-z0-9_]*" value={draft.code} onChange={e=>update('code',e.target.value.toLowerCase().replace(/[^a-z0-9_]/g,''))} placeholder="line_utilization"/>
<small>Lowercase letters, numbers, and underscores.</small>
</label>
<label>Category<select required value={draft.category} onChange={e=>update('category',e.target.value)}>{config.category.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
<label>Data type<select required value={draft.data_type} onChange={e=>update('data_type',e.target.value)}>{config.data_type.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
<label className="wide">Unit<select required value={draft.unit} onChange={e=>update('unit',e.target.value)}>{config.unit.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
<label>Minimum <em>Optional</em>
<input type="number" step="any" value={draft.min_value} onChange={e=>update('min_value',e.target.value)}/>
</label>
<label>Maximum <em>Optional</em>
<input type="number" step="any" value={draft.max_value} onChange={e=>update('max_value',e.target.value)}/>
</label>
<label className="wide">Average value <em>Optional</em>
<input type="number" step="any" value={draft.average_value} onChange={e=>update('average_value',e.target.value)}/>
</label>
</div>{error&&<div className="error">{error}</div>}<div className="drawer-actions">
<PermissionButton operation="library.manage" type="button" className="secondary" onClick={()=>setFormOpen(false)}>Cancel</PermissionButton>
<PermissionButton operation="library.manage" className="primary" disabled={saving}>{saving?'Saving…':'Create KPI'}</PermissionButton>
</div>
</form>
</div>}</>
}

function MappingPage({config,site,process,plant,setSite,setProcess,setPlant}:{config:Config;site:string;process:string;plant:string;setSite:(value:string)=>void;setProcess:(value:string)=>void;setPlant:(value:string)=>void}){
  const [kpis,setKpis]=React.useState<KPI[]>([]),[xIds,setXIds]=React.useState<string[]>([]),[yIds,setYIds]=React.useState<string[]>([]),[maps,setMaps]=React.useState<SavedMap[]>([]),[name,setName]=React.useState(''),[description,setDescription]=React.useState(''),[error,setError]=React.useState(''),[saved,setSaved]=React.useState(''),[editing,setEditing]=React.useState<SavedMap|null>(null),[historyMap,setHistoryMap]=React.useState<SavedMap|null>(null),[versions,setVersions]=React.useState<SavedMap[]>([]),[historyLoading,setHistoryLoading]=React.useState(false)
  const resetEditor=React.useCallback(()=>{setXIds([]);setYIds([]);setName('');setDescription('');setEditing(null);setError('')},[])
  const load=React.useCallback(async(reset=true)=>{if(!site||!process||!plant)return;const params=new URLSearchParams({site,process,plant});const [library,mappings]=await Promise.all([fetch(`/api/v1/kpis?${params}`,{headers}).then(r=>r.json()),fetch(`/api/v1/kpi-maps?${params}`,{headers}).then(r=>r.json())]);setKpis(library.items);setMaps(mappings.items);if(reset){resetEditor();setSaved('')}},[site,process,plant,resetEditor])
  React.useEffect(()=>{load()},[load])
  const kpiById=React.useMemo(()=>Object.fromEntries(kpis.map(k=>[k.id,k])),[kpis])
  function assign(id:string,target:'x'|'y'|'source'){setSaved('');setError('');if(target==='x'){if(!xIds.includes(id)&&xIds.length>=config.simulation_variables.max_x){setError(`Maximum ${config.simulation_variables.max_x} X predictors allowed by Simulation Variables v${config.simulation_variables.version}.`);return}setXIds(current=>current.includes(id)?current:[...current,id]);setYIds(current=>current.filter(item=>item!==id))}else if(target==='y'){if(!yIds.includes(id)&&yIds.length>=config.simulation_variables.max_y){setError(`Maximum ${config.simulation_variables.max_y} Y predictions allowed by Simulation Variables v${config.simulation_variables.version}.`);return}setYIds(current=>current.includes(id)?current:[...current,id]);setXIds(current=>current.filter(item=>item!==id))}else{setXIds(current=>current.filter(item=>item!==id));setYIds(current=>current.filter(item=>item!==id))}}
  function drop(event:React.DragEvent,target:'x'|'y'|'source'){event.preventDefault();const id=event.dataTransfer.getData('text/kpi-id');if(id)assign(id,target)}
  async function save(){setError('');setSaved('');const url=editing?`/api/v1/kpi-maps/${editing.map_id}`:'/api/v1/kpi-maps';const response=await fetch(url,{method:editing?'PUT':'POST',headers,body:JSON.stringify({name,description,site,process,plant,x_kpi_ids:xIds,y_kpi_ids:yIds})});const body=await response.json();if(!response.ok){const messages:Record<string,string>={duplicate_map_name:'A map with this name already exists in this context.',duplicate_map_content:'This X/Y mapping has already been saved.',no_map_changes:'Change the name, description, or KPI assignments before saving a new version.',kpi_outside_library_context:'One or more KPIs do not belong to this library.',max_x_exceeded:`This mapping exceeds the configured maximum of ${body.detail?.limit} X predictors.`,max_y_exceeded:`This mapping exceeds the configured maximum of ${body.detail?.limit} Y predictions.`};setError(messages[body.detail?.code]||'Unable to save this KPI map.');return}await load();setSaved(`${editing?'Version created':'Saved'} ${body.name} · v${body.version}`)}
  function editMap(item:SavedMap){setEditing(item);setName(item.name);setDescription(item.description);setXIds(item.x_kpis.map(k=>k.id));setYIds(item.y_kpis.map(k=>k.id));setHistoryMap(null);setError('');setSaved('');window.scrollTo({top:310,behavior:'smooth'})}
  async function removeMap(item:SavedMap){if(!window.confirm(`Delete “${item.name}” and all of its versions?`))return;const response=await fetch(`/api/v1/kpi-maps/${item.map_id}`,{method:'DELETE',headers});if(!response.ok){setError('Unable to delete this KPI map.');return}setHistoryMap(null);if(editing?.map_id===item.map_id)resetEditor();await load(false);setSaved(`Deleted ${item.name}`)}
  async function openHistory(item:SavedMap){setHistoryMap(item);setHistoryLoading(true);const response=await fetch(`/api/v1/kpi-maps/${item.map_id}/versions`,{headers});const body=await response.json();setVersions(response.ok?body.items:[]);setHistoryLoading(false)}
  const card=(kpi:KPI,location:'source'|'x'|'y')=>
<div className="mapping-kpi" key={kpi.id} draggable onDragStart={e=>e.dataTransfer.setData('text/kpi-id',kpi.id)}>
<span>{kpi.name.slice(0,2).toUpperCase()}</span>
<div>
<strong>{kpi.name}</strong>
<small>{kpi.code} · {kpi.unit||'No unit'}</small>
</div>{location==='source'?<div className="quick-assign">
<PermissionButton operation="mapping.manage" title="Add as X" onClick={()=>assign(kpi.id,'x')}>X</PermissionButton>
<PermissionButton operation="mapping.manage" title="Add as Y" onClick={()=>assign(kpi.id,'y')}>Y</PermissionButton>
</div>:<PermissionButton operation="mapping.manage" className="remove-map-kpi" aria-label={`Remove ${kpi.name}`} onClick={()=>assign(kpi.id,'source')}>×</PermissionButton>}</div>
  return <>
<main id="mapping">
<Breadcrumbs/>
<header>
<div>
<h1>KPI Mapping</h1>
<p className="subtitle">Define predictor and prediction groups for a KPI Library context.</p>
</div>
</header>
<section className="mapping-context">
<div>
<span>LIBRARY CONTEXT</span>
<strong>{site} · {process} · {plant}</strong>
</div>
<WorkspacePicker/><label>Site<select value={site} onChange={e=>setSite(e.target.value)}>{config.site.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
<label>Process<select value={process} onChange={e=>setProcess(e.target.value)}>{config.process.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
<label>Plant<select value={plant} onChange={e=>setPlant(e.target.value)}>{config.plant.map(item=>
<option key={item.id} value={item.value}>{item.label}</option>)}</select>
</label>
</section>
<div className="mapping-workspace">
<section className="kpi-pool" onDragOver={e=>e.preventDefault()} onDrop={e=>drop(e,'source')}>
<div className="panel-title">
<div>
<h2>Library KPIs</h2>
<p>{kpis.length} available in this context</p>
</div>
</div>
<div className="mapping-list">{kpis.map(kpi=>card(kpi,'source'))}</div>
</section>
<section className="variable-panel x-panel" onDragOver={e=>e.preventDefault()} onDrop={e=>drop(e,'x')}>
<div className="panel-title">
<div>
<span className="variable-badge x">X</span>
<h2>Input / Predictor</h2>
<p>Variables used to explain or predict. Max {config.simulation_variables.max_x} · config v{config.simulation_variables.version}</p>
</div>
<strong>{xIds.length}/{config.simulation_variables.max_x}</strong>
</div>
<div className="mapping-list drop-list">{xIds.map(id=>kpiById[id]).filter(Boolean).map(kpi=>card(kpi,'x'))}{!xIds.length&&<div className="drop-empty">
<b>Drop X variables here</b>
<span>Drag from the KPI Library panel</span>
</div>}</div>
</section>
<section className="variable-panel y-panel" onDragOver={e=>e.preventDefault()} onDrop={e=>drop(e,'y')}>
<div className="panel-title">
<div>
<span className="variable-badge y">Y</span>
<h2>Output / Prediction</h2>
<p>Variables the model will predict. Max {config.simulation_variables.max_y} · config v{config.simulation_variables.version}</p>
</div>
<strong>{yIds.length}/{config.simulation_variables.max_y}</strong>
</div>
<div className="mapping-list drop-list">{yIds.map(id=>kpiById[id]).filter(Boolean).map(kpi=>card(kpi,'y'))}{!yIds.length&&<div className="drop-empty">
<b>Drop Y variables here</b>
<span>Drag from the KPI Library panel</span>
</div>}</div>
</section>
</div>
<section className={`mapping-save ${editing?'editing':''}`}>
<div>{editing&&<div className="edit-banner">
<strong>Editing {editing.name}</strong>
<span>Saving will create version {editing.version+1}.</span>
<button onClick={resetEditor}>Cancel edit</button>
</div>}<label>Map name<input value={name} onChange={e=>setName(e.target.value)} placeholder="e.g. HSM production drivers"/>
</label><label className="description-field">Description<textarea required minLength={25} maxLength={1000} value={description} onChange={e=>setDescription(e.target.value)} placeholder="Describe the intent and expected use of this KPI mapping."/><small>{description.length}/25 minimum characters</small></label>{error&&<span className="map-error">{error}</span>}{saved&&<span className="map-success">{saved}</span>}</div>
<PermissionButton operation="mapping.manage" className="primary" disabled={!name.trim()||description.trim().length<25||!xIds.length||!yIds.length} onClick={save}>{editing?'Save new version':'Save KPI map'}</PermissionButton>
</section>
<section className="saved-maps">
<div className="saved-title">
<h2>Saved maps</h2>
<span>{maps.length}</span>
</div>{maps.length?maps.map(item=>
<article key={item.id}>
<div>
<strong>{item.name}</strong>
<small>Map {item.map_id} · v{item.version}</small>
<p>{item.description}</p>
<small>Created {new Date(item.created_at).toLocaleString()} · Edited {new Date(item.edited_at).toLocaleString()}</small>
</div>
<span>
<b>X</b> {item.x_kpis.map(k=>k.name).join(', ')}</span>
<span>
<b>Y</b> {item.y_kpis.map(k=>k.name).join(', ')}</span>
<button className="map-more" aria-label={`Open history for ${item.name}`} onClick={()=>openHistory(item)}>•••</button>
</article>):<p>No KPI maps saved for this context yet.</p>}</section>
</main>{historyMap&&<div className="overlay history-overlay" role="presentation" onMouseDown={e=>{if(e.target===e.currentTarget)setHistoryMap(null)}}>
<aside className="history-drawer" aria-label={`${historyMap.name} version history`}><BrandStrip/>
<div className="history-head">
<div>
<p>MAP HISTORY</p>
<h2>{historyMap.name}</h2>
<small>{historyMap.map_id}</small>
</div>
<button aria-label="Close history" onClick={()=>setHistoryMap(null)}>×</button>
</div>
<div className="history-actions">
<PermissionButton operation="mapping.manage" className="primary" onClick={()=>editMap(historyMap)}>Edit mapping</PermissionButton>
<PermissionButton operation="mapping.delete" className="danger" onClick={()=>removeMap(historyMap)}>Delete</PermissionButton>
</div>
<div className="version-list">
<h3>Versions</h3>{historyLoading?<p>Loading history…</p>:versions.map((version,index)=>
<article key={version.id}>
<div>
<strong>Version {version.version}</strong>{index===0&&<span>Latest</span>}</div>
<time>{new Date(version.edited_at).toLocaleString()}</time>
<p>{version.description}</p>
<p>
<b>X</b> {version.x_kpis.map(k=>k.name).join(', ')}</p>
<p>
<b>Y</b> {version.y_kpis.map(k=>k.name).join(', ')}</p>
<small>Created by {version.created_by}</small>
</article>)}</div>
</aside>
</div>}</>
}

function DataCreationPage({config,site,process,plant,setSite,setProcess,setPlant}:{config:Config;site:string;process:string;plant:string;setSite:(value:string)=>void;setProcess:(value:string)=>void;setPlant:(value:string)=>void}){
  const [edaDataset, setEdaDataset] = React.useState<HistoricalDataset | null>(null)
  const today=new Date(),yearAgo=new Date();yearAgo.setFullYear(today.getFullYear()-1)
  const [scenarios,setScenarios]=React.useState<ScenarioDefinition[]>([]),[selected,setSelected]=React.useState<ScenarioDefinition|null>(null),[mappingPreview,setMappingPreview]=React.useState<ScenarioDefinition|null>(null),[loading,setLoading]=React.useState(false),[error,setError]=React.useState('')
  const [startDate,setStartDate]=React.useState(isoDate(yearAgo)),[endDate,setEndDate]=React.useState(isoDate(today)),[interval,setInterval]=React.useState('month'),[dates,setDates]=React.useState<string[]>([]),[grid,setGrid]=React.useState<Record<string,Record<string,string>>>({})
  const [datasetDescription,setDatasetDescription]=React.useState('')
  const [datasets,setDatasets]=React.useState<HistoricalDataset[]>([]),[showBuilder,setShowBuilder]=React.useState(false),[dataError,setDataError]=React.useState(''),[saved,setSaved]=React.useState(''),[saving,setSaving]=React.useState(false),[dataSource,setDataSource]=React.useState<'grid'|'csv'>('grid'),fileRef=React.useRef<HTMLInputElement>(null)
  React.useEffect(()=>{if(!site||!process||!plant)return;setEdaDataset(null);setSelected(null);setShowBuilder(false);setDates([]);setDatasets([]);setLoading(true);setError('');const params=new URLSearchParams({site,process,plant});fetch(`/api/v1/scenario-definitions?${params}`,{headers}).then(async response=>{const body=await response.json();if(!response.ok)throw new Error('request failed');setScenarios(body.items)}).catch(()=>setError('Unable to load scenarios for this library context.')).finally(()=>setLoading(false))},[site,process,plant])
  React.useEffect(()=>{setEdaDataset(null);if(!selected)return;setDatasets([]);const request=new AbortController();fetch(`/api/v1/historical-datasets?scenario_definition_id=${selected.id}`,{headers,signal:request.signal}).then(response=>response.ok?response.json():{items:[]}).then(body=>{if(!request.signal.aborted)setDatasets(body.items)}).catch(()=>{if(!request.signal.aborted)setError('Unable to load historical datasets.')});setShowBuilder(false);setDates([]);setGrid({});setSaved('');setDataError('');return()=>request.abort()},[selected])
  const kpis=selected?[...selected.mapping.x_kpis,...selected.mapping.y_kpis]:[]
  function clearGeneratedGrid(){setDates([]);setGrid({});setDataError('');setSaved('')}
  function generateGrid(){const next=periodDates(startDate,endDate,interval);if(!next.length){setDataError('Choose a valid start date and end date.');return}setDates(next);setGrid(Object.fromEntries(next.map(date=>[date,Object.fromEntries(kpis.map(kpi=>[kpi.id,'']))])));setDataSource('grid');setDataError('');setSaved('')}
  function loadRandomData(){
    if(!dates.length){setDataError('Generate the date grid before loading random data.');return}
    const values=Object.fromEntries(dates.map(date=>[date,Object.fromEntries(kpis.map(kpi=>{
      const average=kpi.average_value??((kpi.min_value??0)+(kpi.max_value??100))/2
      const low=kpi.min_value??Math.max(0,average*.7),high=kpi.max_value??average*1.3
      const random=(Math.random()+Math.random())/2,blended=average*.55+(low+(high-low)*random)*.45
      const precision=kpi.unit==='%'||Math.abs(blended)<100?2:0
      return [kpi.id,blended.toFixed(precision)]
    }))]))
    setGrid(values);setDataSource('grid');setDataError('');setSaved('Random demo values loaded. Review or edit them before saving.')
  }
  function setCell(date:string,kpiId:string,value:string){setGrid(current=>({...current,[date]:{...current[date],[kpiId]:value}}))}
  function pasteCells(event:React.ClipboardEvent<HTMLInputElement>,rowIndex:number,columnIndex:number){const rows=event.clipboardData.getData('text').trim().split(/\r?\n/).map(row=>row.split(/\t/));if(rows.length===1&&rows[0].length===1)return;event.preventDefault();setGrid(current=>{const next=structuredClone(current);rows.forEach((row,rowOffset)=>row.forEach((value,columnOffset)=>{const date=dates[rowIndex+rowOffset],kpi=kpis[columnIndex+columnOffset];if(date&&kpi)next[date][kpi.id]=value.trim()}));return next})}
  function downloadTemplate(){if(!dates.length)return;const content=[["Date",...kpis.map(kpi=>kpi.code)],...dates.map(date=>[date,...kpis.map(kpi=>grid[date]?.[kpi.id]||'')])].map(row=>row.map(csvCell).join(',')).join('\n');const blob=new Blob([content],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),anchor=document.createElement('a');anchor.href=url;anchor.download=`${selected?.name.toLowerCase().replace(/[^a-z0-9]+/g,'-')}-historical-template.csv`;anchor.click();URL.revokeObjectURL(url)}
  async function uploadCsv(file:File){const rows=csvRows(await file.text());if(rows.length<2||rows[0][0].toLowerCase()!=='date'){setDataError('CSV must begin with a Date column.');return}const byCode=new Map(kpis.map(kpi=>[kpi.code,kpi]));const columns=rows[0].slice(1).map(code=>byCode.get(code));if(columns.some(kpi=>!kpi)||columns.length!==kpis.length){setDataError('CSV KPI headers must match the downloaded template.');return}const imported=rows.slice(1).filter(row=>row.some(Boolean));if(imported.some(row=>!/^\d{4}-\d{2}-\d{2}$/.test(row[0])||row.length!==kpis.length+1)){setDataError('CSV rows must contain a YYYY-MM-DD date and one value for every KPI.');return}const nextDates=imported.map(row=>row[0]);setStartDate(nextDates[0]);setEndDate(nextDates[nextDates.length-1]);setDates(nextDates);setGrid(Object.fromEntries(imported.map(row=>[row[0],Object.fromEntries(columns.map((kpi,index)=>[kpi!.id,row[index+1]]))])));setDataSource('csv');setDataError('');setSaved('')}
  async function saveDataset(){if(!selected||!dates.length)return;const values=dates.map(date=>({date,...Object.fromEntries(kpis.map(kpi=>[kpi.id,grid[date]?.[kpi.id]===''?Number.NaN:Number(grid[date]?.[kpi.id])]))}));if(values.some(row=>Object.values(row).slice(1).some(value=>!Number.isFinite(value)))){setDataError('Enter a numeric value in every KPI cell before saving.');return}setSaving(true);setDataError('');const response=await fetch('/api/v1/historical-datasets',{method:'POST',headers,body:JSON.stringify({scenario_definition_id:selected.id,description:datasetDescription.trim(),start_date:dates[0],end_date:dates[dates.length-1],interval,values,source:dataSource})});const body=await response.json();if(response.ok){setDatasets(current=>[body,...current]);setSaved(`Historical dataset saved as ${body.dataset_code}`);setDatasetDescription('')}else if(body.detail?.code==='incomplete_dataset')setDataError('Every KPI cell is required.');else if(body.detail?.code==='interval_date_mismatch')setDataError(`The ${interval} interval requires ${body.detail.expected_rows} rows for this date range; the grid contains ${body.detail.actual_rows}. Regenerate the grid.`);else setDataError('Unable to save the historical dataset.');setSaving(false)}
  return <main id="data-creation">
<Breadcrumbs/>
<header><div><h1>Data Creation</h1><p className="subtitle">Create and prepare planning data for simulation scenarios.</p></div></header>
<section className="scenario-context">
<div><span>LIBRARY CONTEXT</span><strong>{site||'Site'} · {process||'Process'} · {plant||'Plant'}</strong></div>
<WorkspacePicker/><label>Site<select value={site} onChange={e=>setSite(e.target.value)}>{config.site.map(item=><option key={item.id} value={item.value}>{item.label}</option>)}</select></label>
<label>Process<select value={process} onChange={e=>setProcess(e.target.value)}>{config.process.map(item=><option key={item.id} value={item.value}>{item.label}</option>)}</select></label>
<label>Plant<select value={plant} onChange={e=>setPlant(e.target.value)}>{config.plant.map(item=><option key={item.id} value={item.value}>{item.label}</option>)}</select></label>
</section>
<section className="data-scenarios">
<div className="data-scenarios-head"><div><h2>Scenarios</h2><p>Latest scenario versions associated with this library context.</p></div><span>{scenarios.length}</span></div>
{error&&<div className="scenario-message error">{error}</div>}
{loading?<p className="data-empty">Loading scenarios…</p>:scenarios.length?scenarios.map(item=><article key={item.id} className={selected?.id===item.id?'selected':''} role="button" tabIndex={0} aria-pressed={selected?.id===item.id} onClick={()=>setSelected(item)} onKeyDown={event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();setSelected(item)}}}>
<span className="data-scenario-icon">SC</span><div><strong>{item.name}</strong><p>{item.description}</p><small>ID {item.scenario_id} · Latest version v{item.version}</small></div>
<div className="data-scenario-map"><span>KPI MAPPING</span><button className="mapping-link" onKeyDown={event=>event.stopPropagation()} onClick={event=>{event.stopPropagation();setMappingPreview(item)}}>{item.mapping.name}</button><small>Map v{item.mapping.version}</small></div>
<time>Edited {new Date(item.edited_at).toLocaleString()}</time>
</article>):<p className="data-empty">No scenarios are available for this library context.</p>}
</section>
{selected&&<section className="saved-datasets"><div className="data-scenarios-head"><div><h2>Available datasets</h2><p>Historical datasets mapped to this scenario version.</p></div><div className="dataset-head-actions"><span>{datasets.length}</span>{!showBuilder&&<PermissionButton operation="dataset.manage" className="primary" onClick={()=>setShowBuilder(true)}>Build scenario dataset</PermissionButton>}</div></div>{datasets.length?<div className="dataset-table-wrap"><table className="dataset-table"><thead><tr><th>Dataset ID</th><th>Description</th><th>Date range</th><th>Interval</th><th>Rows</th><th>Source</th><th>Created</th></tr></thead><tbody>{datasets.map(dataset=><tr key={dataset.id}><td><button type="button" className="dataset-eda-link" aria-haspopup="dialog" onClick={()=>setEdaDataset(dataset)}>{dataset.dataset_code}</button></td><td className="dataset-description">{dataset.description||'—'}</td><td>{dataset.start_date} – {dataset.end_date}</td><td>{dataset.interval}</td><td>{dataset.row_count}</td><td><span className="source-badge">{dataset.source.toUpperCase()}</span></td><td>{new Date(dataset.created_at).toLocaleString()}</td></tr>)}</tbody></table></div>:<p className="dataset-empty">No historical datasets are available for this scenario.</p>}</section>}
{selected&&showBuilder&&<section className="historical-entry">
<div className="historical-title"><div><span>HISTORICAL DATA ENTRY</span><h2>Build a scenario dataset</h2><p>Set the date range, then enter values directly or populate the grid from CSV.</p></div><div className="historical-title-actions"><span className="scenario-tag">{selected.name}</span><button aria-label="Close dataset builder" onClick={()=>setShowBuilder(false)}>×</button></div></div>
<div className="historical-controls"><label>Start date<input type="date" value={startDate} onChange={event=>{setStartDate(event.target.value);clearGeneratedGrid()}}/></label><label>End date<input type="date" value={endDate} onChange={event=>{setEndDate(event.target.value);clearGeneratedGrid()}}/></label><label>Interval<select value={interval} onChange={event=>{setInterval(event.target.value);clearGeneratedGrid()}}><option value="day">Days</option><option value="month">Months</option><option value="quarter">Quarters</option><option value="year">Years</option></select></label><PermissionButton operation="dataset.manage" className="primary" onClick={generateGrid}>Generate grid</PermissionButton></div>
<label className="dataset-description-field"><span>Description <em>(optional)</em></span><textarea value={datasetDescription} maxLength={1000} placeholder="Describe the dataset purpose, source, and assumptions" onChange={event=>setDatasetDescription(event.target.value)}/><small>{datasetDescription.length}/1000 characters</small></label>
{dates.length>0&&<><div className="historical-toolbar"><div><strong>{dates.length} periods</strong><span>{kpis.length} KPI columns · Paste ranges from Excel directly into the grid</span></div><div><input ref={fileRef} className="file-input" type="file" accept=".csv,text/csv" onChange={event=>{const file=event.target.files?.[0];if(file)uploadCsv(file);event.currentTarget.value=''}}/><PermissionButton operation="dataset.manage" className="random-data" onClick={loadRandomData}>Load random data</PermissionButton><button onClick={downloadTemplate}>Download CSV template</button><PermissionButton operation="dataset.manage" onClick={()=>fileRef.current?.click()}>Upload CSV</PermissionButton></div></div>
<div className="historical-grid-wrap"><table className="historical-grid"><thead><tr><th className="row-number">#</th><th className="date-column">Date</th>{kpis.map(kpi=><th key={kpi.id} className={selected.mapping.y_kpis.some(item=>item.id===kpi.id)?'target':''}><span>{selected.mapping.y_kpis.some(item=>item.id===kpi.id)?'Y':'X'}</span><strong>{kpi.name}</strong><small>{kpi.code} · {kpi.unit}</small></th>)}</tr></thead><tbody>{dates.map((date,rowIndex)=><tr key={date}><td className="row-number">{rowIndex+1}</td><td className="date-column">{date}</td>{kpis.map((kpi,columnIndex)=><td key={kpi.id}><input aria-label={`${date} ${kpi.name}`} inputMode="decimal" value={grid[date]?.[kpi.id]||''} onChange={event=>setCell(date,kpi.id,event.target.value)} onPaste={event=>pasteCells(event,rowIndex,columnIndex)}/></td>)}</tr>)}</tbody></table></div>
<div className="historical-save">{dataError?<p className="error-text">{dataError}</p>:saved?<p className="success-text">{saved}</p>:<p>All cells are required and must contain numeric values.</p>}<PermissionButton operation="dataset.manage" className="primary" disabled={saving} onClick={saveDataset}>{saving?'Saving…':'Save historical dataset'}</PermissionButton></div></>}
</section>}
{mappingPreview&&<div className="mapping-preview-overlay" role="presentation" onMouseDown={event=>{if(event.target===event.currentTarget)setMappingPreview(null)}}><section className="mapping-preview" role="dialog" aria-modal="true" aria-labelledby="mapping-preview-title"><BrandStrip/>
<div className="data-variable-title"><div><span>KPI MAPPING</span><h2 id="mapping-preview-title">{mappingPreview.mapping.name}</h2><p>{mappingPreview.name} · Mapping version {mappingPreview.mapping.version}</p></div><button aria-label="Close KPI mapping" onClick={()=>setMappingPreview(null)}>×</button></div>
<div className="data-variable-grid">{([['x','X','Input / Predictor',mappingPreview.mapping.x_kpis],['y','Y','Output / Prediction',mappingPreview.mapping.y_kpis]] as const).map(([kind,letter,title,kpis])=><section className={`data-variable-panel ${kind}`} key={kind}>
<div className="data-variable-head"><span>{letter}</span><div><h3>{title}</h3><p>{kind==='x'?'Variables used to predict the outcome.':'Variables the scenario will predict.'}</p></div><strong>{kpis.length}</strong></div>
<div className="data-variable-list">{kpis.length?kpis.map(kpi=><article className="data-variable-item" key={kpi.id}><span>{kpi.name.split(' ').map(word=>word[0]).join('').slice(0,2).toUpperCase()}</span><div><strong>{kpi.name}</strong><small>{kpi.code} · {kpi.unit||kpi.data_type}</small></div></article>):<p>No {letter} variables in this mapping.</p>}</div>
</section>)}</div>
</section></div>}
{edaDataset && selected?.id === edaDataset.scenario_definition_id && <DatasetEda key={edaDataset.id} dataset={edaDataset} kpis={kpis} onClose={()=>setEdaDataset(null)}/>}
</main>
}

function AdminSettingsPage({dataMode,onModeChange}:{dataMode:DataMode;onModeChange:(mode:DataMode)=>void}){
  return <main id="admin-settings">
<Breadcrumbs/>
<header><div><h1>Admin settings</h1><p className="subtitle">Manage project-level administration and access controls.</p></div></header>
<DatabaseSettings/>
<section className="database-selector"><div><span>ACTIVE DATA SOURCE</span><h2>Database mode</h2><p>Switch the entire workspace between the primary application database and the isolated demo SQLite database.</p></div><div className="mode-switch" role="group" aria-label="Database mode"><button className={dataMode==='primary'?'active':''} onClick={()=>onModeChange('primary')}><strong>Primary</strong><small>SQLite now, PostgreSQL after migration</small></button><button className={dataMode==='demo'?'active':''} onClick={()=>onModeChange('demo')}><strong>Demo</strong><small>Dedicated SQLite · always isolated</small></button></div></section>
<section className="admin-note"><span>ⓘ</span><p>Demo mode always uses <strong>data/vizflow-demo.db</strong>. It will remain on SQLite when the primary database moves to PostgreSQL.</p></section>
</main>
}


function SimulationRunBuilder({id,name}:{id:string;name:string}){
  const [runName,setRunName]=React.useState(''),[distributionColumn,setDistributionColumn]=React.useState<number|null>(null)
  React.useEffect(()=>{if(sessionStorage.getItem('open-simulation-run')===id){sessionStorage.removeItem('open-simulation-run');show()}},[id])
  const [description,setDescription]=React.useState('');const [open,setOpen]=React.useState(false),[dates,setDates]=React.useState<string[]>([]),[kpis,setKpis]=React.useState<KPI[]>([]),[cells,setCells]=React.useState<string[][]>([]),[runs,setRuns]=React.useState<{run_code:string;created_at:string;values:DatasetRow[]}[]>([]),[error,setError]=React.useState(''),[busy,setBusy]=React.useState(false),[saved,setSaved]=React.useState('')
  async function show(){setOpen(true);setBusy(true);setError('');setSaved('');try{const response=await fetch(`/api/v1/simulations/${id}/input-runs`,{headers});const body=await response.json();if(!response.ok){setError(body.detail?.code==='configure_periods_first'?'Set Number of periods in the simulation configuration before adding a run.':'Unable to load run inputs.');setDates([]);return}setDates(body.dates);setKpis(body.x_kpis);setRuns(body.items);setCells(body.dates.map(()=>body.x_kpis.map(()=>'')))}catch{setError('Unable to reach the server.')}finally{setBusy(false)}}
  function paste(event:React.ClipboardEvent<HTMLInputElement>,row:number,column:number){const text=event.clipboardData.getData('text');if(!text.includes('\t')&&!text.includes('\n'))return;event.preventDefault();const pasted=text.replace(/\r/g,'').replace(/\n$/,'').split('\n').map(line=>line.split('\t'));setCells(current=>{const next=current.map(line=>[...line]);pasted.forEach((line,r)=>line.forEach((value,c)=>{if(row+r<dates.length&&column+c<kpis.length)next[row+r][column+c]=value.trim()}));return next})}
  async function save(){if(!description.trim()){setError('Description is required.');return}if(cells.some(row=>row.some(value=>!value.trim()||!Number.isFinite(Number(value))))){setError('Enter a valid numeric value in every predictor cell.');return}setBusy(true);setError('');try{const response=await fetch(`/api/v1/simulations/${id}/input-runs`,{method:'POST',headers,body:JSON.stringify({name:runName.trim(),description:description.trim(),values:dates.map((date,r)=>({date,...Object.fromEntries(kpis.map((kpi,c)=>[kpi.id,Number(cells[r][c])]))}))})});const body=await response.json();if(!response.ok){setError(body.detail?.message||'Unable to save run inputs. Check every cell and the current configuration.');return}setRuns(current=>[body,...current]);window.dispatchEvent(new Event('simulation-run-saved'));setSaved(`Saved ${body.run_code}`)}catch{setError('Unable to reach the server.')}finally{setBusy(false)}}
  return <><PermissionButton operation="input.manage" type="button" onClick={show}>Add simulation run</PermissionButton>{open&&<div className="dataset-explore-backdrop"><section className="dataset-explore-panel simulation-run-builder" role="dialog" aria-modal="true" aria-label="Add simulation run"><BrandStrip/><header><div><h2>Add simulation run · {name}</h2><p>{dates.length?`Predictor inputs · ${dates.length} periods · ${dates[0]} – ${dates.at(-1)}`:busy?'Loading predictor grid…':'Simulation setup required'}</p></div><PermissionButton operation="input.manage" aria-label="Close simulation run" onClick={()=>setOpen(false)}>×</PermissionButton></header><p>Paste a block from Excel. Use Tab, Enter and arrow keys to move between cells. Dates are generated automatically.</p>{error&&<p className="error-text" role="alert">{error}</p>}{!busy&&!dates.length&&<div className="run-setup-required"><h3>Set the forecast horizon to generate your grid</h3><p>Save Number of periods for this simulation on Simulation Creation. The grid will then contain one row per period and one column per X predictor.</p><PermissionButton operation="input.manage" className="primary" onClick={()=>{sessionStorage.setItem('configure-simulation',id);sessionStorage.setItem('return-to-simulation-list','yes');location.hash='#simulation-creation'}}>Open this simulation’s configuration</PermissionButton><PermissionButton operation="input.manage" onClick={show}>Reload grid</PermissionButton></div>}{saved&&<p className="success-text" role="status">{saved}</p>}{dates.length>0&&<><div className="dataset-explore-scroll"><table><thead><tr><th>#</th><th>Date</th>{kpis.map(kpi=><th key={kpi.id}><PermissionButton operation="input.manage" className="predictor-distribution-trigger" title="Populate column using a statistical distribution" onClick={()=>setDistributionColumn(kpis.indexOf(kpi))}><span>X · Predictor</span>{kpi.name}<small>{kpi.unit} · Choose distribution</small></PermissionButton></th>)}</tr></thead><tbody>{dates.map((date,r)=><tr key={date}><th>{r+1}</th><th>{date}</th>{kpis.map((kpi,c)=><td key={kpi.id}><input data-run-row={r} data-run-col={c} aria-label={`${date} ${kpi.name}`} inputMode="decimal" value={cells[r]?.[c]||''} onChange={event=>setCells(current=>current.map((row,i)=>i===r?row.map((value,j)=>j===c?event.target.value:value):row))} onPaste={event=>paste(event,r,c)} onKeyDown={event=>{const move:Record<string,number[]>={ArrowDown:[1,0],Enter:[1,0],ArrowUp:[-1,0],ArrowLeft:[0,-1],ArrowRight:[0,1]};const delta=move[event.key];if(delta){const target=event.currentTarget.closest('table')?.querySelector<HTMLInputElement>(`input[data-run-row="${r+delta[0]}"][data-run-col="${c+delta[1]}"]`);if(target){event.preventDefault();target.focus();target.select()}}}}/></td>)}</tr>)}</tbody></table></div><label className="run-description">Simulation run name<input maxLength={200} value={runName} onChange={event=>setRunName(event.target.value)} placeholder="e.g. Base production outlook"/></label><label className="run-description">Run description (required)<textarea required maxLength={1000} value={description} onChange={event=>setDescription(event.target.value)} placeholder="Describe the purpose and assumptions of this run"/></label><div className="run-save-actions"><PermissionButton operation="input.manage" className="primary" disabled={busy||!kpis.length||!description.trim()} onClick={save}>{busy?'Saving…':'Save simulation run'}</PermissionButton></div></>}{runs.length>0&&<details className="saved-input-runs"><summary>Saved simulation runs ({runs.length})</summary>{runs.map(run=><div key={run.run_code}><PermissionButton operation="input.manage" onClick={()=>{setDates(run.values.map(row=>row.date));setCells(run.values.map(row=>kpis.map(kpi=>String(row[kpi.id]??''))));setSaved(`Loaded ${run.run_code}`)}}>{run.run_code}</PermissionButton><small>{new Date(run.created_at).toLocaleString()} · {run.values.length} periods</small></div>)}</details>}{distributionColumn!==null&&<DistributionPicker series={{simulationId:id,kpiId:kpis[distributionColumn].id,dates}} kpi={kpis[distributionColumn]} onClose={()=>setDistributionColumn(null)} onApply={sample=>{setCells(current=>current.map(row=>row.map((value,c)=>c===distributionColumn?String(sample()):value)));setSaved('')}}/>}</section></div>}</>
}

function SimulationConfiguration({id}:{id:string}){
  React.useEffect(()=>{if(sessionStorage.getItem('configure-simulation')===id){sessionStorage.removeItem('configure-simulation');show()}},[id])
  const [open,setOpen]=React.useState(false),[periods,setPeriods]=React.useState(''),[error,setError]=React.useState(''),[busy,setBusy]=React.useState(false)
  async function show(){setError('');setBusy(true);try{const response=await fetch('/api/v1/simulations',{headers});if(!response.ok)throw new Error();const item=(await response.json()).items.find((item:{id:string})=>item.id===id);setPeriods(item?.configuration?.number_of_periods?.toString()||'');setOpen(true)}catch{setError('Unable to load configuration.')}finally{setBusy(false)}}
  async function save(){if(!Number.isSafeInteger(Number(periods))||Number(periods)<1){setError('Enter a positive whole number of periods.');return}setBusy(true);setError('');try{const response=await fetch(`/api/v1/simulations/${id}/configuration`,{method:'PUT',headers,body:JSON.stringify({number_of_periods:Number(periods)})});if(!response.ok)throw new Error();setOpen(false);if(sessionStorage.getItem('return-to-simulation-list')==='yes'){sessionStorage.removeItem('return-to-simulation-list');sessionStorage.setItem('open-simulation-run',id);location.hash='#simulation-list'}}catch{setError('Unable to save configuration.')}finally{setBusy(false)}}
  return <><PermissionButton operation="simulation.manage" type="button" disabled={busy} onClick={show}>Configuration</PermissionButton>{!open&&error&&<small className="error-text">{error}</small>}{open&&<div className="simulation-dialog-backdrop"><section className="simulation-dialog" role="dialog" aria-modal="true" aria-label="Simulation configuration"><BrandStrip/><header><h2>Simulation configuration</h2><PermissionButton operation="simulation.manage" aria-label="Close configuration" onClick={()=>setOpen(false)}>×</PermissionButton></header><label>Number of periods<input type="number" min="1" step="1" value={periods} onChange={event=>setPeriods(event.target.value)}/><small>Uses the interval of the simulation dataset.</small></label>{error&&<p className="simulation-dialog-error">{error}</p>}<footer><PermissionButton operation="simulation.manage" onClick={()=>setOpen(false)}>Cancel</PermissionButton><PermissionButton operation="simulation.manage" className="primary" disabled={busy||!periods} onClick={save}>{busy?'Saving…':'Save configuration'}</PermissionButton></footer></section></div>}</>
}

function SimulationDatasetTools({dataset}:{dataset:SimulationDataset}){
  const [view,setView]=React.useState<'details'|'explore'|'eda'|null>(null)
  const x=dataset.mapping?.x_kpis||[],y=dataset.mapping?.y_kpis||[],kpis=[...x,...y]
  return <div className="dataset-tools" draggable={false} onDragStart={event=>event.stopPropagation()}>
    <div className="dataset-summary-trigger"><button type="button" onClick={()=>setView('details')}>Dataset details</button><section className="dataset-summary-tooltip" role="tooltip"><table><tbody><tr><th>Scenario</th><td>{dataset.scenario?.name||'Unavailable'}</td></tr><tr><th>Description</th><td>{dataset.scenario?.description||'—'}</td></tr><tr><th>KPI mapping</th><td>{dataset.mapping?.name||'Unavailable'}</td></tr></tbody></table></section></div>
    {view==='details'&&<div className="dataset-explore-backdrop"><section className="dataset-explore-panel" role="dialog" aria-modal="true" aria-label="Dataset details"><BrandStrip/><header><h2>{dataset.dataset_code} · Dataset details</h2><button aria-label="Close dataset details" onClick={()=>setView(null)}>×</button></header><div className="dataset-explore-scroll"><table><tbody>
        {([['Scenario',`${dataset.scenario?.name||'Unavailable'} · v${dataset.scenario?.version||'—'}`],['Scenario purpose',dataset.scenario?.description||'—'],['KPI mapping',`${dataset.mapping?.name||'Unavailable'} · v${dataset.mapping?.version||'—'}`],['Dataset purpose',dataset.description||'—'],['Coverage',`${dataset.start_date} – ${dataset.end_date}`],['Frequency / rows',`${dataset.interval} / ${dataset.row_count.toLocaleString()}`],['Variables',`${x.length} predictors · ${y.length} predictions`],['Source',dataset.source],['Created',new Date(dataset.created_at).toLocaleString()],['Dataset UUID',dataset.id]] as const).map(([label,value])=><tr key={label}><th>{label}</th><td>{value}</td></tr>)}
      </tbody></table><h4>Mapped KPIs</h4><table><thead><tr><th>Role</th><th>KPI</th><th>Unit / type</th></tr></thead><tbody>{kpis.map(kpi=><tr key={kpi.id}><td>{x.some(item=>item.id===kpi.id)?'X · Predictor':'Y · Prediction'}</td><td>{kpi.name}<small>{kpi.code}</small></td><td>{kpi.unit||'—'} / {kpi.data_type}</td></tr>)}</tbody></table></div></section></div>}
    <button type="button" onClick={()=>setView('explore')}>Explore dataset</button><button type="button" onClick={()=>setView('eda')}>Open EDA</button>
    {view==='explore'&&<div className="dataset-explore-backdrop"><section className="dataset-explore-panel" role="dialog" aria-modal="true" aria-label="Explore dataset"><BrandStrip/><header><div><h2>{dataset.dataset_code}</h2><p>{dataset.scenario?.name} · {dataset.row_count} rows · {x.length} X / {y.length} Y variables</p></div><button aria-label="Close dataset explorer" onClick={()=>setView(null)}>×</button></header><p>{dataset.description}</p><div className="dataset-explore-scroll"><table><thead><tr><th>Date</th>{kpis.map(kpi=><th key={kpi.id}><span>{x.some(item=>item.id===kpi.id)?'X · Predictor':'Y · Prediction'}</span>{kpi.name}<small>{kpi.unit||kpi.data_type}</small></th>)}</tr></thead><tbody>{dataset.values.map(row=><tr key={row.date}><th>{row.date}</th>{kpis.map(kpi=><td key={kpi.id}>{row[kpi.id]==null?'—':typeof row[kpi.id]==='number'?Number(row[kpi.id]).toLocaleString(undefined,{maximumFractionDigits:4}):String(row[kpi.id])}</td>)}</tr>)}</tbody></table></div></section></div>}
    {view==='eda'&&<DatasetEda dataset={dataset} kpis={kpis} sidePanel onClose={()=>setView(null)}/>}
  </div>
}

function SimulationCreationPage({config,site,process,plant,setSite,setProcess,setPlant}:{config:Config;site:string;process:string;plant:string;setSite:(value:string)=>void;setProcess:(value:string)=>void;setPlant:(value:string)=>void}){
  const [showArchived,setShowArchived]=React.useState(false)
  const [groups,setGroups]=React.useState<SimulationGroup[]>([]),[datasets,setDatasets]=React.useState<HistoricalDataset[]>([]),[showForm,setShowForm]=React.useState(false),[name,setName]=React.useState(''),[description,setDescription]=React.useState(''),[error,setError]=React.useState(''),[busy,setBusy]=React.useState(false),[dragging,setDragging]=React.useState(''),[pending,setPending]=React.useState<{group:SimulationGroup;dataset:HistoricalDataset}|null>(null),[simulationName,setSimulationName]=React.useState(''),[simulationDescription,setSimulationDescription]=React.useState('')
  const load=React.useCallback(async()=>{if(!site||!process||!plant)return;const query=new URLSearchParams({site,process,plant});const response=await fetch(`/api/v1/simulation-groups?${query}`,{headers});if(response.ok){const body=await response.json();setGroups(body.groups);setDatasets(body.datasets)}else setError('Unable to load simulation workspace.')},[site,process,plant])
  React.useEffect(()=>{load()},[load])
  async function createGroup(){if(!name.trim())return setError('Enter a simulation group name.');setBusy(true);setError('');const response=await fetch('/api/v1/simulation-groups',{method:'POST',headers,body:JSON.stringify({name:name.trim(),description:description.trim(),site,process,plant})});if(response.ok){const group=await response.json();setGroups(current=>[group,...current]);setName('');setDescription('');setShowForm(false)}else if(response.status===409)setError('A simulation group with this name already exists.');else setError('Unable to create simulation group.');setBusy(false)}
  async function archiveSimulation(simulation:SimulationItem){if(!window.confirm(`Archive simulation "${simulation.name}"? The simulation, dataset and saved runs will be retained.`))return;setBusy(true);setError('');try{const response=await fetch(`/api/v1/simulations/${simulation.id}/archive`,{method:'POST',headers});if(response.ok)setGroups(current=>current.map(group=>({...group,simulations:group.simulations.map(item=>item.id===simulation.id?{...item,is_archived:true}:item)})));else setError('Unable to archive the simulation. Please try again.')}catch{setError('Unable to reach the server. Please try again.')}finally{setBusy(false)}}
  function startDrag(event:React.DragEvent,dataset:HistoricalDataset){event.dataTransfer.setData('text/dataset-id',dataset.id);event.dataTransfer.effectAllowed='move';setDragging(dataset.id)}
  function dropDataset(event:React.DragEvent,group:SimulationGroup){event.preventDefault();const datasetId=event.dataTransfer.getData('text/dataset-id');const dataset=datasets.find(item=>item.id===datasetId);setDragging('');if(!dataset)return;setPending({group,dataset});setSimulationName(`Simulation ${group.simulations.length+1}`);setSimulationDescription('');setError('')}
  async function saveSimulation(){if(!pending||!simulationName.trim())return setError('Enter a simulation name.');setBusy(true);setError('');const response=await fetch('/api/v1/simulations',{method:'POST',headers,body:JSON.stringify({simulation_group_id:pending.group.id,historical_dataset_id:pending.dataset.id,name:simulationName.trim(),description:simulationDescription.trim()})});const body=await response.json();if(response.ok){setGroups(current=>current.map(item=>item.id===body.id?body:item));setPending(null)}else if(response.status===409&&body.detail?.code==='duplicate_simulation_name')setError('This simulation name already exists in the selected group.');else setError('Unable to add this dataset to the simulation group.');setBusy(false)}
  return <main id="simulation-creation">
<Breadcrumbs/>
<header><div><h1>Simulations Creation</h1><p className="subtitle">Build simulation groups and assign one dataset to every simulation.</p></div><PermissionButton operation="simulation.manage" className="primary" onClick={()=>setShowForm(value=>!value)}>{showForm?'Cancel':'Create simulation group'}</PermissionButton></header>
<section className="scenario-context">
<div><span>LIBRARY CONTEXT</span><strong>{site||'Site'} · {process||'Process'} · {plant||'Plant'}</strong></div>
<WorkspacePicker/><label>Site<select value={site} onChange={event=>setSite(event.target.value)}>{config.site.map(item=><option key={item.id} value={item.value}>{item.label}</option>)}</select></label>
<label>Process<select value={process} onChange={event=>setProcess(event.target.value)}>{config.process.map(item=><option key={item.id} value={item.value}>{item.label}</option>)}</select></label>
<label>Plant<select value={plant} onChange={event=>setPlant(event.target.value)}>{config.plant.map(item=><option key={item.id} value={item.value}>{item.label}</option>)}</select></label>
</section>
{showForm&&<section className="simulation-group-form"><label>Simulation group name<input value={name} maxLength={200} placeholder="e.g. Q1 production outlook" onChange={event=>setName(event.target.value)}/></label><label>Description<textarea value={description} maxLength={1000} placeholder="Describe the purpose of this simulation group" onChange={event=>setDescription(event.target.value)}/></label><PermissionButton operation="simulation.manage" className="primary" disabled={busy} onClick={createGroup}>{busy?'Creating…':'Create group'}</PermissionButton></section>}
{error&&!pending&&<p className="simulation-message error">{error}</p>}
<section className="simulation-builder">
<div className="simulation-dataset-pool"><div><span>AVAILABLE DATASETS</span><strong>{datasets.length}</strong></div><p>Drag a dataset into any group. A dataset can support multiple simulations.</p>{datasets.length?datasets.map(dataset=><article key={dataset.id} draggable onDragStart={event=>startDrag(event,dataset)} onDragEnd={()=>setDragging('')} className={dragging===dataset.id?'dragging':''}><span>▦</span><div><strong>{dataset.dataset_code}</strong><small>{dataset.description||'No description'}</small><small>{dataset.row_count} rows · {dataset.interval}</small><SimulationDatasetTools dataset={dataset as SimulationDataset}/></div></article>):<div className="dataset-pool-empty">No datasets exist for this library context.</div>}</div>
<div className="simulation-groups"><div className="simulation-groups-head"><div><span>SIMULATION GROUPS</span><h2>Group workspace</h2></div><label className="show-archived"><input type="checkbox" checked={showArchived} onChange={event=>setShowArchived(event.target.checked)}/> Show archived</label></div>{groups.length?groups.map(group=><article className={`simulation-group-card ${dragging?'drop-ready':''}`} key={group.id} onDragOver={event=>{event.preventDefault();event.dataTransfer.dropEffect='move'}} onDrop={event=>dropDataset(event,group)}><header><div><h3>{group.name}</h3><p>{group.description||'No description provided.'}</p></div><span>{group.simulations.length} simulation{group.simulations.length===1?'':'s'}</span></header><div className="simulation-lane">{group.simulations.filter(item=>showArchived||!item.is_archived).length?group.simulations.filter(item=>showArchived||!item.is_archived).map((simulation,index)=><div className="simulation-card" key={simulation.id}><span>{index+1}</span><div><strong>{simulation.name} {simulation.is_archived&&<span className="archived-badge">Archived</span>}</strong><small>{simulation.description||'No description'}</small><small>ID {simulation.id.slice(0,8)} · Dataset {simulation.dataset.dataset_code}</small><small>{simulation.dataset.row_count} rows · {simulation.dataset.start_date} – {simulation.dataset.end_date}</small><SimulationDatasetTools dataset={simulation.dataset as SimulationDataset}/>{!simulation.is_archived&&<><SimulationConfiguration id={simulation.id}/><SimulationRunBuilder id={simulation.id} name={simulation.name}/></>}</div>{!simulation.is_archived&&<PermissionButton operation="simulation.archive" className="simulation-archive" disabled={busy} aria-label={`Archive ${simulation.name}`} onClick={()=>archiveSimulation(simulation)}>Archive</PermissionButton>}</div>):<div className="simulation-dropzone"><strong>Drop a dataset here</strong><span>Add the simulation name and description before saving.</span></div>}</div></article>):<div className="simulation-empty"><strong>No simulation groups yet</strong><span>Create a group, then drag datasets into it to build one or more simulations.</span></div>}</div>
</section>
{pending&&<div className="simulation-dialog-backdrop" role="presentation"><section className="simulation-dialog" role="dialog" aria-modal="true" aria-labelledby="simulation-dialog-title"><BrandStrip/><header><div><span>NEW SIMULATION</span><h2 id="simulation-dialog-title">Add simulation to {pending.group.name}</h2></div><PermissionButton operation="simulation.manage" aria-label="Close simulation details" onClick={()=>{setPending(null);setError('')}}>×</PermissionButton></header><div className="simulation-dialog-dataset"><span>▦</span><div><strong>{pending.dataset.dataset_code}</strong><small>{pending.dataset.row_count} rows · {pending.dataset.interval}</small></div></div><label>Simulation name<input autoFocus value={simulationName} maxLength={200} placeholder="Enter a unique name within this group" onChange={event=>setSimulationName(event.target.value)}/><small>The same name may be used in another simulation group.</small></label><label>Description <em>(optional)</em><textarea value={simulationDescription} maxLength={1000} placeholder="Describe the simulation purpose and assumptions" onChange={event=>setSimulationDescription(event.target.value)}/><small>{simulationDescription.length}/1000 characters</small></label>{error&&<p className="simulation-dialog-error">{error}</p>}<footer><PermissionButton operation="simulation.manage" onClick={()=>{setPending(null);setError('')}}>Cancel</PermissionButton><PermissionButton operation="simulation.manage" className="primary" disabled={busy||!simulationName.trim()} onClick={saveSimulation}>{busy?'Saving…':'Add simulation'}</PermissionButton></footer></section></div>}
</main>
}

function SimulationListPage(){
  const [items,setItems]=React.useState<(SimulationItem & {input_runs:{id:string;run_code:string;name:string;description:string;number_of_periods:number;interval:string;created_at:string;values:DatasetRow[]}[];group_name:string;group_description:string;site:string;process:string;plant:string})[]>([]),[loading,setLoading]=React.useState(true),[error,setError]=React.useState('')
  React.useEffect(()=>{const controller=new AbortController();const load=()=>fetch('/api/v1/simulations',{headers,signal:controller.signal}).then(async response=>{if(!response.ok)throw new Error();setItems((await response.json()).items)}).catch(()=>{if(!controller.signal.aborted)setError('Unable to load simulations.')}).finally(()=>{if(!controller.signal.aborted)setLoading(false)});load();window.addEventListener('simulation-run-saved',load);return()=>{controller.abort();window.removeEventListener('simulation-run-saved',load)}},[])
  return <main id="simulation-list"><Breadcrumbs/><header><div><h1>Simulation List</h1><p className="subtitle">All simulations and their associated groups, scenarios and KPI mappings.</p></div><a className="primary" href="#simulation-creation">Create simulations</a></header>{error&&<p className="error-text">{error}</p>}<section className="simulation-list-table"><div className="simulation-list-count">{loading?'Loading simulations…':`${items.length} simulations`}</div><div className="simulation-list-scroll"><table><thead><tr><th>Simulation</th><th>Simulation group</th><th>Scenario</th><th>KPI mapping</th><th>Dataset</th><th>Library context</th><th>Created / edited</th></tr></thead><tbody>{items.map(item=>{const dataset=item.dataset as SimulationDataset;return <React.Fragment key={item.id}><tr><td><strong>{item.name} {item.is_archived&&<span className="archived-badge">Archived</span>}</strong>{!item.is_archived&&<SimulationRunBuilder id={item.id} name={item.name}/>}<p>{item.description||'No description'}</p><small title={item.id}>UUID {item.id}</small></td><td><strong>{item.group_name}</strong><p>{item.group_description||'—'}</p></td><td><strong>{dataset.scenario?.name||'—'}</strong><p>{dataset.scenario?.description||'—'}</p><small>Version {dataset.scenario?.version||'—'}</small></td><td><strong>{dataset.mapping?.name||'—'}</strong><p>{dataset.mapping?.description||'—'}</p><small>Version {dataset.mapping?.version||'—'}</small></td><td><strong>{dataset.dataset_code}</strong><p>{dataset.row_count} rows · {dataset.interval}</p><SimulationDatasetTools dataset={dataset}/></td><td>{item.site}<p>{item.process} · {item.plant}</p></td><td><small>Created {new Date(item.created_at).toLocaleString()}</small><p>Edited {new Date(item.edited_at).toLocaleString()}</p></td></tr><tr className="simulation-run-list-row"><td colSpan={7}><details><summary>Simulation runs ({item.input_runs?.length||0})</summary>{item.input_runs?.length?<table><thead><tr><th>Run ID</th><th>Description</th><th>Periods</th><th>Date range</th><th>Created</th></tr></thead><tbody>{item.input_runs.map(run=><tr key={run.id}><td><strong>{run.name||run.run_code}</strong><small>{run.run_code}</small><SimulationRunDataPanel run={run} dataset={dataset} simulationName={item.name} simulationId={item.id} archived={item.is_archived}/></td><td>{run.description||'No description (existing run)'}</td><td>{run.number_of_periods} · {run.interval}</td><td>{run.values[0]?.date} – {run.values.at(-1)?.date}</td><td>{new Date(run.created_at).toLocaleString()}</td></tr>)}</tbody></table>:<p>No simulation runs saved yet.</p>}</details></td></tr></React.Fragment>})}{!loading&&!items.length&&!error&&<tr><td colSpan={7}>No simulations have been created yet.</td></tr>}</tbody></table></div></section></main>
}

function WorkbookPage(){
  const stages=[
    {label:'FOUNDATION',title:'KPI setup',tone:'blue',items:[{name:'KPI configuration',detail:'Categories, units and limits',href:'#data',icon:'⚙'},{name:'KPI library',detail:'Context-specific KPI catalogue',href:'#library',icon:'≡'},{name:'KPI mapping',detail:'Predictors and predictions',href:'#mapping',icon:'⇄'}]},
    {label:'SCENARIO',title:'Scenario workspace',tone:'purple',items:[{name:'Scenario builder',detail:'Compose versioned scenarios',href:'#scenario-creation',icon:'◆'},{name:'Scenario data manager',detail:'Create and analyse datasets',href:'#data-creation',icon:'▦'}]},
    {label:'SIMULATION',title:'Simulation workspace',tone:'green',items:[{name:'Simulation creation',detail:'Groups, simulations and datasets',href:'#simulation-creation',icon:'⌁'},{name:'Simulation data management',detail:'Prepare simulation-ready inputs',href:'#simulation-list',icon:'▤'},{name:'Simulation run',detail:'Execute and monitor forecasts',href:'#simulation-list',icon:'▶'}]},
  ]
  return <main id="workbook"><Breadcrumbs/><header><div><h1>Workbook</h1><p className="subtitle">Follow the complete planning workflow from KPI setup through simulation execution.</p></div></header><section className="workbook-flow" aria-label="Planning workflow">{stages.map((stage,index)=><React.Fragment key={stage.label}><article className={`workbook-stage ${stage.tone}`}><header><span>{stage.label}</span><h2>{stage.title}</h2></header><div className="workbook-stage-items">{stage.items.map((item,itemIndex)=>{const content=<><span className="workbook-item-icon">{item.icon}</span><div><strong>{item.name}</strong><small>{item.detail}</small></div><b>{itemIndex+1}</b></>;return item.href?<AccessLink key={item.name} href={item.href}>{content}</AccessLink>:<div className="workbook-item upcoming" key={item.name}>{content}</div>})}</div></article>{index<stages.length-1&&<div className="workbook-connector" aria-hidden="true"><span></span><b>›</b></div>}</React.Fragment>)}</section><section className="workbook-legend"><div><span className="legend-dot ready"></span><strong>Available now</strong><small>Open a workflow step directly from the workbook.</small></div><div><span className="legend-dot upcoming"></span><strong>Planned step</strong><small>Reserved in the workflow for upcoming functionality.</small></div></section></main>
}

function DemoSetupPage({onLoaded}:{onLoaded:()=>void}){
  const [status,setStatus]=React.useState<DemoStatus|null>(null),[busy,setBusy]=React.useState(false),[message,setMessage]=React.useState(''),[error,setError]=React.useState('')
  const load=React.useCallback(async()=>{const response=await fetch('/api/v1/demo/status',{headers});if(response.ok)setStatus(await response.json())},[])
  React.useEffect(()=>{load()},[load])
  async function recreate(){if(!window.confirm('Delete existing demo data and recreate the complete demo dataset?'))return;setBusy(true);setError('');setMessage('');const response=await fetch('/api/v1/demo/recreate',{method:'POST',headers});if(response.ok){setStatus(await response.json());setMessage('Demo data was recreated successfully.')}else setError('Unable to recreate demo data.');setBusy(false)}
  async function remove(){if(!window.confirm('Delete all data from the isolated demo database?'))return;setBusy(true);setError('');setMessage('');const response=await fetch('/api/v1/demo/data',{method:'DELETE',headers});if(response.ok){setStatus(await response.json());setMessage('All demo data was deleted.')}else setError('Unable to delete demo data.');setBusy(false)}
  return <main id="demo-setup">
<Breadcrumbs/>
<header><div><h1>Demo setup</h1><p className="subtitle">Create a complete, isolated simulation dataset without changing primary data.</p></div></header>
<PublicDemoLoader busy={busy} onBusy={setBusy} onLoaded={()=>{load();onLoaded()}}/>
<section className="demo-database"><div className="demo-db-head"><div><span>ISOLATED DATABASE</span><h2>Demo SQLite</h2><p>{status?.path||'data/vizflow-demo.db'}</p></div><strong>{status?.database||'SQLite'}</strong></div><div className="demo-stats"><div><strong>{status?.kpis??'—'}</strong><span>KPIs</span></div><div><strong>{status?.mappings??'—'}</strong><span>KPI mappings</span></div><div><strong>{status?.scenarios??'—'}</strong><span>Scenarios</span></div><div><strong>{status?.data_rows??status?.observations??'—'}</strong><span>Historical rows</span></div><div><strong>{status?.historical_datasets??'—'}</strong><span>Datasets</span></div><div><strong>{status?.simulations??'—'}</strong><span>Simulations</span></div><div><strong>{status?.input_runs??'—'}</strong><span>Input runs</span></div></div><div className="demo-contents"><h3>Recreate includes</h3><span>KPI configuration</span><span>KPI Library</span><span>KPI mapping</span><span>Scenario</span><span>Data creation history</span></div>{message&&<div className="simulation-success">{message}</div>}{error&&<div className="config-error">{error}</div>}<div className="demo-actions"><button className="danger" disabled={busy} onClick={remove}>Delete demo data</button><button className="primary" disabled={busy} onClick={recreate}>{busy?'Working…':'Delete & recreate demo data'}</button></div></section>
</main>
}

function App(){const can=useCan();const {user:identity}=useAuth();const contextVersion=JSON.stringify([identity?.contexts,identity?.workspaces]);const route=()=>location.hash==='#practical-guide'?'practical-guide':location.hash==='#user-management'?'user-management':location.hash==='#solution-overview'?'solution-overview':location.hash==='#user-guide'?'user-guide':location.hash==='#simulation-list'?'simulation-list':location.hash==='#workbook'?'workbook':location.hash==='#data'?'data':location.hash==='#mapping'?'mapping':location.hash==='#scenario-creation'?'scenario':location.hash==='#data-creation'?'data-creation':location.hash==='#simulation-creation'?'simulation-creation':location.hash==='#admin-settings'?'admin':location.hash==='#demo-setup'?'demo-setup':location.hash==='#library'?'library':'workbook';const [page,setPage]=React.useState(route()),[workspace,setWorkspace]=React.useState(sessionStorage.getItem('vizflow-workspace')??localStorage.getItem('vizflow-workspace')??''),[site,setSite]=React.useState(''),[process,setProcess]=React.useState(''),[plant,setPlant]=React.useState(''),[dataMode,setDataMode]=React.useState<DataMode>(initialDataMode);const {config:allConfig,reload:loadConfig,invalidate:invalidateConfig}=useDatabaseConfig(dataMode,contextVersion,emptyConfig);const sourceContexts=React.useRef<Partial<Record<DataMode,{workspace:string;site:string;process:string;plant:string}>>>({});const permitted=allConfig.allowed_contexts?.filter(c=>c.workspace===workspace);const config:Config={...allConfig,allowed_contexts:permitted,site:permitted?allConfig.site.filter(o=>permitted.some(c=>c.site===o.value)):allConfig.site,process:permitted?allConfig.process.filter(o=>permitted.some(c=>c.site===site&&c.process===o.value)):allConfig.process,plant:permitted?allConfig.plant.filter(o=>permitted.some(c=>c.site===site&&c.process===process&&c.plant===o.value)):allConfig.plant};React.useEffect(()=>{if(!allConfig.workspace.length)return;if(!allConfig.workspace.some(o=>o.value===workspace)){const first=allConfig.workspace.find(o=>o.value==='Production')?.value||allConfig.workspace[0]?.value||'';localStorage.setItem('vizflow-workspace',first);sessionStorage.setItem('vizflow-workspace',first);setWorkspace(first)}},[allConfig,workspace]);React.useEffect(()=>{sessionStorage.setItem('vizflow-workspace',workspace)},[workspace]);React.useEffect(()=>{if(permitted){const chosen=permitted.find(c=>c.site===site&&c.process===process&&c.plant===plant)||permitted.find(c=>c.site===site&&c.process===process)||permitted.find(c=>c.site===site)||permitted[0];setSite(chosen?.site||'');setProcess(chosen?.process||'');setPlant(chosen?.plant||'')}},[allConfig,workspace,site,process,plant]);React.useEffect(()=>{const changed=()=>setPage(route());addEventListener('hashchange',changed);return()=>removeEventListener('hashchange',changed)},[]);React.useEffect(()=>{if(!config.site.some(o=>o.value===site)&&config.site[0])setSite(config.site.find(item=>item.value==='VJNR')?.value||config.site[0].value);if(!config.process.some(o=>o.value===process)&&config.process[0])setProcess(config.process.find(item=>item.value==='Hot Rolling')?.value||config.process[0].value);if(!config.plant.some(o=>o.value===plant)&&config.plant[0])setPlant(config.plant.find(item=>item.value==='HSM-2')?.value||config.plant[0].value)},[config,site,process,plant]);function changeWorkspace(value:string){localStorage.setItem('vizflow-workspace',value);sessionStorage.setItem('vizflow-workspace',value);setWorkspace(value);setSite('');setProcess('');setPlant('')}function changeDataMode(mode:DataMode){if(mode===dataMode)return;sourceContexts.current[dataMode]={workspace,site,process,plant};const previous=sourceContexts.current[mode];invalidateConfig();headers['X-Data-Mode']=mode;localStorage.setItem('vizflow-data-mode',mode);if(previous){setWorkspace(previous.workspace);sessionStorage.setItem('vizflow-workspace',previous.workspace);localStorage.setItem('vizflow-workspace',previous.workspace)}setSite(previous?.site||'');setProcess(previous?.process||'');setPlant(previous?.plant||'');setDataMode(mode)}let content:React.ReactNode;if(page==='user-management')content=<UserManagement/>;else if(page==='practical-guide')content=<PracticalGuide/>;else if(page==='solution-overview')content=<SolutionOverview/>;else if(page==='user-guide')content=<UserGuide/>;else if(page==='simulation-list')content=<SimulationListPage/>;else if(page==='workbook')content=<WorkbookPage/>;else if(page==='data')content=<ConfigPage config={allConfig} reload={loadConfig}/>;else if(page==='mapping')content=<MappingPage config={config} site={site} process={process} plant={plant} setSite={setSite} setProcess={setProcess} setPlant={setPlant}/>;else if(page==='scenario')content=<ScenarioCreationPage config={config} site={site} process={process} plant={plant} setSite={setSite} setProcess={setProcess} setPlant={setPlant}/>;else if(page==='data-creation')content=<DataCreationPage config={config} site={site} process={process} plant={plant} setSite={setSite} setProcess={setProcess} setPlant={setPlant}/>;else if(page==='simulation-creation')content=<SimulationCreationPage config={config} site={site} process={process} plant={plant} setSite={setSite} setProcess={setProcess} setPlant={setPlant}/>;else if(page==='admin')content=<AdminSettingsPage dataMode={dataMode} onModeChange={changeDataMode}/>;else if(page==='demo-setup')content=<DemoSetupPage onLoaded={loadConfig}/>;else content=<>
<ScopePicker config={config} site={site} process={process} plant={plant} setSite={setSite} setProcess={setProcess} setPlant={setPlant}/>
<LibraryPage config={config} site={site} process={process} plant={plant}/>
</>;if(config.allowed_contexts?.length===0&&['library','mapping','scenario','data-creation','simulation-creation'].includes(page))content=<main><Breadcrumbs/><section className="access-denied"><h1>No library context available</h1><p>Ask your administrator to assign site, process or plant access in User Management. If access is already assigned, a library must first exist for that context in this workspace.</p><a href="#workbook">Return to Workbook</a></section></main>;const required:Record<string,string>={workbook:'workbook.view','user-guide':'guide.view','solution-overview':'guide.view','practical-guide':'guide.view',data:'configuration.view',library:'library.view',mapping:'mapping.view',scenario:'scenario.view','data-creation':'dataset.view','simulation-creation':'simulation.view','simulation-list':'simulation.view',admin:'admin.settings','demo-setup':'demo.manage','user-management':'users.manage'};if(!can(required[page]||'workbook.view'))content=<main><section className="access-denied"><h1>Access not assigned</h1><p>Ask your administrator to add the required operation to one of your groups.</p><a href="#workbook">Return to Workbook</a></section></main>;return <WorkspaceContext.Provider value={{workspace,options:allConfig.workspace,setWorkspace:changeWorkspace}}><div className={`app-shell ${page==='library'?'has-scope':''}`}>
<Navigation page={page}/><React.Fragment key={workspace+page+dataMode}>{content}</React.Fragment></div></WorkspaceContext.Provider>}
ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode>
<AuthProvider><App/></AuthProvider>
</React.StrictMode>)
