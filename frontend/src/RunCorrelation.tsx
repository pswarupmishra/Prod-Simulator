import type {DatasetRow} from './DatasetEda'
import './run-correlation.css'

type Kpi={id:string;name:string}
type Correlation={n:number;r:number|null}
export function correlationInference(historical:Correlation,simulation:Correlation,combined:Correlation){
 if(historical.r===null||simulation.r===null||combined.r===null)return {status:'unavailable',text:'Cannot assess preservation: a scope has insufficient numeric pairs or a constant variable. At least 3 varying pairs per scope are required.'}
 const difference=Math.abs(simulation.r-historical.r)
 const spread=Math.max(historical.r,simulation.r,combined.r)-Math.min(historical.r,simulation.r,combined.r)
 const reversal=historical.r*simulation.r<0&&Math.abs(historical.r)>=0.1&&Math.abs(simulation.r)>=0.1
 const status=reversal||spread>0.2?'review':'consistent'
 const figures=`Historical r = ${historical.r.toFixed(3)} (n = ${historical.n}); simulation r = ${simulation.r.toFixed(3)} (n = ${simulation.n}); all data r = ${combined.r.toFixed(3)} (n = ${combined.n}). Absolute historical–simulation change = ${difference.toFixed(3)}.`
 return {status,text:`${figures} ${reversal?'The relationship reverses direction; the preservation assumption is not supported by this descriptive check.':status==='review'?'Correlation differs across scopes beyond the 0.20 review tolerance; the preservation assumption needs review.':'The correlations are broadly consistent within the 0.20 review tolerance; this is descriptively consistent with the preservation assumption, not proof.'}${Math.min(historical.n,simulation.n)<30?' Fewer than 30 paired observations in one scope make this comparison particularly sensitive to individual values.':''}`}
}
export function pearson(pairs:[unknown,unknown][]){
 const valid=pairs.filter((p):p is [number,number]=>p.every(v=>typeof v==='number'&&Number.isFinite(v)))
 const n=valid.length
 if(n<3)return {n,r:null}
 const mx=valid.reduce((s,p)=>s+p[0],0)/n,my=valid.reduce((s,p)=>s+p[1],0)/n
 let xx=0,yy=0,xy=0
 for(const [x,y] of valid){xx+=(x-mx)**2;yy+=(y-my)**2;xy+=(x-mx)*(y-my)}
 return {n,r:xx&&yy?Math.max(-1,Math.min(1,xy/Math.sqrt(xx*yy))):null}
}
export function RunCorrelation({history,inputs,predictions,x,y,code}:{history:DatasetRow[];inputs:DatasetRow[];predictions?:{date:string;[key:string]:unknown}[];x:Kpi[];y:Kpi[];code?:string}){
 const lookup=new Map(predictions?.map(row=>[row.date,row]))
 const pairs=x.flatMap(a=>y.map(b=>{
  const historical:[unknown,unknown][]=history.map(row=>[row[a.id],row[b.id]])
  const simulated:[unknown,unknown][]=inputs.map(row=>{const value=lookup.get(row.date)?.[b.id];return [row[a.id],value&&typeof value==='object'&&'median' in value?value.median:undefined]})
  const results=[pearson([...historical,...simulated]),pearson(historical),pearson(simulated)]
  return {a,b,results,inference:correlationInference(results[1],results[2],results[0])}
 }))
 if(!pairs.length)return null
 return <section className="run-correlation" aria-label="X–Y correlation"><h3>X–Y correlation <small>Pearson r · −1 to +1</small></h3><p>Historical uses actual Y; simulation uses predicted median (P50). All data combines both. {code?`Prediction: ${code}.`:'Save a prediction to calculate simulation and combined correlations.'} Correlation does not establish causation.</p><div className="run-correlation-scroll"><table><thead><tr><th>Data scope</th>{pairs.map(({a,b})=><th key={`${a.id}-${b.id}`}>{a.name}<span>→ {b.name}</span></th>)}</tr></thead><tbody>{['All data','Historical data','Simulation data'].map((scope,index)=><tr key={scope}><th><span className={`correlation-label scope-${index}`}>{scope}</span></th>{pairs.map(({a,b,results})=>{
 const result=results[index]
 const pending=index!==1&&!predictions
 return <td key={`${a.id}-${b.id}`} title={pending?'No saved prediction selected':result.r===null?'Requires at least 3 numeric pairs and non-constant X and Y':`${result.n} paired observations`}><strong>{pending?'Awaiting prediction':result.r===null?'N/A':result.r.toFixed(3)}</strong><small>{pending?'Prediction required':`n = ${result.n}`}</small></td>
 })}</tr>)}</tbody></table></div><p>Pairwise complete numeric observations only; at least 3 pairs and variation in both variables are required. This summary is independent of the grid’s data-source filter.</p>
 <aside className="correlation-inference" aria-label="Correlation note and inference"><h4>Note and inference</h4><p><strong>Hypothesis:</strong> Each X–Y relationship is assumed to be preserved across historical, simulation and all-data scopes.</p><p><strong>Assessment:</strong> {predictions?`${pairs.filter(pair=>pair.inference.status==='consistent').length} of ${pairs.length} pairs are descriptively consistent; ${pairs.filter(pair=>pair.inference.status==='review').length} need review; ${pairs.filter(pair=>pair.inference.status==='unavailable').length} cannot be assessed.`:'Awaiting a saved prediction. Historical correlations alone cannot assess preservation.'}</p>
 {predictions&&<ul>{pairs.map(({a,b,inference})=><li key={`${a.id}-${b.id}`}><strong>{a.name} → {b.name}</strong><span className={`inference-status ${inference.status}`}>{inference.status==='review'?'Review':inference.status==='consistent'?'Broadly consistent':'Not assessable'}</span><p>{inference.text}</p></li>)}</ul>}
 <p><strong>Method note:</strong> Deterministic descriptive screening, not a statistical hypothesis test. A maximum cross-scope difference of 0.20 in r is a review rule, not a validated business threshold. Opposite signs are flagged when both |r| ≥ 0.10; smaller correlations are near zero. Pooled all-data correlation may mask differences and is not independent validation. Trends, seasonality, sample size and changed operating ranges can affect results. Simulation Y values are model estimates, not observed outcomes.</p><p><strong>Management action:</strong> Review flagged KPI pairs, planned X ranges and operating assumptions before relying on forecasts; validate against actual outcomes when available.</p></aside></section>
}
