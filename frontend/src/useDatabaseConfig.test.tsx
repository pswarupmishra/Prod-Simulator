import {act,renderHook,waitFor} from '@testing-library/react'
import {expect,it,vi} from 'vitest'
import {useDatabaseConfig} from './useDatabaseConfig'
vi.mock('./Access',()=>({apiFetch:(...args:Parameters<typeof fetch>)=>fetch(...args)}))
const empty={site:[] as string[]}
it('clears previous source config and rejects late responses after round-trip switching',async()=>{
 const pending:{mode:string;resolve:(response:Response)=>void}[]=[]
 const fetchMock=vi.spyOn(globalThis,'fetch').mockImplementation((_url,init)=>new Promise(resolve=>pending.push({mode:new Headers(init?.headers).get('X-Data-Mode')!,resolve})))
 const {result,rerender,unmount}=renderHook(({mode}:{mode:'primary'|'demo'})=>useDatabaseConfig(mode,'identity',empty),{initialProps:{mode:'demo' as 'primary'|'demo'}})
 await act(async()=>pending[0].resolve(new Response(JSON.stringify({site:['PUBLIC-UCI']}))))
 expect(result.current.config.site).toEqual(['PUBLIC-UCI'])
 rerender({mode:'primary'})
 expect(result.current.config).toEqual(empty)
 rerender({mode:'demo'})
 await act(async()=>pending[2].resolve(new Response(JSON.stringify({site:['PUBLIC-UCI']}))))
 await act(async()=>pending[1].resolve(new Response(JSON.stringify({site:['PRIMARY-ONLY']}))))
 await waitFor(()=>expect(result.current.config.site).toEqual(['PUBLIC-UCI']))
 expect(pending.map(p=>p.mode)).toEqual(['demo','primary','demo'])
 unmount();fetchMock.mockRestore()
})
