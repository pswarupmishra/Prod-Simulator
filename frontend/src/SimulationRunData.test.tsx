import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {SimulationRunDataPanel} from './SimulationRunData'

vi.mock('./Access',()=>({apiFetch:(...args:Parameters<typeof window.fetch>)=>window.fetch(...args),PermissionButton:({operation,...props}:{operation:string;[key:string]:unknown})=><button {...props}/>}))
vi.mock('./PredictionChart',()=>({PredictionChart:({code}:{code:string})=><div role="img" aria-label="Prediction chart">{code}</div>}))
const props={simulationId:'sim1',simulationName:'Production',run:{id:'run1',name:'Base',run_code:'SIMRUN-1',description:'Assumptions',values:[{date:'2026-01-03',x:8}]},dataset:{values:[{date:'2026-01-02',x:4,y:12}],mapping:{x_kpis:[{id:'x',name:'Supply',unit:'MT',data_type:'number'}],y_kpis:[{id:'y',name:'Production',unit:'MT',data_type:'number'}]}}}
const result={id:'pred1',prediction_code:'PRED-1',status:'complete',created_at:'2026-01-01T00:00:00Z',created_by:'planner',values:[{date:'2026-01-03',y:{min:10,median:15,max:20}}]}
afterEach(()=>{cleanup();vi.unstubAllGlobals();vi.restoreAllMocks();localStorage.clear()})

it('creates separate prediction runs and allows selecting earlier results in the Predictions tab',async()=>{
 const saved:typeof result[]=[]
 const fetch=vi.fn(async(url:RequestInfo|URL,init?:RequestInit)=>{
  if(init?.method==='POST'){
   const item=saved.length?{...result,id:'pred2',prediction_code:'PRED-2',values:[{date:'2026-01-03',y:{min:20,median:25,max:30}}]}:result
   saved.unshift(item);return new Response(JSON.stringify(item))
  }
  return new Response(JSON.stringify(String(url).endsWith('/predictions')?{items:saved}:saved.find(item=>String(url).endsWith(item.id))))
 })
 vi.stubGlobal('fetch',fetch)
 render(<SimulationRunDataPanel {...props}/>)
 fireEvent.click(screen.getByRole('button',{name:'Data'}))
 const button=screen.getByRole('button',{name:'Run prediction'})
 await waitFor(()=>expect((button as HTMLButtonElement).disabled).toBe(false))
 expect(screen.queryByText('Pending')).toBeNull()
 expect(screen.getByText('12')).toBeTruthy()
 fireEvent.click(button)
 expect(await screen.findByText('15')).toBeTruthy()
 expect(screen.getByRole('tab',{name:'Predictions (1)'}).getAttribute('aria-selected')).toBe('true')
 expect(screen.getByRole('columnheader',{name:'Min · P10'})).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'Rerun prediction'}))
 expect(await screen.findByText('25')).toBeTruthy()
 expect(screen.getAllByRole('option')).toHaveLength(2)
 fireEvent.change(screen.getByLabelText('Saved prediction run'),{target:{value:'pred1'}})
 expect(await screen.findByText('15')).toBeTruthy()
 expect(screen.queryByText('25')).toBeNull()
 const posts=fetch.mock.calls.filter(([,init])=>init?.method==='POST')
 expect(new Headers(posts[0][1]?.headers).get('Idempotency-Key')).not.toBe(new Headers(posts[1][1]?.headers).get('Idempotency-Key'))
 fireEvent.click(screen.getByRole('tab',{name:/^Data$/}))
 expect(screen.queryByText('15')).toBeNull()
 expect(screen.getByText('8')).toBeTruthy()
})

it('reloads saved prediction history without showing forecasts in the Data tab',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(url:RequestInfo|URL)=>new Response(JSON.stringify(String(url).endsWith('/predictions')?{items:[result]}:result))))
 render(<SimulationRunDataPanel {...props}/>)
 fireEvent.click(screen.getByRole('button',{name:'Data'}))
 fireEvent.click(await screen.findByRole('tab',{name:'Predictions (1)'}))
 expect(await screen.findByText('15')).toBeTruthy()
 expect((screen.getByRole('button',{name:'Rerun prediction'}) as HTMLButtonElement).disabled).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'Show prediction graph'}))
 expect(screen.getByRole('img',{name:'Prediction chart'})).toBeTruthy()
 expect(screen.queryByRole('table')).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'Show prediction data table'}))
 expect(screen.getByRole('table')).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'Close run data'}))
 fireEvent.click(screen.getByRole('button',{name:'Data'}))
 expect(screen.queryByText('15')).toBeNull()
})

it('keeps earlier predictions when rerunning fails',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(url:RequestInfo|URL,init?:RequestInit)=>new Response(JSON.stringify(init?.method==='POST'?{detail:'Model unavailable'}:String(url).endsWith('/predictions')?{items:[result]}:result),{status:init?.method==='POST'?503:200})))
 render(<SimulationRunDataPanel {...props}/>)
 fireEvent.click(screen.getByRole('button',{name:'Data'}))
 fireEvent.click(await screen.findByRole('tab',{name:'Predictions (1)'}))
 expect(await screen.findByText('15')).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'Rerun prediction'}))
 expect(await screen.findByRole('alert')).toHaveProperty('textContent',expect.stringContaining('Model unavailable'))
 expect(screen.getByText('15')).toBeTruthy()
 expect(screen.getAllByRole('option')).toHaveLength(1)
})

it('downloads a printable report for the selected saved prediction without rerunning it',async()=>{
 const fetch=vi.fn(async(url:RequestInfo|URL)=>String(url).endsWith('/report')?new Response('%PDF-1.7 sample',{headers:{'Content-Type':'application/pdf'}}):new Response(JSON.stringify(String(url).endsWith('/predictions')?{items:[result]}:result)))
 vi.stubGlobal('fetch',fetch)
 const createObjectURL=vi.fn(()=> 'blob:management-report')
 vi.stubGlobal('URL',class extends URL {static createObjectURL=createObjectURL;static revokeObjectURL=vi.fn()})
 const click=vi.spyOn(HTMLAnchorElement.prototype,'click').mockImplementation(()=>{})
 render(<SimulationRunDataPanel {...props}/>)
 fireEvent.click(screen.getByRole('button',{name:'Data'}))
 fireEvent.click(await screen.findByRole('tab',{name:'Predictions (1)'}))
 fireEvent.click(await screen.findByRole('button',{name:/^Report$/}))
 await waitFor(()=>expect(click).toHaveBeenCalledOnce())
 expect(createObjectURL).toHaveBeenCalledOnce()
 expect(fetch.mock.calls.some(([url])=>String(url).endsWith('/predictions/pred1/report'))).toBe(true)
})
