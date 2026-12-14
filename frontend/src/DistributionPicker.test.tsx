import {afterEach,describe,expect,it,vi} from 'vitest'
import {cleanup,render,screen} from '@testing-library/react'
import {DistributionPicker} from './DistributionPicker'

afterEach(cleanup)
const base={name:'Supply',unit:'MT',min_value:null,max_value:null,historical_min:100,historical_max:200}
describe('distribution bound sources',()=>{
  it('uses KPI definition bounds including zero before history',()=>{
    render(<DistributionPicker kpi={{...base,min_value:0,max_value:1000}} onApply={vi.fn()} onClose={vi.fn()}/>)
    expect((screen.getByLabelText(/^Minimum/) as HTMLInputElement).value).toBe('0')
    expect((screen.getByLabelText(/^Maximum/) as HTMLInputElement).value).toBe('1000')
  })
  it('falls back to history independently for a missing bound',()=>{
    render(<DistributionPicker kpi={{...base,min_value:0}} onApply={vi.fn()} onClose={vi.fn()}/>)
    expect((screen.getByLabelText(/^Minimum/) as HTMLInputElement).value).toBe('0')
    expect((screen.getByLabelText(/^Maximum/) as HTMLInputElement).value).toBe('200')
  })
  it('uses both historical bounds when KPI limits are absent',()=>{
    render(<DistributionPicker kpi={base} onApply={vi.fn()} onClose={vi.fn()}/>)
    expect((screen.getByLabelText(/^Minimum/) as HTMLInputElement).value).toBe('100')
    expect((screen.getByLabelText(/^Maximum/) as HTMLInputElement).value).toBe('200')
  })
})
