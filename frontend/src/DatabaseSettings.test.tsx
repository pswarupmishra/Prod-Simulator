import React from 'react'
import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {DatabaseSettings} from './DatabaseSettings'
const mocks=vi.hoisted(()=>({fetch:vi.fn(),superadmin:true}))
vi.mock('./Access',()=>({apiFetch:mocks.fetch,useAuth:()=>({user:{is_superadmin:mocks.superadmin}})}))
afterEach(()=>{cleanup();vi.clearAllMocks();mocks.superadmin=true})
it('shows remote connection settings without exposing saved password',async()=>{
 mocks.fetch.mockResolvedValue({ok:true,json:async()=>({source:'Admin settings',active_backend:'sqlite',password_saved:true,configured:true,connection:{host:'remote.internal',port:5432,database:'ops',username:'reader',sslmode:'require'}})})
 render(<DatabaseSettings/> )
 await waitFor(()=>expect((screen.getByLabelText('Server hostname / IP') as HTMLInputElement).value).toBe('remote.internal'))
 expect((screen.getByLabelText('Password') as HTMLInputElement).value).toBe('')
 mocks.fetch.mockResolvedValueOnce({ok:true,json:async()=>({message:'PostgreSQL connection succeeded.'})})
 fireEvent.click(screen.getByText('Test connection'))
 expect(await screen.findByRole('status')).toHaveProperty('textContent','PostgreSQL connection succeeded.')
 expect(mocks.fetch.mock.calls[1][0]).toBe('/api/v1/admin/database/test')
})
it('hides credentials configuration from non-superadmin users',()=>{
 mocks.superadmin=false;render(<DatabaseSettings/> )
 expect(screen.queryByText('Remote PostgreSQL connection')).toBeNull()
 expect(mocks.fetch).not.toHaveBeenCalled()
})
