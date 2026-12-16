import {useState} from 'react'
import {Breadcrumbs} from './Breadcrumbs'
import './solution-overview.css'
const chapters=['A practical guide','Learning journey','Dataset and six KPIs','Data preparation','Load the example pack','Context and library','KPI mapping','Business scenario','Historical dataset','Explore the data','Simulation and horizon','Future input runs','Run prediction','Explain monthly results','Graphical review','Historical validation','Review checklist','Reference and exercises']
const url='/documents/vizflow-opssim-practical-guide.pdf'
export function PracticalGuide(){
 const [page,setPage]=useState(1)
 return <main id="practical-guide"><Breadcrumbs/><header><div><h1>A practical guide</h1><p className="subtitle">Public steel data to scenario, simulation dataset and prediction: an illustrated business-user guide.</p></div><a className="primary" href={url} download="VizFlow-OpsSim-Practical-Guide.pdf">↓ Download PDF</a></header>
 <section className="solution-overview-intro"><div><span>18-CHAPTER GUIDEBOOK</span><h2>Follow a complete public-data example</h2><p>Understand the six KPIs, data preparation, scenario mapping, input assumptions and saved predictions. Review actual captured results and a historical holdout test, including limitations and management interpretation.</p></div><a href={url} target="_blank" rel="noreferrer">Open printable PDF ↗</a></section>
 <section className="solution-deck" aria-label="Practical guide pages" tabIndex={0} onKeyDown={e=>{if(e.key==='ArrowRight'){e.preventDefault();setPage(v=>Math.min(18,v+1))}if(e.key==='ArrowLeft'){e.preventDefault();setPage(v=>Math.max(1,v-1))}}}>
 <nav className="solution-deck-controls" aria-label="Guide navigation"><button disabled={page===1} onClick={()=>setPage(page-1)}>← Previous</button><label>Chapter<select aria-label="Practical guide chapter" value={page} onChange={e=>setPage(Number(e.target.value))}>{chapters.map((title,i)=><option key={title} value={i+1}>{i+1}. {title}</option>)}</select></label><span aria-live="polite">{page} / 18</span><button disabled={page===18} onClick={()=>setPage(page+1)}>Next →</button></nav>
 <img style={{maxWidth:820,margin:'0 auto',aspectRatio:'auto'}} className="solution-deck-slide" src={`/documents/practical-guide/page-${page}.png`} alt={`Guide chapter ${page}: ${chapters[page-1]}`}/></section>
 <p className="solution-overview-caption">JSW Steel visual style · VJNR MoM Team · Public reference data, not JSW plant measurements. Captured model results are illustrative and not causal savings estimates.</p></main>
}
