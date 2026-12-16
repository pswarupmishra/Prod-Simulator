import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {PublicDemoLoader} from './PublicDemoLoader'
vi.mock('./Access',()=>({apiFetch:(...args:Parameters<typeof fetch>)=>fetch(...args),PermissionButton:({operation,...props}:any)=><button {...props}/>}))
afterEach(()=>{cleanup();vi.restoreAllMocks()})
it('offers a distinct additive loader and reports the complete catalogue',async()=>{
 const request=vi.spyOn(globalThis,'fetch').mockResolvedValue({ok:true,json:async()=>({added_scenarios:5,scenarios:5,mapping_count:5,kpis:30,datasets:15,groups:5,simulations:25,runs:100})} as Response)
 const onLoaded=vi.fn()
 render(<PublicDemoLoader busy={false} onBusy={()=>{}} onLoaded={onLoaded}/> )
 fireEvent.click(screen.getByRole('button',{name:'Load public-data examples'}))
 expect(await screen.findByRole('status')).toHaveProperty('textContent',expect.stringContaining('25 simulations and 100 named input runs'))
 expect(request.mock.calls[0][0]).toBe('/api/v1/demo/public-examples')
 expect(onLoaded).toHaveBeenCalledOnce()
})
it('loads the four-source catalogue independently from the steel pack',async()=>{
 const request=vi.spyOn(globalThis,'fetch').mockResolvedValue({ok:true,json:async()=>({added_scenarios:4,sources:4,scenarios:4,kpis:24,mapping_count:4,datasets:12,groups:4,simulations:20,runs:80})} as Response)
 render(<PublicDemoLoader busy={false} onBusy={()=>{}} onLoaded={()=>{}}/> )
 expect(screen.getByRole('link',{name:'Air quality outlook'}).getAttribute('href')).toContain('/501/')
 fireEvent.click(screen.getByRole('button',{name:'Load cross-industry demos'}))
 expect(await screen.findByRole('status')).toHaveProperty('textContent',expect.stringContaining('4 distinct public sources'))
 expect(request.mock.calls[0][0]).toBe('/api/v1/demo/public-operations')
})
