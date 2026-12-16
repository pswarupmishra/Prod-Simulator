"""Build the repository-hosted executive PDF. Run with the project's Python env."""
from pathlib import Path
from shutil import copyfile, which
import subprocess
from xml.sax.saxutils import escape

from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.graphics import renderPDF
from svglib.svglib import svg2rlg

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/pdf/vizflow-opssim-solution-overview.pdf'
PUBLIC = ROOT / 'frontend/public/documents/vizflow-opssim-solution-overview.pdf'
W, H = 960, 540
NAVY, BLUE, CYAN, RED = '#20377E', '#315DA0', '#26B8DE', '#D51D35'
INK, MUTED, PALE, GREEN = '#243653', '#60718B', '#EEF4FC', '#087D73'
OUT.parent.mkdir(parents=True, exist_ok=True)
PUBLIC.parent.mkdir(parents=True, exist_ok=True)
c = canvas.Canvas(str(OUT), pagesize=(W, H))
c.setTitle('VizFlow OpsSim | Solution Overview')
c.setAuthor('VJNR MoM Team')
c.setSubject('Executive solution overview and illustrative steel operations simulation')
logo = svg2rlg(str(ROOT / 'frontend/public/jsw-steel-logo.svg'))


def rect(x, top, w, h, fill, radius=0, stroke=None):
    c.setFillColor(HexColor(fill))
    c.setStrokeColor(HexColor(stroke or fill))
    c.roundRect(x, H-top-h, w, h, radius, fill=1, stroke=bool(stroke))


def text(s, x, top, size=14, color=INK, bold=False):
    c.setFillColor(HexColor(color))
    c.setFont('Helvetica-Bold' if bold else 'Helvetica', size)
    c.drawString(x, H-top-size, s)


def para(s, x, top, width, size=14, color=INK, bold=False, max_h=None):
    p = Paragraph(s, ParagraphStyle('body', fontName='Helvetica-Bold' if bold else 'Helvetica',
                  fontSize=size, leading=size*1.36, textColor=HexColor(color)))
    _, height = p.wrap(width, H)
    if max_h is not None and height > max_h:
        raise ValueError(f'Text exceeds allocated height: {s[:70]} ({height} > {max_h})')
    p.drawOn(c, x, H-top-height)
    return height


def brand():
    c.saveState()
    c.translate(48, H-62)
    c.scale(112/logo.width, 112/logo.width)
    renderPDF.draw(logo, c, 0, 0)
    c.restoreState()
    text('VizFlow OpsSim', 706, 28, 13, NAVY, True)
    text('GenAI Operational Simulator', 706, 46, 9, MUTED)
    rect(48, 76, 864, 2, RED)


def frame(number, title, subtitle, source='Source: VizFlow OpsSim implemented capabilities, 16 December 2026'):
    rect(0, 0, W, H, '#FFFFFF')
    brand()
    text(title, 48, 94, 28, NAVY, True)
    if c.stringWidth(title, 'Helvetica-Bold', 28) > 864:
        raise ValueError('Title too wide: '+title)
    para(subtitle, 48, 133, 860, 12, MUTED, max_h=40)
    rect(48, 494, 864, 1, '#DDE5F0')
    text(source, 48, 502, 7.5, MUTED)
    text('Developed by VJNR MoM Team', 48, 517, 7.5, MUTED)
    text(f'{number:02}', 891, 510, 10, NAVY, True)


def done():
    c.showPage()


def screenshot(name, x=48, top=178, width=552):
    """Embed the original capture without cropping or changing its proportions."""
    image = ImageReader(str(PUBLIC.parent / 'screenshots' / name))
    iw, ih = image.getSize()
    height = width * ih / iw
    rect(x-3, top-3, width+6, height+6, '#FFFFFF', 4, '#DDE5F0')
    c.drawImage(image, x, H-top-height, width, height, mask='auto')


def table(headers, rows, widths, top=184, row_h=66, size=13):
    x=48
    for label,w in zip(headers,widths):
        rect(x,top,w,34,NAVY)
        text(label,x+12,top+9,10,'#FFFFFF',True)
        x+=w
    for i,row in enumerate(rows):
        x=48
        for j,(value,w) in enumerate(zip(row,widths)):
            rect(x,top+34+i*row_h,w,row_h, '#F0F5FC' if i%2==0 else '#FFFFFF',stroke='#DFE7F2')
            para(value,x+12,top+46+i*row_h,w-24,size,NAVY if j==0 else INK,bold=j==0,max_h=row_h-18)
            x+=w


# 1. Cover: JSW-style corporate template, editable vector artwork and type.
rect(0,0,W,H,'#FFFFFF')
brand()
text('EXECUTIVE SOLUTION OVERVIEW',48,112,11,BLUE,True)
para('Test tomorrow\'s<br/>operating plan today',48,153,545,42,NAVY,True,max_h=160)
para('VizFlow AI brings operating assumptions and forecast evidence into one planning workspace',48,306,500,19,MUTED,max_h=90)
text('For CIO and COO discussion',48,437,13,NAVY,True)
text('16 December 2026',48,462,11,MUTED)
rect(625,112,287,364,NAVY,12)
# Stylized steel coil, a vector illustration rather than a plant photograph.
c.saveState()
for radius in range(104,36,-11):
    c.setStrokeColor(HexColor('#63BED8' if radius%2 else '#9AB9E5'))
    c.setLineWidth(5)
    c.ellipse(762-radius*.8, H-286-radius,762+radius*.8,H-286+radius,stroke=1,fill=0)
c.setStrokeColor(HexColor(CYAN));c.setLineWidth(9)
c.line(758,H-388,876,H-388)
c.restoreState()
text('Operational decisions',651,414,15,'#FFFFFF',True)
text('Grounded in your KPI history',651,439,11,'#C8D9F3')
text('Developed by VJNR MoM Team',48,512,9,MUTED)
done()

# 2. Executive note.
frame(2,'Bring the plan and its assumptions into one review',
      'An evaluation workbench for steel operations teams deciding how to respond to changing inputs')
para('The management question',48,190,430,13,BLUE,True)
para('Can we protect output when supply or availability changes?',48,218,475,26,NAVY,True,max_h=110)
para('Teams can create alternative input paths, estimate the resulting KPI outlook, and inspect the evidence before selecting a plan.',48,340,450,16,INK,max_h=90)
for top,kicker,heading,body in [
    (187,'COO','Make assumptions visible','Compare production and yield outlooks against explicit supply and outage assumptions.'),
    (322,'CIO','Keep the planning context controlled','Use named users, group permissions and workspace/site/process/plant access. Retain saved runs and prediction identities.')]:
    rect(563,top,349,125,PALE,8)
    text(kicker,581,top+12,10,BLUE,True)
    text(heading,581,top+32,17,NAVY,True)
    para(body,581,top+61,310,13,max_h=58)
done()

# 3. Workflow.
frame(3,'One library context connects the full workflow',
      'Workspace, site, process and plant remain the reference point for setup and access')
screenshot('workbook.png')
for top,heading,body in [
    (184,'01 / KPI foundation','Configure units and limits, define KPIs, and map predictors to outcomes.'),
    (278,'02 / Scenario workspace','Document the purpose, prepare historical data and inspect its quality.'),
    (372,'03 / Simulation workspace','Create future input paths, predict outcomes and review the evidence.')]:
    text(heading,626,top,16,NAVY,True)
    para(body,626,top+29,280,12.5,max_h=58)
text('PRODUCT VIEW / Workbook landing page',626,463,9,BLUE,True)
done()

# 4. Illustrative case.
frame(4,'Start with a 30-day hot-rolling planning question',
      'Illustrative example only. Values below define a demonstration setup, not measured plant performance',
      'Source: Illustrative HSM planning case and implemented application workflow')
rect(48,181,864,43,PALE,6)
text('Production / VJNR / Hot Rolling / HSM-2',64,194,16,NAVY,True)
table(['SETUP','BUSINESS CHOICE','WHAT THE USER ENTERS'],[
    ['Historical dataset','366 daily observations','Slab supply, scheduled outage, production and prime yield'],
    ['X predictors','Inputs the planner can vary','Slab supply (MT/day) and scheduled outage (h/day)'],
    ['Y predictions','Outcomes to review','Production (MT/day) and prime yield (%)'],
    ['Planning horizon','30 future daily periods','Simulation name, description and configured period count'],
],[170,252,442],top=240,row_h=48,size=12)
para('Question: how does a constrained supply plan change the outlook relative to the baseline?',48,478,864,10,NAVY,True)
done()

# 5. Methods.
frame(5,'Choose how each future input path takes shape',
      'The column-header popup supports statistical distributions, time-series prediction and Monte Carlo')
screenshot('pattern-selection.png')
for top,title,body in [
    (183,'Distribution','Set a statistical shape and operating range. Generated cells remain editable.'),
    (266,'Time series','Use VizFlow AI to extend the KPI history into the next 30 periods.'),
    (349,'Monte Carlo','Sample historical input variability. Track completed paths while the grid is populated.')]:
    text(title,626,top,19,NAVY,True)
    para(body,626,top+30,280,12.5,max_h=55)
para('Click an X column header, select a pattern, configure its parameters, then populate the column. Alternatively select Time Series or MC.',626,440,280,9,MUTED,max_h=42)
done()

# 6. End-to-end business workflow.
frame(6,'From scenario selection to a simulation run',
      'A guided business workflow: establish the historical base, define future inputs, then review the outlook')
steps=[
    ('01','Select scenario','Choose workspace, site, process and plant. Select the scenario and check its KPI mapping.'),
    ('02','Prepare historical data','Select a saved scenario dataset or build one using dates, an editable grid or CSV. Review X and Y history.'),
    ('03','Create the simulation','Create a group, assign the dataset, name the simulation and configure the number of future periods.'),
    ('04','Prepare future X inputs','Add a simulation run. Click each X header: choose a distribution pattern, Time Series or MC; review and edit cells.'),
    ('05','Save the simulation run','Enter the run name and required description. Save future X values against the unique business run ID.'),
    ('06','Run and review prediction','Review Model Parameters, run prediction, then inspect Y uncertainty bands, graphs, correlation and the PDF report.')]
for i,(number,heading,body) in enumerate(steps):
    column=i%3
    row=i//3
    x=48+column*296
    top=183+row*151
    rect(x,top,272,132,PALE,8)
    text(number,x+14,top+11,12,BLUE,True)
    text(heading,x+14,top+34,15,NAVY,True)
    para(body,x+14,top+60,244,11.5,max_h=68)
    if column<2:
        text('>',x+278,top+55,18,BLUE,True)
text('Read left to right across each row. Saved prediction runs retain their own parameters and results.',48,478,10,MUTED)
done()

# 6. Scenario comparison setup.
frame(7,'Build comparable runs from the same historical base',
      'Illustrative input design. Each run keeps the same library context, mapping and 30-day horizon',
      'Source: Illustrative planning assumptions. No output uplift or commercial return is claimed')
table(['RUN','SLAB SUPPLY INPUT','OUTAGE INPUT','REVIEW QUESTION'],[
    ['Baseline outlook','Time-series median for 30 periods','2 h/day, entered manually','What does the history-led input path imply?'],
    ['Supply constraint','Normal: 16,000 MT/day, SD 400, bounds 14,500-17,500','4 h/day, entered manually','How does the outlook change with tighter inputs?'],
    ['Variability case','MC: 10,000 historical-bootstrap paths, one selected path','2 h/day, entered manually','What does a plausible sampled input path imply?'],
],[155,265,175,269],top=185,row_h=74,size=12)
rect(48,452,864,31,PALE,5)
text('Populate X  >  review the grid  >  save name and purpose  >  predict Y  >  compare the evidence',61,461,12,NAVY,True)
done()

# 7. Review discipline with native vector chart (schematic, explicitly not output).
frame(8,'Challenge the forecast before relying on the plan',
      'Rolling historical validation compares predicted Y against actual outcomes from held-out periods')
screenshot('validation.png',top=174,width=540)
text('WHAT LEADERS CAN INSPECT',614,177,11,BLUE,True)
for i,(head,body) in enumerate([
    ('Prediction versus actual','Interactive Y lines, P10/P50/P90 bounds and variance tooltips'),
    ('Error and bias','MAE, RMSE, WAPE, signed bias and interval coverage'),
    ('Relationship stability','X-Y correlations by scope with deterministic review notes')]):
    top=207+i*72
    text(head,614,top,16,NAVY,True)
    para(body,614,top+25,292,12,max_h=44)
para('366 daily rows / 50% window = 183 context periods. A 30-period horizon yields 7 test segments.',614,426,292,10,MUTED,max_h=42)
para('Demo results shown, not plant-performance claims. Held-out X inputs are known. Correlation is not causation. Segment results remain in the open dialog.',48,483,864,7.5,MUTED)
done()

# 8. Architecture and boundaries.
frame(9,'Give IT a controlled path from pilot to scale',
      'Current application controls provide a starting point for an enterprise deployment review')
table(['CONTROL AREA','AVAILABLE IN THE APP','DEPLOYMENT CONSIDERATION'],[
    ['Access','Named users, groups and operation permissions. Multiple workspace and context grants.','Superadmin is unrestricted. AD mapping remains future work.'],
    ['Data separation','Primary SQLite or external PostgreSQL. Dedicated demo SQLite.','Persist Docker volumes. Migrate existing data/users separately.'],
    ['Prediction records','Saved run identity, creator, timestamp, parameters and separate prediction runs.','Define retention, backup and operational monitoring policies.'],
    ['Local execution','Docker/WSL CPU path, architecture-aware backend and cached weights.','Review model-use eligibility and resource sizing before rollout.'],
],[152,358,354],top=181,row_h=65,size=12)
para('Readiness boundary: this release is an evaluation workbench. Production/commercial rollout requires model-use eligibility review, plant validation, security review and operations hardening.',48,479,864,8.5,MUTED)
done()

# 9. Close with a decision and a scorecard, no unsubstantiated ROI.
frame(10,'Sponsor one HSM planning pilot with clear exit gates',
      'COO owns the decision and KPI validity. CIO owns the access, deployment and integration review')
para('Pilot scope',48,190,260,14,BLUE,True)
para('One plant context<br/>Two X inputs<br/>Two Y outcomes<br/>A 30-day planning horizon',48,223,280,24,NAVY,True,max_h=170)
para('Measure value against today\'s process',386,190,525,14,BLUE,True)
criteria=[('Decision usefulness','Can planners explain the assumptions and choose an action?'),
          ('Forecast quality','Do agreed holdout-error and bias limits support the use case?'),
          ('Process effort','Does measured preparation/review time improve versus the baseline?'),
          ('Control readiness','Do access, data, model-use and deployment reviews pass?')]
for i,(head,body) in enumerate(criteria):
    top=225+i*54
    text(head,386,top,15,NAVY,True)
    para(body,386,top+21,520,12,max_h=34)
rect(48,455,864,30,NAVY,5)
text('Next decision: nominate the plant owner and data owner, then agree the pilot acceptance criteria',60,464,12,'#FFFFFF',True)
done()
c.save()
copyfile(OUT, PUBLIC)
renderer = which('pdftoppm')
if not renderer:
    raise RuntimeError('Install Poppler (pdftoppm) to regenerate the in-app slide previews.')
preview_dir = PUBLIC.parent / 'solution-overview'
preview_dir.mkdir(parents=True, exist_ok=True)
subprocess.run([renderer, '-scale-to', '1600', '-png', str(OUT), str(preview_dir / 'page')],
               check=True, capture_output=True)
# Poppler pads page numbers once the document reaches ten pages; the viewer
# intentionally uses stable unpadded URLs.
for number in range(1, 11):
    padded = preview_dir / f'page-{number:02}.png'
    target = preview_dir / f'page-{number}.png'
    if padded != target and padded.exists():
        padded.replace(target)
print(f'Created 10-page executive PDF: {OUT}')
