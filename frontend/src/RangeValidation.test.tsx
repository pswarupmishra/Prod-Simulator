import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {RangeValidation} from './RangeValidation'
import {defaultParameters} from './ModelParameters'
vi.mock('./Access',()=>({apiFetch:(...args:unknown[])=>fetch(...args as Parameters<typeof fetch>),PermissionButton:(props:any)=><button {...props}/>}))
afterEach(()=>{cleanup();vi.restoreAllMocks()})
it('predicts every KPI without held-out covariates and filters only the displayed results',async()=>{
 const request=vi.spyOn(globalThis,'fetch').mockResolvedValue({ok:true,json:async()=>({actual:[{date:'2026-01-04',x:4,y:8}],predictions:[{date:'2026-01-04',x:{min:2,median:3,max:5},y:{min:6,median:7,max:9}}],y_ids:['x','y'],x_ids:[],effective_context_periods:3})} as Response)
 render(<RangeValidation history={Array.from({length:8},(_,i)=>({date:`2026-01-0${i+1}`,x:i+1,y:2*(i+1)}))} x={[{id:'x',name:'Supply',unit:'MT'}]} y={[{id:'y',name:'Output',unit:'MT'}]} endpoint="/validation" parameters={defaultParameters} archived={false}/>)
 const chart=screen.getByRole('img',{name:'Normalized variables chart'})
 chart.getBoundingClientRect=()=>({left:0,width:740} as DOMRect)
 chart.setPointerCapture=()=>{}
 fireEvent.pointerDown(chart,{clientX:55,pointerId:1});fireEvent.pointerUp(chart,{clientX:240,pointerId:1})
 fireEvent.change(screen.getByLabelText('Context start'),{target:{value:'0'}})
 fireEvent.change(screen.getByLabelText('Context end'),{target:{value:'2'}})
 fireEvent.change(screen.getByLabelText('Next periods to validate'),{target:{value:'1'}})
 fireEvent.click(within(screen.getByRole('group',{name:'Graph KPIs'})).getByLabelText('Supply'))
 fireEvent.click(screen.getByRole('button',{name:'Validate selected range'}))
 await screen.findByText(/3 context periods used/)
 expect(JSON.parse(request.mock.calls[0][1]!.body as string)).toMatchObject({x_ids:[],y_ids:['x','y']})
 expect(screen.queryByText('X · Known predictors')).toBeNull()
 fireEvent.click(screen.getByLabelText('All KPIs'))
 expect(request).toHaveBeenCalledTimes(1)
})
it('stacks KPI charts and opens a range comparison with raw prediction inputs',async()=>{
 const request=vi.spyOn(globalThis,'fetch').mockResolvedValue({ok:true,json:async()=>({actual:[{date:'2026-01-04',x:4,y:8}],predictions:[{date:'2026-01-04',y:{min:6,median:7,max:9}}],y_ids:['y'],x_ids:[],effective_context_periods:3})} as Response)
 render(<RangeValidation history={Array.from({length:8},(_,i)=>({date:`2026-01-0${i+1}`,x:i+1,y:2*(i+1)}))} x={[{id:'x',name:'Supply',unit:'MT'}]} y={[{id:'y',name:'Output',unit:'MT'}]} endpoint="/validation" parameters={defaultParameters} archived={false}/>)
 expect(screen.getAllByRole('img')).toHaveLength(3)
 const chart=screen.getByRole('img',{name:'Output historical chart'})
 chart.getBoundingClientRect=()=>({left:0,width:740} as DOMRect)
 chart.setPointerCapture=()=>{}
 fireEvent.pointerDown(chart,{clientX:55,pointerId:1})
 fireEvent.pointerUp(chart,{clientX:240,pointerId:1})
 fireEvent.change(screen.getByLabelText('Context start'),{target:{value:'0'}})
 fireEvent.change(screen.getByLabelText('Context end'),{target:{value:'2'}})
 fireEvent.change(screen.getByLabelText('Next periods to validate'),{target:{value:'1'}})
 fireEvent.click(screen.getByRole('button',{name:'Validate selected range'}))
 await waitFor(()=>expect(request).toHaveBeenCalled())
 const body=JSON.parse(request.mock.calls[0][1]!.body as string)
 expect(body).toMatchObject({start_date:'2026-01-01',end_date:'2026-01-03',forecast_periods:1,y_ids:['y'],x_ids:[]})
 await screen.findByText(/3 context periods used/)
})
