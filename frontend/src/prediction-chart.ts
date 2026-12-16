import type {EChartsOption} from 'echarts'
import type {DatasetRow} from './DatasetEda'

export type PredictionBand={min:number;median:number;max:number}
export type PredictionRow={date:string;[key:string]:string|PredictionBand}
export type ChartKpi={id:string;name:string;unit:string;data_type:string}
const finite=(value:unknown):value is number=>typeof value==='number'&&Number.isFinite(value)
export const escapeChartText=(value:string)=>value.replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]!))
const format=(value:unknown)=>finite(value)?value.toLocaleString(undefined,{maximumFractionDigits:4}):'—'

export function buildPredictionChart(history:DatasetRow[],inputs:DatasetRow[],predictions:PredictionRow[],kpi:ChartKpi,isPredictor=false){
 const bands=new Map(predictions.map(row=>[row.date,row[kpi.id]]))
 const rows=[...history.map(row=>({date:row.date,source:'Historical',actual:finite(row[kpi.id])?row[kpi.id] as number:null,band:null as PredictionBand|null,planned:null as number|null})),...inputs.map(row=>({date:row.date,source:'Future',actual:null as number|null,band:typeof bands.get(row.date)==='object'?bands.get(row.date) as PredictionBand:null,planned:finite(row[kpi.id])?row[kpi.id] as number:null}))].sort((a,b)=>a.date.localeCompare(b.date))
 const values=rows.flatMap(row=>row.source==='Historical'?(row.actual===null?[]:[row.actual]):isPredictor?(row.planned===null?[]:[row.planned]):row.band?[row.band.min,row.band.median,row.band.max].filter(finite):[])
 const min=values.length?values.reduce((a,b)=>Math.min(a,b)):0,max=values.length?values.reduce((a,b)=>Math.max(a,b)):0
 const normalize=(value:number|null)=>value===null?null:max===min ? .5 : (value-min)/(max-min)
 const dates=rows.map(row=>row.date),firstFuture=rows.find(row=>row.source==='Future')?.date
 const lastHistorical=rows.reduce((last,row,index)=>row.source==='Historical'?index:last,-1)
 const futureName=isPredictor?'Planned X input':'Predicted median (P50)'
 function tooltip(index:number){
  const row=rows[index];if(!row)return ''
  const fields=row.source==='Historical'?[['Historical actual',format(row.actual)]]:isPredictor?[['Planned X input',format(row.planned)]]:row.band?[['Min · P10',format(row.band.min)],['Median · P50',format(row.band.median)],['Max · P90',format(row.band.max)]]:[['Prediction','Not available']]
  return `<div style="font-size:12px;line-height:1.6"><strong>${escapeChartText(kpi.name)}</strong><br/>${escapeChartText(row.date)} · ${row.source==='Historical'?'Historical':'Simulation'}<table style="border-collapse:collapse;margin-top:6px">${fields.map(([label,value])=>`<tr><td style="padding:2px 16px 2px 0">${label}</td><td style="text-align:right;font-weight:600">${value} ${escapeChartText(kpi.unit)}</td></tr>`).join('')}</table><div style="color:#60708a;margin-top:4px">Original values · ${isPredictor?'saved inputs':'data grid'}</div></div>`
 }
 const options:EChartsOption={
  animation:false,
  color:['#213a8f','#c71618','#36c3ff'],
  grid:{left:52,right:28,top:52,bottom:76},
  legend:{top:8,left:'center',data:['Historical actual',futureName,...(isPredictor?[]:['P10–P90 range'])],textStyle:{fontSize:12,color:'#344867'},itemGap:22},
  tooltip:{trigger:'axis',confine:true,className:'prediction-chart-tooltip',backgroundColor:'#fff',borderColor:'#d5dfef',textStyle:{color:'#24344f'},formatter:params=>{const items=Array.isArray(params)?params:[params];return tooltip(items[0]?.dataIndex??-1)}},
  xAxis:{type:'category',boundaryGap:false,data:dates,axisLabel:{hideOverlap:true,fontSize:11,color:'#63718a'},axisLine:{lineStyle:{color:'#c6d3e6'}},axisTick:{show:false}},
  yAxis:{type:'value',min:0,max:1,interval:.25,name:'Normalized (0–1)',nameTextStyle:{fontSize:11,color:'#63718a'},axisLabel:{formatter:value=>Number(value).toFixed(2),fontSize:11,color:'#63718a'},splitLine:{lineStyle:{color:'#e5ebf4'}}},
  dataZoom:[{type:'inside',filterMode:'none'},{type:'slider',bottom:15,height:22,filterMode:'none',borderColor:'#dce4f0',fillerColor:'rgba(33,58,143,.10)',showDetail:false}],
  series:[
   {name:'Historical actual',type:'line',showSymbol:false,connectNulls:false,data:rows.map(row=>normalize(row.actual)),lineStyle:{width:2,color:'#213a8f'},itemStyle:{color:'#213a8f'},
    markArea:{silent:true,label:{show:false},data:firstFuture?[[{xAxis:dates[0],itemStyle:{color:'rgba(100,116,139,.035)'}},{xAxis:dates[lastHistorical]}],[{xAxis:firstFuture,itemStyle:{color:'rgba(54,195,255,.09)'}},{xAxis:dates.at(-1)}]]:[]}},
   {name:futureName,type:'line',showSymbol:false,connectNulls:false,data:rows.map((row,index)=>row.source==='Future'?normalize(isPredictor?row.planned:row.band?.median??null):index===lastHistorical?normalize(row.actual):null),lineStyle:{width:2.5,type:'dashed',color:'#c71618'},itemStyle:{color:'#c71618'},
    markLine:firstFuture?{silent:true,symbol:'none',label:{show:false},lineStyle:{color:'#83a3c9',type:'dashed'},data:[{xAxis:firstFuture}]}:undefined},
   ...(!isPredictor?[
    {name:'range-base',type:'line' as const,stack:'interval',showSymbol:false,silent:true,data:rows.map(row=>row.source==='Future'&&row.band?normalize(row.band.min):null),lineStyle:{opacity:0},itemStyle:{opacity:0},areaStyle:{opacity:0}},
    {name:'P10–P90 range',type:'line' as const,stack:'interval',showSymbol:false,silent:true,data:rows.map(row=>row.source==='Future'&&row.band?(normalize(row.band.max)!-normalize(row.band.min)!):null),lineStyle:{opacity:0},itemStyle:{color:'#36c3ff'},areaStyle:{color:'rgba(54,195,255,.30)'}}
   ]:[])
  ]
 }
 return {options,tooltip,normalize,min,max,hasValues:values.length>0,constant:min===max,firstFuture}
}
