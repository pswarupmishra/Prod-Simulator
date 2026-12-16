import {useCallback,useEffect,useRef,useState} from 'react'
import {apiFetch} from './Access'

/** Config belongs to one database snapshot. Never apply an older source's response. */
export function useDatabaseConfig<T>(mode:'primary'|'demo',revision:string,empty:T){
 const [config,setConfig]=useState(empty)
 const generation=useRef(0)
 const invalidate=useCallback(()=>{generation.current++;setConfig(empty)},[empty])
 const reload=useCallback(async()=>{
  const request=++generation.current
  const response=await apiFetch('/api/v1/kpi-config',{headers:{'X-Data-Mode':mode}})
  if(!response.ok)return
  const body=await response.json()
  if(request===generation.current)setConfig(body)
 },[mode,revision])
 useEffect(()=>{invalidate();void reload();return()=>{generation.current++}},[reload,invalidate])
 return {config,reload,invalidate}
}
