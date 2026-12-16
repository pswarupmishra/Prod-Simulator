import {useState,type MouseEvent,type KeyboardEvent} from 'react'

export function useChartCursor(length:number){
 const [active,setActive]=useState<number|null>(null),[pinned,setPinned]=useState(false)
 const indexAt=(event:MouseEvent<SVGSVGElement>)=>{
  const rect=event.currentTarget.getBoundingClientRect(),scale=Math.min(rect.width/740,rect.height/220)||1
  const x=(event.clientX-rect.left-(rect.width-740*scale)/2)/scale
  return Math.max(0,Math.min(length-1,Math.round((x-60)/640*Math.max(1,length-1))))
 }
 return {active,pinned,events:{tabIndex:0,
  onMouseMove:(event:MouseEvent<SVGSVGElement>)=>{if(!pinned)setActive(indexAt(event))},
  onMouseLeave:()=>{if(!pinned)setActive(null)},
  onClick:(event:MouseEvent<SVGSVGElement>)=>{setActive(indexAt(event));setPinned(!pinned)},
  onFocus:()=>setActive(value=>value??0),onBlur:()=>{if(!pinned)setActive(null)},
  onKeyDown:(event:KeyboardEvent<SVGSVGElement>)=>{
   if(!['ArrowLeft','ArrowRight','Home','End','Escape','Enter',' '].includes(event.key))return
   event.preventDefault()
   if(event.key==='Escape'){setPinned(false);setActive(null)}
   else if(event.key==='Enter'||event.key===' ')setPinned(value=>!value)
   else setActive(value=>event.key==='Home'?0:event.key==='End'?length-1:Math.max(0,Math.min(length-1,(value??0)+(event.key==='ArrowRight'?1:-1))))
  }}}
}
export function ChartTooltip({date,unit,rows,pinned}:{date:string;unit:string;rows:[string,string][];pinned:boolean}){
 return <div className="segment-chart-tooltip" role="tooltip"><strong>{date}</strong><span>{unit||'Value'}{pinned?' · Pinned':''}</span><dl>{rows.map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl></div>
}
