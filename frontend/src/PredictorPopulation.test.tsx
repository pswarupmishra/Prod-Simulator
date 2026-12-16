import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {monteCarloPaths} from './PredictorPopulation'
import {DistributionPicker} from './DistributionPicker'
vi.mock('./Access',()=>({apiFetch:(...args:Parameters<typeof window.fetch>)=>window.fetch(...args)}))
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
const kpi={name:'Supply',unit:'MT',min_value:0,max_value:100,historical_values:[20,30,40]}
const series={simulationId:'sim',kpiId:'x',dates:['2026-01-01','2026-01-02']}
it('generates empirical MC paths and reports the true completed simulation count',async()=>{
 const progress=vi.fn()
 expect(await monteCarloPaths([10,20],3,250,progress,()=>false,()=>.25)).toEqual([10,10,10])
 expect(progress.mock.calls.map(call=>call[0])).toEqual([100,200,250])
 await expect(monteCarloPaths([],3,250,progress,()=>false)).rejects.toThrow('historical')
 await expect(monteCarloPaths([1],3,250,progress,()=>true)).rejects.toThrow('cancelled')
})
it('switches exclusive modes and applies AI values in date order',async()=>{
 const apply=vi.fn(),close=vi.fn()
 const fetch=vi.fn(async()=>new Response(JSON.stringify({dates:series.dates,values:[12,18]})))
 vi.stubGlobal('fetch',fetch)
 render(<DistributionPicker kpi={kpi} series={series} onApply={apply} onClose={close}/> )
 fireEvent.click(screen.getByLabelText('MC Simulation'))
 expect(screen.getByLabelText('Number of simulations')).toBeTruthy()
 fireEvent.click(screen.getByLabelText('Populate from Time Series Prediction'))
 expect((screen.getByLabelText('MC Simulation') as HTMLInputElement).checked).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'Predict and populate column'}))
 expect(screen.getByRole('progressbar').getAttribute('aria-valuenow')).toBeNull()
 await screen.findByRole('button',{name:'Predict and populate column'})
 expect(apply).toHaveBeenCalledOnce()
 const sample=apply.mock.calls[0][0]
 expect([sample(),sample()]).toEqual([12,18])
 expect(close).toHaveBeenCalledOnce()
})
