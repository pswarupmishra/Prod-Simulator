import {createContext,useContext} from 'react'
import './workspace.css'
export type WorkspaceOption={id:string;value:string;label:string}
export const WorkspaceContext=createContext<{workspace:string;options:WorkspaceOption[];setWorkspace:(value:string)=>void}>({workspace:'',options:[],setWorkspace:()=>{}})
export function WorkspacePicker(){const {workspace,options,setWorkspace}=useContext(WorkspaceContext);return <label className="workspace-filter">Workspace<select aria-label="Library workspace" value={workspace} onChange={e=>setWorkspace(e.target.value)} disabled={!options.length}>{!options.length&&<option value="">No workspace assigned</option>}{options.map(o=><option key={o.id} value={o.value}>{o.label}</option>)}</select></label>}
export function WorkspaceBadge(){const {workspace,options}=useContext(WorkspaceContext);return <span className="header-workspace" title="Active workspace">{options.find(o=>o.value===workspace)?.label||workspace||'No workspace'}</span>}
