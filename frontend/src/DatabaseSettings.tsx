import React from 'react'
import './database-settings.css'
import {apiFetch,useAuth} from './Access'

export function DatabaseSettings(){
 const {user}=useAuth()
 const [form,setForm]=React.useState({host:'',port:5432,database:'',username:'',password:'',sslmode:'require'})
 const [status,setStatus]=React.useState<any>(null),[message,setMessage]=React.useState(''),[busy,setBusy]=React.useState(false)
 async function load(){const r=await apiFetch('/api/v1/admin/database');if(r.ok){const value=await r.json();setStatus(value);setForm(f=>({...f,...value.connection,password:''}))}}
 React.useEffect(()=>{if(user?.is_superadmin)load()},[user?.is_superadmin])
 if(!user?.is_superadmin)return null
 async function submit(action:'test'|'save'|'clear'){
  if(action==='clear'&&!window.confirm('Remove saved connection settings and use environment settings after restart?'))return
  setBusy(true);setMessage('')
  try{const r=await apiFetch('/api/v1/admin/database'+(action==='test'?'/test':''),{method:action==='clear'?'DELETE':action==='test'?'POST':'PUT',headers:{'Content-Type':'application/json'},...(action!=='clear'?{body:JSON.stringify(form)}:{})});const result=await r.json();setMessage(r.ok?result.message:typeof result.detail==='string'?result.detail:'Please check all connection fields.');if(r.ok&&action!=='test')await load()}catch{setMessage('Unable to contact the application server.')}finally{setBusy(false)}
 }
 return <section className="database-connection"><h2>Remote PostgreSQL connection</h2><p>Saved settings take priority over .env. Demo continues to use its persistent SQLite database.</p>
 <p>Source: {status?.source||'Loading…'} · Active database: {status?.active_backend||'—'}{status?.restart_required?' · Restart required':''}</p>
 <form onSubmit={e=>{e.preventDefault();submit('save')}}><div style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(220px,1fr))',gap:16}}>
 {(['host','port','database','username','password'] as const).map(key=><label key={key} style={{display:'grid',gap:6}}>{({host:'Server hostname / IP',port:'Port',database:'Database name',username:'Username',password:'Password'})[key]}<input required={key!=='password'||!status?.password_saved} type={key==='password'?'password':key==='port'?'number':'text'} min={key==='port'?1:undefined} max={key==='port'?65535:undefined} autoComplete={key==='password'?'new-password':'off'} value={form[key]} placeholder={key==='password'&&status?.password_saved?'Saved — leave blank to retain':undefined} onChange={e=>setForm({...form,[key]:key==='port'?Number(e.target.value):e.target.value})}/></label>)}
 <label style={{display:'grid',gap:6}}>TLS mode<select value={form.sslmode} onChange={e=>setForm({...form,sslmode:e.target.value})}>{['require','verify-full','verify-ca','prefer','disable'].map(v=><option key={v}>{v}</option>)}</select></label></div>
 <p>Use the remote server address reachable from the container. Save validates connectivity, not schema readiness. Restart API and worker to apply; data migration is a separate step. Credentials are stored server-side in a restricted-permission file on the persistent data volume.</p>
 <div style={{display:'flex',gap:10}}><button type="button" disabled={busy} onClick={()=>submit('test')}>Test connection</button><button className="primary" disabled={busy}>Save connection</button>{status?.configured&&<button type="button" disabled={busy} onClick={()=>submit('clear')}>Use .env settings</button>}</div></form>{message&&<p role="status">{message}</p>}</section>
}
