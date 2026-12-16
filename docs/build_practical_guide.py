"""Build the screenshot-led public-data practical guide and in-app previews."""
from pathlib import Path
from shutil import copyfile, which
import json
import subprocess
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, Image
from reportlab.graphics import renderPDF
from svglib.svglib import svg2rlg

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'frontend/public/documents/practical-guide'
OUT=ROOT/'output/pdf/vizflow-opssim-practical-guide.pdf'
OUT.parent.mkdir(parents=True,exist_ok=True)
data=json.loads((ASSETS/'results.json').read_text())
NAVY='#20377E';RED='#D51D35';BLUE='#315DA0';MUTED='#60718B';PALE='#EEF4FC'
W,H=A4;WIDTH=W-100
logo=svg2rlg(str(ROOT/'frontend/public/jsw-steel-logo.svg'))
styles={
 'title':ParagraphStyle('title',fontName='Helvetica-Bold',fontSize=29,leading=35,textColor=colors.HexColor(NAVY),spaceAfter=15),
 'h1':ParagraphStyle('h1',fontName='Helvetica-Bold',fontSize=22,leading=27,textColor=colors.HexColor(NAVY),spaceAfter=14),
 'h2':ParagraphStyle('h2',fontName='Helvetica-Bold',fontSize=13,leading=18,textColor=colors.HexColor(NAVY),spaceBefore=11,spaceAfter=7),
 'body':ParagraphStyle('body',fontName='Helvetica',fontSize=10.3,leading=15.2,textColor=colors.HexColor('#243653'),spaceAfter=9),
 'small':ParagraphStyle('small',fontName='Helvetica',fontSize=8.3,leading=11.5,textColor=colors.HexColor(MUTED),spaceAfter=8),
 'cell':ParagraphStyle('cell',fontName='Helvetica',fontSize=9,leading=12,textColor=colors.HexColor('#243653')),
 'head':ParagraphStyle('head',fontName='Helvetica-Bold',fontSize=9,leading=12,textColor=colors.white),
}
story=[];chapters=[]
def p(text,kind='body'):story.append(Paragraph(text,styles[kind]))
def title(number,text):
    if story:story.append(PageBreak())
    chapters.append(text)
    p(f'{number:02} / PRACTICAL GUIDE','small');p(text,'h1')
def h(text):p(text,'h2')
def note(text):
    cell=Paragraph(text,styles['body']);t=Table([[cell]],colWidths=[WIDTH]);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor(PALE)),('BOX',(0,0),(-1,-1),.5,colors.HexColor('#CCD9ED')),('LEFTPADDING',(0,0),(-1,-1),12),('RIGHTPADDING',(0,0),(-1,-1),12),('TOPPADDING',(0,0),(-1,-1),10)]));story.extend([t,Spacer(1,10)])
def table(headers,rows,widths=None):
    widths=widths or [WIDTH/len(headers)]*len(headers)
    cells=[[Paragraph(escape(str(v)),styles['head']) for v in headers]]+[[Paragraph(escape(str(v)),styles['cell']) for v in row] for row in rows]
    t=Table(cells,colWidths=widths,repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor(NAVY)),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.HexColor('#F0F5FC'),colors.white]),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8),('LINEBELOW',(0,0),(-1,-1),.4,colors.HexColor('#DDE5F0'))]));story.extend([t,Spacer(1,10)])
def shot(name,caption):
    path=str(ASSETS/'screenshots'/name)
    iw,ih=ImageReader(path).getSize()
    image=Image(path,width=WIDTH,height=WIDTH*ih/iw)
    story.extend([Spacer(1,6),image,Spacer(1,7)]);p(caption,'small')
def fmt(v):return f'{v:,.1f}'
def key(code):return next(k for k,v in data['definitions'].items() if v['code']=='public_'+code)
energy=key('energy_kwh');lag=key('lagging_kvarh');lead=key('leading_kvarh')

title(1,'A practical guide')
p('From public steel data to an explainable simulation','title')
p('VizFlow OpsSim<br/>GenAI Operational Simulator','h2')
p('A hands-on guide for planners, energy managers and business reviewers. Follow one complete electricity-demand example, then apply the same workflow to the other four public-data scenarios.')
note('<b>What you will build:</b> a versioned six-KPI scenario, a dated historical dataset, a configured simulation, four future-input runs and retained prediction results. You will also test a forecast against actual historical outcomes.')
shot('scenario.png','Product capture: the saved Demand Planning scenario in the public-data example context.')
p('Public-data learning edition | 16 December 2026<br/>Developed by VJNR MoM Team','small')
p('Visual treatment follows the existing JSW Steel-branded app: blue headings, red rules, restrained tables and readable typography. The source data is from a public Korean reference facility, not JSW operating data.','small')

title(2,'Start here: the learning journey')
table(['Stage','What you do','What is retained'],[
 ('1. Context and KPIs','Choose workspace, site, process and plant. Define six KPIs and units.','Scoped KPI definitions and configuration'),
 ('2. Mapping and scenario','Assign input and outcome roles; describe the questions.','Mapping version and scenario version'),
 ('3. Historical data','Choose dates, interval and complete X/Y history.','Business dataset ID and data rows'),
 ('4. Simulation','Link a dataset, group and horizon.','Named simulation with configuration'),
 ('5. Input run','Populate future assumptions; save name and description.','Run ID and future X values'),
 ('6. Prediction and review','Run VizFlow AI; inspect uncertainty and validate.','Separate prediction record and parameters')],[95,215,WIDTH-310])
h('How to read this guide')
p('Chapters 3-5 explain the source and example catalogue. Chapters 6-12 walk through setup and prediction. Chapters 13-16 explain actual captured outputs and historical validation. Chapters 17-18 provide review checks and references.')
p('Screenshots show an actual loaded public example. The mapping capture is an unsaved reconstruction of the existing mapping, used only to show the X/Y assignments. No duplicate mapping was saved.')
note('The application separates <b>historical observations</b>, <b>future assumptions</b> and <b>model predictions</b>. Do not treat an assumed input or a prediction as a measured fact.')

title(3,'The public dataset and its six KPIs')
p('The UCI Steel Industry Energy Consumption dataset contains 35,040 records from DAEWOO Steel Co. Ltd in Gwangyang, South Korea. The bundled source contains 96 quarter-hour readings for each of 365 source-labelled days in 2018. Attribution: Sathishkumar V E, Shin and Cho (2021), DOI 10.24432/C52G8C, CC BY 4.0.')
table(['KPI','Original source field / preparation','Daily unit'],[
 ('Electricity consumption','Usage_kWh; sum 96 interval values','kWh'),
 ('Lagging reactive energy','Lagging_Current_Reactive.Power_kVarh; sum','kVarh'),
 ('Leading reactive energy','Leading_Current_Reactive_Power_kVarh; sum','kVarh'),
 ('Lagging power factor','Lagging_Current_Power_Factor; arithmetic mean','%'),
 ('Leading power factor','Leading_Current_Power_Factor; arithmetic mean','%'),
 ('Maximum-load interval share','Count Load_Type = Maximum_Load / 96 x 100','%')],[134,WIDTH-184,50])
h('What is not included')
p('The example excludes the CO2 field because its naming and documented unit are ambiguous, and it may repeat the electricity signal. It also excludes seconds-from-midnight and weekday labels as direct KPI targets. The daily maximum-load share is a derived descriptive measure, not production tonnage or plant capacity utilization.')
note('Daily-mean power factors are averages of source readings. They are <b>not</b> electrical-engineering aggregate power factors derived from total active and reactive energy. The example does not estimate tariffs, penalties or CO2 savings.')

title(4,'How raw readings became usable history')
table(['Check / step','Rule used'],[
 ('Read and verify','Use the bundled unmodified source ZIP and verify the raw CSV SHA-256.'),
 ('Complete days','Require exactly 96 distinct quarter-hour timestamps per source date. Reject incomplete or duplicate days.'),
 ('Numeric quality','Require finite, non-negative readings for the selected numerical source fields. No imputation.'),
 ('Date alignment','Keep the source date labels. The source lists 00:00 as the last interval of the labelled day; do not move that reading to the prior day.'),
 ('Aggregation','Sum energy, take arithmetic means of power factors, and calculate the maximum-load interval percentage.'),
 ('History windows','Retain the full 365 days and trailing 183-day and 90-day subsets. All end on 2018-12-31.')],[108,WIDTH-108])
h('Independent daily summary from the imported rows')
table(['KPI','Minimum','Mean','Maximum'],[[data['definitions'][k]['name'],fmt(s['min']),fmt(s['mean']),fmt(s['max'])] for k,s in data['source_stats'].items()],[230,85,85,WIDTH-400])
p('These are descriptive source-data statistics, not forecast results. Reconcile totals before changing dates or importing an alternative file. A row interval means one day in this example, not one original quarter-hour.','small')

title(5,'Load and navigate the complete example pack')
p('Open <b>Admin settings &gt; Demo setup &gt; Load public-data examples</b>. This action adds records to Demo SQLite only. It works offline from the bundled source and can be repeated without duplicate pack records. Do not use Delete &amp; recreate unless you intend to replace all demo data.')
shot('loader.png','The separate additive loader confirms the complete catalogue; it does not generate artificial prediction values.')
table(['Context / process','Main learning focus'],[
 ('Demand Planning','Electricity and reactive-energy demand under power-factor assumptions'),
 ('Reactive Energy','Reactive-energy balance under demand and power-factor assumptions'),
 ('Load Scheduling','Maximum-load mix, electrical demand and related outcomes'),
 ('Power Quality','Power-factor patterns under energy and reactive-energy assumptions'),
 ('Operating Stability','Short-history and horizon sensitivity')],[140,WIDTH-140])
p('The pack creates 30 KPI definitions, five mappings, five scenarios, 15 datasets, five groups, 25 simulations and 100 named input runs. All five scenarios reuse one public facility with different analytical questions; they are not five independent plant datasets.','small')

title(6,'Establish context, configuration and library')
p('Use <b>Production / PUBLIC-UCI / Demand Planning / DAEWOO-Reference</b>. The context defines which KPIs, mappings, scenarios and datasets belong together. A named user needs the relevant workspace and context grants plus operation permissions; superadmin has unrestricted access.')
table(['Setup area','What to verify'],[
 ('KPI configuration','Workspace Production, site PUBLIC-UCI, process Demand Planning and plant DAEWOO-Reference exist. Units include %, kWh and kVarh.'),
 ('Simulation Variables','At least three X and three Y variables are allowed. The pack respects existing limits and asks you to raise insufficient limits explicitly.'),
 ('KPI Library','Six scoped numeric definitions exist, with readable names, correct units, lower bounds, upper controls and averages.'),
 ('Descriptions','Mapping and scenario descriptions explain the purpose and assumptions. At least 25 characters are required by those save forms.')],[125,WIDTH-125])
h('Bounds are controls, not a guarantee')
p('The pack gives percentage KPIs a 0-100 range and energy KPIs a non-negative range with an upper input control based on observed values. These configuration bounds help with input generation. They do not establish a physical forecasting model or guarantee that AI predictions will remain inside those bounds.')
h('Before continuing')
p('Check that all six KPI names appear in the intended context. Avoid creating duplicate definitions in a different process. The same readable name can exist in separate scopes, while stored UUIDs maintain the actual relationships.')

title(7,'Map predictors to outcomes')
p('In <b>KPI Mapping</b>, select the context, then use X/Y buttons or drag and drop. The Demand Planning mapping uses three future assumptions to predict three outcomes.')
shot('mapping.png','Draft reconstruction of the saved six-KPI mapping: three assumptions on X and three energy outcomes on Y.')
table(['Role','Variables'],[
 ('X assumptions','Lagging power factor; leading power factor; maximum-load interval share'),
 ('Y outcomes','Daily electricity consumption; daily lagging reactive energy; daily leading reactive energy')],[85,WIDTH-85])
p('Enter a unique mapping name and a useful description, then save. The example is named <b>Electricity demand outlook | Six-KPI mapping</b>. A new saved mapping version is a different dependency from the version already referenced by an existing scenario.')
note('X/Y are roles within this scenario, not universal properties of a KPI. Other pack scenarios assign different roles to the same six measured or derived quantities. Those choices support observational forecasting, not causal engineering conclusions.')

title(8,'Create a scenario around business questions')
p('Open <b>Planning &gt; Scenario Creation &gt; Create scenario</b>. Select the context, move the saved KPI mapping into the scenario panel, confirm X/Y assignments and enter a unique name plus a description of at least 25 characters.')
shot('scenario.png','Saved scenario with its name, four questions, mapping version and consistency status.')
table(['Question','How this example explores it'],[
 ('Q1. Baseline demand','Project energy outcomes using a recent-weekday input profile.'),
 ('Q2. Lagging power factor','Increase the first X assumption by five percentage points.'),
 ('Q3. Leading power factor','Decrease the second X assumption by five percentage points.'),
 ('Q4. Combined change','Increase the first two X assumptions by ten points each; inspect large model responses carefully.')],[150,WIDTH-150])
p('The fourth saved run is labelled Combined stress. In this Demand Planning mapping its actual transformation is +10 points to both power factors, capped at 100; it is not a scientifically defined adverse electrical condition. Always read the stored inputs rather than inferring direction from a run label.','small')

title(9,'Build the historical scenario dataset')
p('Open <b>Planning &gt; Data Creation</b>, choose the context and select the scenario. The Available datasets grid lists only datasets attached to that scenario version. The pack supplies full-year, 183-day and 90-day histories.')
shot('datasets.png','The scenario has three dated historical datasets, each with a business-readable ID and source description.')
h('To build an equivalent dataset yourself')
p('Click <b>Build scenario dataset</b>. Enter a description, start date, end date and interval Days. Generate the grid. Enter the six KPI columns or download the CSV template, populate it and upload it. Review dates, units, numeric completeness and row count before saving.')
table(['Dataset','Dates','Rows'],[
 ('PUB-DEMAND-365-2018','2018-01-01 to 2018-12-31','365'),
 ('PUB-DEMAND-183-2018','2018-07-02 to 2018-12-31','183'),
 ('PUB-DEMAND-90-2018','2018-10-03 to 2018-12-31','90')],[180,WIDTH-230,50])
p('A random-data fill can demonstrate the editor, but it must not be presented as real observations. This public pack uses actual aggregated source rows and retains attribution and the source hash.','small')

title(10,'Inspect data before forecasting')
p('Open the dataset ID or Open EDA. Select a KPI and inspect completeness, range, distribution, time pattern and the all-KPI correlation matrix. Check unusual readings against the source rather than deleting them because they are inconvenient.')
shot('eda.png','Actual imported electricity summary: 365 daily rows, not a sample of generated simulation inputs.')
h('What to look for')
p('Daily electricity has a mean of '+fmt(data['source_stats'][energy]['mean'])+' kWh and an observed maximum of '+fmt(data['source_stats'][energy]['max'])+' kWh. That spread suggests a single average is not a sufficient planning assumption. Examine weekday patterns, low-load days and regime changes.')
p('A high correlation between electricity and reactive energy can reflect shared load conditions. A weak daily correlation with an averaged power factor does not establish irrelevance at a finer time interval. Aggregation changes the question being measured.')
note('Correlation is descriptive. A relationship seen in history can weaken in a new operating regime. Use the Correlation tab to compare historical, simulation and combined scopes, then validate against held-out actuals.')

title(11,'Create the simulation and its horizon')
p('Open <b>Forecast runs &gt; Simulations Creation</b>. Select the same context, create or select a simulation group and drag the historical dataset into the group. Name the simulation and explain its purpose. A dataset may be reused by more than one simulation.')
shot('configuration.png','The Monthly plan configuration uses 30 periods. Because the source interval is daily, this means 30 days.')
table(['Simulation profile','History days','Future days'],[
 ('Weekly review','365','7'),('Fortnight outlook','365','14'),('Monthly plan','365','30'),
 ('Recent operating regime','183','45'),('Short-history stress test','90','60')],[WIDTH-140,70,70])
p('Configuration is editable without version history. Existing saved input runs retain their own dates and values. For this walkthrough choose <b>Electricity demand outlook | Monthly plan</b>, linked to PUB-DEMAND-365-2018. The next period after 2018-12-31 is 2019-01-01, and the 30th is 2019-01-30.','small')

title(12,'Prepare and save future input runs')
p('Click <b>Add simulation run</b>. Dates are preloaded from the historical interval and configured horizon. Enter only future X assumptions in the Excel-like grid. Paste blocks from Excel, use the keyboard, or click an X-column header to choose a population method.')
table(['Method','Use it for','What to review'],[
 ('Manual / paste','An agreed operational input schedule','Dates, units and feasibility'),
 ('Distribution pattern','An explicit shape such as Normal, Uniform or Triangular','Parameters, min/max and whether the shape is justified'),
 ('Time Series Prediction','Extend that X KPI from its own history','Median path and whether recent history remains relevant'),
 ('MC Simulation','Draw historical-bootstrap input paths','Simulation count and independent-sampling assumptions')],[105,185,WIDTH-290])
h('Exactly how the public pack populated X')
p('The loader uses the mean of the last four matching weekdays from December 2018. For each future Tuesday, for example, it averages the last four historical Tuesdays. It then applies the explicit run adjustments. This is a deterministic input recipe, <b>not</b> an AI-generated or Monte Carlo input path.')
table(['Run','Lagging PF','Leading PF','Maximum-load share'],[
 ('Baseline','Weekday mean','Weekday mean','Weekday mean'),
 ('Driver 1 sensitivity','Mean + 5 points','Unchanged','Unchanged'),
 ('Driver 2 sensitivity','Unchanged','Mean - 5 points','Unchanged'),
 ('Combined stress','Mean + 10 points','Mean + 10 points','Unchanged')],[130,125,125,WIDTH-380])
p('Percentage values are capped at 0-100. Other pack mappings may use energy drivers: their changes are relative percentages, not percentage points. Save a run name and required description. The run code preserves the business identity of those assumptions.')

title(13,'Run a prediction and preserve the evidence')
p('In <b>Simulation List</b>, expand the Monthly plan, then open a run with Data. The tabs are Data, Validation, Segment analysis, Correlation and Predictions. Select the gear beside Run/Rerun prediction to inspect Model Parameters. Defaults restores default settings.')
shot('prediction.png','A real retained baseline prediction, including business run code, creator, timestamp, parameters control and saved-result selector.')
p('Click <b>Run prediction</b>. The planning model receives saved historical X/Y and the future X path. It produces daily Y forecasts with P10, P50 and P90 estimates. A rerun creates a separate prediction record; use the saved-prediction selector to review earlier results.')
note('P10/P90 are uncertainty quantiles, not guaranteed minimum and maximum values. Actual future outcomes can lie outside the band. Historical values remain measured actuals; future Y values are model outputs.')
p('The guide uses captured predictions created by practical-guide-example on 16 December 2026. Record IDs are specific to this demo installation. Parameter values and model implementation can change results, so do not assume a later rerun will reproduce identical figures.','small')

title(14,'Read the actual monthly results')
p('The following values are sums of the 30 daily <b>P50</b> predictions for 2019-01-01 to 2019-01-30. They are modelled scenario totals, not actual January observations and not the statistical P50 of the monthly sum.')
table(['Saved run','Electricity kWh','Lagging kVarh','Leading kVarh'],[[c['name'],fmt(c['totals'][energy]),fmt(c['totals'][lag]),fmt(c['totals'][lead])] for c in data['cases']],[150,119,119,WIDTH-388])
base=data['cases'][0]['totals'][energy]
table(['Run','Electricity change vs baseline','Interpretation'],[[c['name'],f'{100*(c["totals"][energy]/base-1):+.1f}%',v] for c,v in zip(data['cases'][1:],[
 'Lagging PF +5 points does not yield lower predicted electricity in this fitted relationship.',
 'Leading PF -5 points gives a lower modelled electricity total; this is not evidence that worsening PF saves energy.',
 'The large response demands checks for extrapolation, physical plausibility and model instability.'])],[125,105,WIDTH-230])
h('Management note')
p('Use these results to identify which assumptions the model is sensitive to. Do not authorize a power-factor intervention or budget saving from these comparisons alone. The model learns associations, and the scenario can create combinations that were uncommon in history. An engineering study must establish the physical mechanism and feasible control action.')
p('Summing daily P10/P90 values would not create a calibrated monthly uncertainty interval because the dependence between future days is not represented by that arithmetic. Review daily bands and use a validated aggregation method if a monthly risk limit is required.','small')

title(15,'Use the graphical view')
p('Click <b>Graph</b> beside the selected prediction record. Choose the KPI, inspect the full timeline and zoom into periods of interest. The graph separates historical values from the forecast region.')
shot('graph.png','Actual baseline graph: historical electricity, future P50, and P10-P90 shading. The selected KPI is displayed on a normalized 0-1 scale.')
h('Read the chart in the right order')
p('<b>1.</b> Confirm KPI and unit. <b>2.</b> Identify the historical/forecast boundary at 2019-01-01. <b>3.</b> Inspect the shape and band width. <b>4.</b> Hover for original-unit values; do not read the normalized axis as kWh. <b>5.</b> Reconcile a point with the grid before using it in a management note.')
p('Normalization makes patterns easier to compare but does not improve accuracy. A smooth line or narrow band is not proof of reliability. The screenshot shows one saved baseline; select another saved record to review a rerun or return to a different input run for a sensitivity case.')
p('The Report button downloads a management PDF containing the historical/planned data descriptions, prediction graphs and run identity. It is distinct from this practical guide, which explains the process and its limitations.','small')

title(16,'Validate against historical actuals')
p('In Validation, mark a historical range on an individual KPI chart or the final normalized overview. Configure the next periods and run validation. The right panel compares actuals with predictions. In the combined overview, every KPI is forecast from raw history; graph checkboxes change visibility only, not the inference inputs.')
note('<b>Captured test:</b> context 2018-01-01 to 2018-06-30 (181 periods); predict 2018-07-01 to 2018-07-30 (30 periods). All six KPIs were targets, with no held-out actual covariates supplied. This differs from a planning run conditioned on assumed future X.')
table(['KPI','MAE','WAPE','P10-P90 coverage'],[[data['definitions'][k]['name'],fmt(m['mae']),f'{m["wape"]:.1f}%' if m['wape'] is not None else 'N/A',f'{m["coverage"]:.1f}%'] for k,m in data['metrics'].items()],[222,80,80,WIDTH-382])
p(f'Electricity MAE is {fmt(data["metrics"][energy]["mae"])} kWh/day and signed bias is {fmt(data["metrics"][energy]["bias"])} kWh/day, so this test underpredicts on average. WAPE is {data["metrics"][energy]["wape"]:.1f}%. That is material error and does not establish that the example is accurate enough for a plant decision.')
p('MAE is mean absolute error, in original units (percentage points for the percentage KPIs). WAPE is total absolute error divided by total absolute actuals. Coverage is the fraction of actuals within the P10-P90 band; nominal coverage is 80%. A single 30-day test is too limited to certify performance.','small')

title(17,'Review relationships, stability and exceptions')
h('Correlation')
p('Compare each X/Y pair across historical, simulation and all-data scopes. A sign reversal or large change warrants a review of future-input assumptions and the forecast response. Pearson correlation requires variation; constant inputs can make a coefficient unavailable. Predictions do not count as independent observed evidence.')
h('Segment analysis')
p('Run rolling historical validation with a context percentage and a forecast length. The segment method supplies held-out actual X inputs and scores Y. It is conditional validation, whereas the all-KPI Validation example on the previous page forecasts without known future covariates. Do not compare these error scores as if they were the same test.')
h('Review checklist')
table(['Before using an output','Required check'],[
 ('Source and context','Correct public facility, workspace, scenario and mapping version; no claim that these are JSW measurements.'),
 ('Dates and completeness','Correct daily interval, non-overlapping context and holdout, and enough subsequent actual days.'),
 ('Assumptions','Named and described future inputs; feasible units and ranges; no mistaken causal interpretation.'),
 ('Prediction','Correct saved run, creator, timestamp and parameters. Distinguish P50 from measured actuals.'),
 ('Accuracy','Several holdout windows, error/bias limits and coverage reviewed by the business owner.'),
 ('Decision','Engineering plausibility, operational constraints and an agreed acceptance threshold.')],[130,WIDTH-130])
p('If a scenario is marked inconsistent after a mapping update, review and save an appropriate latest scenario version before creating new scenario data. Existing datasets and saved runs retain their original links. Validation and segment results currently remain session-only.','small')

title(18,'Reference and next exercises')
table(['Exercise','What to compare'],[
 ('Demand Planning','Repeat the monthly baseline with a different history window and explain changes in error and sensitivity.'),
 ('Reactive Energy','Compare lagging/leading reactive-energy outlooks under explicit demand assumptions.'),
 ('Load Scheduling','Change maximum-load interval share, but do not equate this percentage with tonnes produced.'),
 ('Power Quality','Forecast daily-mean power factors, then explain why they are not aggregate engineering power factors.'),
 ('Operating Stability','Compare 90/183/365-day context and 7/14/30/45/60-day horizons using the same test design.')],[130,WIDTH-130])
h('Glossary')
p('<b>Scenario:</b> a business purpose tied to a mapping version. <b>Dataset:</b> dated historical X/Y observations for that scenario. <b>Simulation:</b> a dataset-linked planning definition with a horizon. <b>Input run:</b> saved future assumptions and a business ID. <b>Prediction run:</b> separately retained forecast values and parameters. <b>Validation:</b> a historical test against held-out actuals.')
h('Source and reproduction')
p('Sathishkumar V E, Changsun Shin and Yongyun Cho (2021). Steel Industry Energy Consumption. UCI Machine Learning Repository. DOI: <link href="https://doi.org/10.24432/C52G8C" color="#315DA0">10.24432/C52G8C</link>. License: <link href="https://creativecommons.org/licenses/by/4.0/" color="#315DA0">CC BY 4.0</link>. Dataset: <link href="https://archive.ics.uci.edu/dataset/851/steel+industry+energy+consumption" color="#315DA0">UCI dataset 851</link>.')
p('The example pack bundles the unmodified source ZIP, verifies its raw CSV hash, and records aggregation rules. The figures in this guide are a captured local result set, not live calculations. Later model/parameter/data changes may produce different values. Model outputs are not constrained by physical conservation equations or KPI input bounds.')
p('Raw CSV SHA-256: 9b1cee6f9cb9cd9df2b95814ca90a9a2ff15b7f5f1fba0fae3c643e82072eacc','small')
p('All screenshots are application captures. The displayed product is VizFlow OpsSim, developed by VJNR MoM Team.','small')

def decorate(c,doc):
    c.saveState();c.setFillColor(colors.white);c.rect(0,0,W,H,fill=1,stroke=0)
    c.translate(44,H-61);c.scale(89/logo.width,89/logo.width);renderPDF.draw(logo,c,0,0);c.restoreState()
    c.setFont('Helvetica-Bold',10);c.setFillColor(colors.HexColor(NAVY));c.drawRightString(W-44,H-38,'VizFlow OpsSim')
    c.setFont('Helvetica',7.5);c.setFillColor(colors.HexColor(MUTED));c.drawRightString(W-44,H-51,'GenAI Operational Simulator')
    c.setStrokeColor(colors.HexColor(RED));c.setLineWidth(1.3);c.line(44,H-75,W-44,H-75)
    c.setStrokeColor(colors.HexColor('#DDE5F0'));c.setLineWidth(.5);c.line(44,43,W-44,43)
    c.setFont('Helvetica',7);c.drawString(44,29,'A practical guide | Public-data learning edition | VJNR MoM Team');c.drawRightString(W-44,29,str(doc.page))

doc=SimpleDocTemplate(str(OUT),pagesize=A4,leftMargin=44,rightMargin=44,topMargin=94,bottomMargin=56,
                      title='VizFlow OpsSim | A practical guide',author='VJNR MoM Team')
doc.build(story,onFirstPage=decorate,onLaterPages=decorate)
public=ASSETS.parent/'vizflow-opssim-practical-guide.pdf';copyfile(OUT,public)
subprocess.run([which('pdftoppm'),'-scale-to','1400','-png',str(OUT),str(ASSETS/'page')],check=True,capture_output=True)
from pypdf import PdfReader
count=len(PdfReader(OUT).pages)
for n in range(1,count+1):
    padded=ASSETS/f'page-{n:02}.png';target=ASSETS/f'page-{n}.png'
    if padded!=target and padded.exists():padded.replace(target)
(ASSETS/'manifest.json').write_text(json.dumps({'pages':count,'chapters':chapters},indent=2))
print(f'Created {count} pages: {OUT}')
