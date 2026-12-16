import {expect,it} from 'vitest'
import {buildPredictionChart} from './prediction-chart'

const kpi={id:'y',name:'Production',unit:'MT',data_type:'number'}
const history=[{date:'2026-01-01',y:100},{date:'2026-01-02',y:200}]
const inputs=[{date:'2026-01-03',x:10}]
const predictions=[{date:'2026-01-03',y:{min:150,median:250,max:300}}]

it('uses one 0–1 scale over historical values and all forecast bounds',()=>{
 const chart=buildPredictionChart(history,inputs,predictions,kpi)
 expect(chart.min).toBe(100);expect(chart.max).toBe(300)
 expect(chart.normalize(100)).toBe(0);expect(chart.normalize(200)).toBe(.5);expect(chart.normalize(300)).toBe(1)
 expect(chart.options.yAxis).toMatchObject({min:0,max:1})
 expect(chart.firstFuture).toBe('2026-01-03')
 expect(chart.tooltip(0)).toContain('100 MT')
 expect(chart.tooltip(2)).toContain('250 MT')
 expect(chart.tooltip(2)).toContain('150 MT')
 expect(chart.tooltip(2)).toContain('300 MT')
})

it('handles constant and negative values without invalid normalized values',()=>{
 const chart=buildPredictionChart([{date:'2026-01-01',y:-10}],[],[],kpi)
 expect(chart.constant).toBe(true);expect(chart.normalize(-10)).toBe(.5);expect(chart.normalize(null)).toBeNull()
 const varied=buildPredictionChart([{date:'2026-01-01',y:-10},{date:'2026-01-02',y:10}],[],[],kpi)
 expect(varied.normalize(0)).toBe(.5)
})

it('keeps X planned inputs distinct from predictions and escapes tooltip markup',()=>{
 const chart=buildPredictionChart([{date:'2026-01-01',x:5}],inputs,predictions,{...kpi,id:'x',name:'<img src=x onerror=alert(1)>',unit:'<MT>'},true)
 expect(chart.tooltip(1)).toContain('Planned X input')
 expect(chart.tooltip(1)).toContain('10 &lt;MT&gt;')
 expect(chart.tooltip(1)).not.toContain('<img')
 expect(chart.tooltip(1)).not.toContain('P50')
 expect(chart.max).toBe(10)
})

it('leaves missing observations as gaps and supports a missing forecast',()=>{
 const chart=buildPredictionChart([{date:'2026-01-01',y:null}],inputs,[],kpi)
 expect(chart.hasValues).toBe(false)
 expect(chart.tooltip(1)).toContain('Not available')
 const series=chart.options.series as {data:unknown[]}[]
 expect(series[0].data).toEqual([null,null])
})
