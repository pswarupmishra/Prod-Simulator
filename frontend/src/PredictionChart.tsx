import {useEffect,useMemo,useRef,useState} from 'react'
import {init,use} from 'echarts/core'
import {LineChart} from 'echarts/charts'
import {DataZoomComponent,GridComponent,LegendComponent,MarkAreaComponent,MarkLineComponent,TooltipComponent} from 'echarts/components'
import {CanvasRenderer} from 'echarts/renderers'
import type {DatasetRow} from './DatasetEda'
import {buildPredictionChart,type ChartKpi,type PredictionRow} from './prediction-chart'
import './prediction-chart.css'

use([LineChart,DataZoomComponent,GridComponent,LegendComponent,MarkAreaComponent,MarkLineComponent,TooltipComponent,CanvasRenderer])

export function PredictionChart({history,inputs,predictions,x,y,code}:{history:DatasetRow[];inputs:DatasetRow[];predictions:PredictionRow[];x:ChartKpi[];y:ChartKpi[];code:string}){
 const [kpiId,setKpiId]=useState(y[0]?.id??x[0]?.id??'')
 const element=useRef<HTMLDivElement>(null)
 const kpi=[...y,...x].find(item=>item.id===kpiId)??y[0]??x[0]
 const isPredictor=x.some(item=>item.id===kpi?.id)
 const chart=useMemo(()=>kpi?buildPredictionChart(history,inputs,predictions,kpi,isPredictor):null,[history,inputs,predictions,kpi,isPredictor])
 useEffect(()=>{
  if(!element.current||!chart?.hasValues)return
  const instance=init(element.current)
  instance.setOption(chart.options)
  const observer=new ResizeObserver(()=>instance.resize())
  observer.observe(element.current)
  return()=>{observer.disconnect();instance.dispose()}
 },[chart])
 return <section className="prediction-chart-view" aria-label="Historical and prediction chart">
  <div className="prediction-chart-heading"><div><h3>Historical & {isPredictor?'planned inputs':'predicted values'}</h3><p>{code}</p></div><label>KPI<select aria-label="Chart KPI" value={kpi?.id??''} onChange={event=>setKpiId(event.target.value)}><optgroup label="Y · Predictions">{y.map(item=><option key={item.id} value={item.id}>{item.name} · {item.unit}</option>)}</optgroup><optgroup label="X · Planned predictors">{x.map(item=><option key={item.id} value={item.id}>{item.name} · {item.unit}</option>)}</optgroup></select></label></div>
  <p className="prediction-chart-explainer">One KPI at a time to keep comparisons clear. Each KPI is min–max scaled over all historical and future values{!isPredictor?' (including P10/P90)':''}. Hover for original grid values; drag the bottom slider or scroll over the chart to zoom.</p>
  <div className="prediction-chart-periods"><span>Historical actuals</span><span>{isPredictor?'Future · saved X inputs':'Forecast · median and P10–P90 band'}{chart?.firstFuture?` from ${chart.firstFuture}`:''}</span></div>
  {chart?.hasValues?<div ref={element} className="prediction-timeseries" role="img" aria-label={`${kpi.name}: historical and ${isPredictor?'planned':'predicted'} values normalized from zero to one`}/>:<p>No numeric values are available for this KPI.</p>}
  {chart&&<p className="prediction-chart-scale">Original scale: {chart.min.toLocaleString(undefined,{maximumFractionDigits:4})}–{chart.max.toLocaleString(undefined,{maximumFractionDigits:4})} {kpi?.unit}. {chart.constant?'Constant values are shown at 0.50.':'0 = lowest value; 1 = highest value.'} {isPredictor?'Future X values are user inputs, not model predictions.':'The shaded band is an uncertainty estimate, not guaranteed minimum/maximum.'}</p>}
 </section>
}
