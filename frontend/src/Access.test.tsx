import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {AuthProvider,AccessLink,PermissionButton,LogoutButton} from './Access'
import {UserManagement} from './UserManagement'

const user={id:'admin',username:'superadmin',display_name:'Super Administrator',is_superadmin:true,is_active:true,must_change_password:false,directory_id:null,groups:[],group_ids:[],operations:['workbook.view','users.manage'],created_at:'2026-12-15',edited_at:'2026-12-15'}
const groups=[{id:'g1',name:'Readers',description:'Read library',operations:['library.view']},{id:'g2',name:'Planners',description:'Plan scenarios',operations:['scenario.view','scenario.manage']}]
const operations=[{key:'library.view',name:'View KPI library',description:'Read KPIs',section:'KPI setup'},{key:'scenario.view',name:'View scenarios',description:'Read scenarios',section:'Planning'}]
afterEach(()=>{cleanup();vi.unstubAllGlobals()})

it('logs out through the API and returns to sign in',async()=>{
 backend()
 render(<AuthProvider><LogoutButton/></AuthProvider>)
 fireEvent.click(await screen.findByRole('button',{name:'Logout'}))
 expect(await screen.findByRole('button',{name:'Sign in'})).toBeTruthy()
 expect(vi.mocked(window.fetch).mock.calls.some(([url,init])=>String(url).endsWith('/auth/logout')&&init?.method==='POST')).toBe(true)
})
function backend(identity=user){return vi.stubGlobal('fetch',vi.fn(async(url)=>new Response(JSON.stringify(String(url).endsWith('/auth/me')?identity:{users:[user],groups,operations,context_options:{site:['VJNR'],process:['Hot Rolling'],plant:['HSM-2'],workspace:['Production','Quality']}}),{status:200}))) }

it('hides unassigned navigation and mutation buttons',async()=>{
 backend({...user,is_superadmin:false,operations:['workbook.view']})
 render(<AuthProvider><AccessLink href="#workbook">Workbook</AccessLink><AccessLink href="#user-management">Users</AccessLink><PermissionButton operation="library.manage">Add KPI</PermissionButton></AuthProvider>)
 expect(await screen.findByText('Workbook')).toBeTruthy()
 expect(screen.queryByText('Users')).toBeNull();expect(screen.queryByText('Add KPI')).toBeNull()
})

it('requires group assignment and supports a user belonging to multiple groups',async()=>{
 backend()
 render(<AuthProvider><UserManagement/></AuthProvider>)
 fireEvent.click(await screen.findByRole('button',{name:'Add user'}))
 const save=screen.getByRole('button',{name:'Save user'}) as HTMLButtonElement
 expect(save.disabled).toBe(true)
 fireEvent.click(await screen.findByLabelText(/Readers/));fireEvent.click(screen.getByLabelText(/Planners/))
 expect(save.disabled).toBe(true)
 fireEvent.click(screen.getByRole('button',{name:'Add library context'}))
 fireEvent.change(screen.getByLabelText('Site'),{target:{value:'VJNR'}})
 fireEvent.click(screen.getByLabelText('Production'))
 expect(save.disabled).toBe(false)
 fireEvent.change(screen.getByLabelText('Username'),{target:{value:'planner'}})
 fireEvent.change(screen.getByLabelText('Display name'),{target:{value:'Planner'}})
 fireEvent.change(screen.getByLabelText(/^Initial password/),{target:{value:'Temporary-Password-2026'}})
 fireEvent.click(save)
 await waitFor(()=>expect(vi.mocked(window.fetch).mock.calls.some(([url,init])=>String(url).endsWith('/admin/users')&&JSON.parse(String(init?.body)).group_ids.length===2&&JSON.parse(String(init?.body)).contexts[0].site==='VJNR')).toBe(true))
})

it('lists available operations and allows selecting multiple group operations',async()=>{
 backend()
 render(<AuthProvider><UserManagement/></AuthProvider>)
 fireEvent.click(await screen.findByRole('tab',{name:'Groups'}));fireEvent.click(screen.getByRole('button',{name:'Create group'}))
 expect((screen.getByRole('button',{name:'Save group'}) as HTMLButtonElement).disabled).toBe(true)
 fireEvent.click(screen.getByLabelText(/View KPI library/));fireEvent.click(screen.getByLabelText(/View scenarios/))
 expect((screen.getByRole('button',{name:'Save group'}) as HTMLButtonElement).disabled).toBe(false)
})
