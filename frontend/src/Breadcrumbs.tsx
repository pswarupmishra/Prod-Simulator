import './breadcrumbs.css'

type IconName='home'|'grid'|'calendar'|'chart'|'settings'|'shield'|'book'
function Icon({name}:{name:IconName}){
 const paths:Record<IconName,string>={home:'M3 10 12 3l9 7M5 9v12h5v-7h4v7h5V9',grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',calendar:'M8 2v4M16 2v4M3 10h18M4 4h16a1 1 0 0 1 1 1v15a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1M7 14h3M14 14h3',chart:'M4 3v17h17M8 15l4-5 4 2 5-7',settings:'M4 6h16M4 12h16M4 18h16M8 3v6M16 9v6M10 15v6',shield:'M12 3 4 6v6c0 5 8 9 8 9s8-4 8-9V6zM9 12l2 2 4-4',book:'M12 5v16M12 5C9 3 5 3 3 4v15c3-1 6-1 9 2 3-3 6-3 9-2V4c-2-1-6-1-9 1'}
 return <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name]}/></svg>
}
const routes:Record<string,{section:string;page:string;icon:IconName}>={
 '#workbook':{section:'Overview',page:'Workbook',icon:'grid'},
 '#data':{section:'Project settings',page:'KPI configuration',icon:'settings'},
 '#library':{section:'Project settings',page:'KPI Library',icon:'settings'},
 '#mapping':{section:'Project settings',page:'KPI Mapping',icon:'settings'},
 '#scenario-creation':{section:'Planning',page:'Scenario Creation',icon:'calendar'},
 '#data-creation':{section:'Planning',page:'Data Creation',icon:'calendar'},
 '#simulation-creation':{section:'Forecast runs',page:'Simulations Creation',icon:'chart'},
 '#simulation-list':{section:'Forecast runs',page:'Simulation List',icon:'chart'},
 '#admin-settings':{section:'Admin',page:'Admin settings',icon:'shield'},
 '#demo-setup':{section:'Admin',page:'Demo setup',icon:'shield'},
 '#user-management':{section:'Admin',page:'User Management',icon:'shield'},
 '#user-guide':{section:'Documentation',page:'User Guide',icon:'book'},
 '#solution-overview':{section:'Documentation',page:'Solution Overview',icon:'book'},
 '#practical-guide':{section:'Documentation',page:'A practical guide',icon:'book'},
}
function Chevron(){return <svg className="crumb-chevron" width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><path d="m6 3 5 5-5 5"/></svg>}
export function Breadcrumbs(){const route=routes[location.hash]||routes['#workbook'];return <nav className="breadcrumbs" aria-label="Breadcrumb"><ol><li><a href="#workbook" aria-label="Workbook home" title="Workbook home"><Icon name="home"/></a></li><li><Chevron/><span className="crumb-section"><Icon name={route.icon}/>{route.section}</span></li><li><Chevron/><span className="crumb-current" aria-current="page">{route.page}</span></li></ol></nav>}
