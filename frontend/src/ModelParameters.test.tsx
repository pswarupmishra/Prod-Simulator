import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {ModelParametersDialog,defaultParameters} from './ModelParameters'
afterEach(cleanup)
it('shows business explanations, saves edits and resets defaults',()=>{
 const apply=vi.fn()
 render(<ModelParametersDialog value={defaultParameters} code="PRED-1" saved={{...defaultParameters,max_context_length:90}} onApply={apply} onClose={()=>{}}/>)
 expect(screen.getAllByText(/Steel example:/)).toHaveLength(5)
 fireEvent.change(screen.getByLabelText('History window (periods)'),{target:{value:'90'}})
 fireEvent.click(screen.getByLabelText('Normalize each KPI'))
 fireEvent.click(screen.getByRole('button',{name:'Apply to next prediction'}))
 expect(apply).toHaveBeenLastCalledWith({...defaultParameters,max_context_length:90,use_znorm:true})
 fireEvent.click(screen.getByRole('button',{name:'Defaults'}))
 fireEvent.click(screen.getByRole('button',{name:'Apply to next prediction'}))
 expect(apply).toHaveBeenLastCalledWith(defaultParameters)
 expect(screen.getByText('Parameters saved with PRED-1')).toBeTruthy()
})
it('rejects invalid history windows and does not invent legacy saved parameters',()=>{
 render(<ModelParametersDialog value={defaultParameters} code="PRED-OLD" onApply={()=>{}} onClose={()=>{}}/>)
 fireEvent.change(screen.getByLabelText('History window (periods)'),{target:{value:'1'}})
 expect((screen.getByRole('button',{name:'Apply to next prediction'}) as HTMLButtonElement).disabled).toBe(true)
 expect(screen.getByText(/Parameters were not recorded/)).toBeTruthy()
})
