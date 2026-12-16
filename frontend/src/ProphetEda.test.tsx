import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {ProphetEda} from './ProphetEda'

const kpi={id:'k1',name:'Production',unit:'MT'}
const Chart=({label}:{label:string})=><div>{label}</div>
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})
it('requires a saved dataset',()=>{
 render(<ProphetEda kpi={kpi} Chart={Chart}/> )
 expect(screen.getByRole('heading',{name:'VizFlow AI · Trend & seasonality'})).toBeTruthy()
 expect(screen.queryByText(/Prophet/)).toBeNull()
 expect((screen.getByRole('button') as HTMLButtonElement).disabled).toBe(true)
})
it('requests analysis from the selected database and shows unsupported cycles',async()=>{
 localStorage.setItem('vizflow-data-mode','demo')
 const fetch=vi.fn(async(_input:RequestInfo|URL,_init?:RequestInit)=>new Response(JSON.stringify({observations:20,cadence_days:1,rows:[{date:'2024-01-01',actual:1,trend:1,fitted:1}],components:[{name:'daily',estimated:false,reason:'Timestamp spacing is too coarse for this cycle.'}]})))
 vi.stubGlobal('fetch',fetch)
 render(<ProphetEda datasetId="ds1" kpi={kpi} Chart={Chart}/> )
 fireEvent.click(screen.getByRole('button'))
 expect(await screen.findByText('Not estimated')).toBeTruthy()
 expect(new Headers(fetch.mock.calls[0][1]?.headers).get('X-Data-Mode')).toBe('demo')
})
it('shows server validation messages',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({detail:'At least eight observations required'}),{status:422})))
 render(<ProphetEda datasetId="ds1" kpi={kpi} Chart={Chart}/> )
 fireEvent.click(screen.getByRole('button'))
 expect(await screen.findByRole('alert')).toHaveProperty('textContent',expect.stringContaining('eight'))
})
