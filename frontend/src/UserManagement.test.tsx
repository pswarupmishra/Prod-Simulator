import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {UserManagement} from './UserManagement'
vi.mock('./Access',()=>({useAuth:()=>({user:{id:'admin'}}),jsonRequest:vi.fn(async()=>({users:[],groups:[],context_options:{workspace:['Production']},operations:[
 {key:'guide.view',name:'View documentation',description:'Read all three guides.',section:'Documentation',menus:['Documentation / Solution Overview','Documentation / A practical guide','Documentation / User Guide']},
 {key:'demo.manage',name:'Demo setup',description:'Load public examples.',section:'Admin',menus:['Admin / Admin settings / Demo setup']}
]}))}))
afterEach(cleanup)
it('shows current menu paths in the operation catalogue and group editor',async()=>{
 render(<UserManagement/> )
 await screen.findByText('2')
 fireEvent.click(screen.getByRole('tab',{name:'Operations'}))
 expect(screen.getByText('Documentation / A practical guide')).toBeTruthy()
 expect(screen.getByText('Admin / Admin settings / Demo setup')).toBeTruthy()
 fireEvent.click(screen.getByRole('tab',{name:'Groups'}))
 fireEvent.click(screen.getByRole('button',{name:'Create group'}))
 expect(screen.getByText(/Existing grants are unchanged/)).toBeTruthy()
 expect(screen.getByRole('group',{name:'Documentation'})).toBeTruthy()
})
