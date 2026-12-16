import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {WorkspaceContext,WorkspacePicker,WorkspaceBadge} from './Workspace'
import {apiFetch} from './Access'
afterEach(()=>{cleanup();localStorage.clear();sessionStorage.clear();vi.unstubAllGlobals()})
it('shows assigned workspaces, changes selection, and labels the account header',()=>{
 const change=vi.fn()
 render(<WorkspaceContext.Provider value={{workspace:'Production',options:[{id:'p',value:'Production',label:'Production'},{id:'q',value:'Quality',label:'Quality'}],setWorkspace:change}}><WorkspacePicker/><WorkspaceBadge/></WorkspaceContext.Provider>)
 expect(screen.getAllByRole('option')).toHaveLength(2)
 fireEvent.change(screen.getByLabelText('Library workspace'),{target:{value:'Quality'}})
 expect(change).toHaveBeenCalledWith('Quality')
 expect(screen.getByTitle('Active workspace').textContent).toBe('Production')
})
it('passes active workspace on API requests without replacing database selection',async()=>{
 localStorage.setItem('vizflow-workspace','Quality')
 sessionStorage.setItem('vizflow-workspace','Quality')
 localStorage.setItem('vizflow-workspace','Production')
 const fetch=vi.fn(async()=>new Response('{}'))
 vi.stubGlobal('fetch',fetch)
 await apiFetch('/api/v1/kpis',{headers:{'X-Data-Mode':'demo'}})
 const headers=new Headers((fetch.mock.calls[0] as unknown as [string,RequestInit])[1].headers)
 expect(headers.get('X-Workspace')).toBe('Quality')
 expect(headers.get('X-Data-Mode')).toBe('demo')
})
it('uses the current database mode when a caller omits its header',async()=>{
 const fetch=vi.fn(async()=>new Response('{}'))
 vi.stubGlobal('fetch',fetch)
 localStorage.setItem('vizflow-data-mode','demo')
 await apiFetch('/api/v1/kpi-maps')
 localStorage.setItem('vizflow-data-mode','primary')
 await apiFetch('/api/v1/kpis')
 localStorage.setItem('vizflow-data-mode','demo')
 await apiFetch('/api/v1/scenario-definitions')
 expect(fetch.mock.calls.map(call=>new Headers((call as unknown as [string,RequestInit])[1].headers).get('X-Data-Mode'))).toEqual(['demo','primary','demo'])
})
