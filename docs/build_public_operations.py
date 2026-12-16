"""Prepare compact, attributed daily extracts from four official UCI ZIPs.

Download archives to /private/tmp/{bike,appliances,beijing,traffic}.zip first.
Run: .venv/bin/python docs/build_public_operations.py
No network or database changes are performed by this reproducible build step.
"""
import csv
import gzip
import hashlib
import io
import json
import math
import statistics as st
import zipfile
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

OUT=Path(__file__).resolve().parents[1]/'vizflow/assets/public-operations.zip'

def read(slug, suffix):
    with zipfile.ZipFile(f'/private/tmp/{slug}.zip') as archive:
        if slug=='beijing':
            nested=next(n for n in archive.namelist() if n.endswith('.zip'))
            archive=zipfile.ZipFile(io.BytesIO(archive.read(nested)))
        raw=archive.read(next(n for n in archive.namelist() if n.endswith(suffix)))
    if suffix.endswith('.gz'): raw=gzip.decompress(raw)
    return list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))),hashlib.sha256(raw).hexdigest()

def longest(rows):
    best=[];current=[]
    for row in sorted(rows,key=lambda r:r['date']):
        if current and date.fromisoformat(row['date'])-date.fromisoformat(current[-1]['date'])!=timedelta(days=1): current=[]
        current.append(row)
        if len(current)>len(best): best=current[:]
    if len(best)<60: raise ValueError(f'Insufficient contiguous history: {len(best)}')
    return best[-365:]

def field(code,name,unit,aggregation='mean'): return [code,name,unit,aggregation,None]
packs=[]
def add(slug,title,plant,category,fields,rows,digest,credit,url,method,questions):
    rows=longest(rows)
    codes=[f[0] for f in fields]
    count=len(rows)
    packs.append(dict(pack=f'public-{slug}-v1',plant=plant,category=category,fields=fields,
        cases=[[slug,title,title,codes[:3],codes[3:],questions]],
        profiles=[['Weekly review',count,7],['Fortnight outlook',count,14],['Monthly plan',count,30],
                  ['Recent operating regime',min(count,90),14],['Short-history stress test',min(count,60),7]],
        credit=credit+' CC BY 4.0. '+url,short_credit=credit+' CC BY 4.0. Public reference data; hypothetical inputs.',
        url=url,method=method,digest=digest,daily=rows))
    print(slug,count,rows[0]['date'],rows[-1]['date'])

raw,digest=read('bike','day.csv')
add('bike','Mobility demand planning','Capital-Bikeshare','Mobility',[
    field('temperature','Temperature index','index'),field('humidity','Relative humidity','%'),field('wind','Wind speed','km/h'),
    field('casual','Casual rentals','rentals','sum'),field('registered','Registered rentals','rentals','sum'),field('total','Total rentals','rentals','sum')],
    [dict(date=r['dteday'],temperature=float(r['temp']),humidity=100*float(r['hum']),wind=67*float(r['windspeed']),
          casual=float(r['casual']),registered=float(r['registered']),total=float(r['cnt'])) for r in raw],digest,
    'Fanaee-T (2013), UCI Bike Sharing, DOI 10.24432/C5W894.',
    'https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset',
    'Official daily records. Temperature remains source normalized index (not Celsius); humidity x100; wind x67 km/h. Longest contiguous window, at most 365 days. Total=casual+registered, not independent outcomes.',
    ['What rental volumes should operations plan for?', 'How does a warmer temperature index change the outlook?',
     'How does lower humidity change the outlook?', 'How do combined weather assumptions change the rental mix?'])

raw,digest=read('appliances','energydata_complete.csv');groups=defaultdict(list)
for r in raw: groups[r['date'][:10]].append(r)
rows=[]
for day,rs in groups.items():
    if len(rs)!=144 or len({r['date'] for r in rs})!=144: continue
    rows.append(dict(date=day,outdoor=st.mean(float(r['T_out']) for r in rs),humidity=st.mean(float(r['RH_out']) for r in rs),
        wind=st.mean(float(r['Windspeed']) for r in rs),appliances=sum(float(r['Appliances']) for r in rs)/1000,
        lights=sum(float(r['lights']) for r in rs)/1000,indoor=st.mean(float(r['T1']) for r in rs)))
add('appliances','Building energy planning','Belgium-Low-Energy-House','Building Energy',[
    field('outdoor','Outdoor temperature','°C'),field('humidity','Outdoor humidity','%'),field('wind','Wind speed','m/s'),
    field('appliances','Daily appliance energy','kWh','sum'),field('lights','Daily lighting energy','kWh','sum'),field('indoor','Kitchen temperature','°C')],
    rows,digest,'Candanedo (2017), UCI Appliances Energy Prediction, DOI 10.24432/C5VC8G.',
    'https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction',
    'Only complete 144-reading days retained. Recorded 10-minute Wh values summed /1000 to daily kWh; temperatures, humidity and wind arithmetic means. No imputation. Residential reference, not industrial building measurements.',
    ['What appliance and lighting energy should be budgeted?', 'How does higher outdoor temperature affect the outlook?',
     'How does lower outdoor humidity affect the outlook?', 'How does a combined weather change affect energy and indoor temperature?'])

raw,digest=read('beijing','PRSA_Data_Aotizhongxin_20130301-20170228.csv');groups=defaultdict(list)
for r in raw: groups[date(int(r['year']),int(r['month']),int(r['day'])).isoformat()].append(r)
rows=[]
columns=['TEMP','PRES','WSPM','PM2.5','PM10','NO2']
for day,rs in groups.items():
    if len(rs)!=24 or len({r['hour'] for r in rs})!=24: continue
    values={c:[float(r[c]) for r in rs if r[c]!='NA'] for c in columns}
    # Allow partial pollutant coverage, but never fabricate values or bridge missing days.
    if min(map(len,values.values()))<18: continue
    rows.append(dict(date=day,**{c:st.mean(v) for c,v in values.items()}))
add('beijing','Air quality outlook','Beijing-Aotizhongxin','Environment',[
    field('TEMP','Air temperature','°C'),field('PRES','Atmospheric pressure','hPa'),field('WSPM','Wind speed','m/s'),
    field('PM2.5','Fine particulate concentration','µg/m³'),field('PM10','Coarse particulate concentration','µg/m³'),field('NO2','Nitrogen dioxide concentration','µg/m³')],
    rows,digest,'Chen (2017), UCI Beijing Multi-Site Air Quality, DOI 10.24432/C5RK5G.',
    'https://archive.ics.uci.edu/dataset/501/beijing+multi+site+air+quality+data',
    'Aotizhongxin station only. Daily means require 24 unique hourly rows and >=18 valid readings per KPI; NA omitted, no imputation. Longest contiguous retained window, at most 365 days. Partial-day pollutant coverage may bias daily means.',
    ['What particulate and NO2 patterns should monitoring teams expect?', 'How does higher temperature change the outlook?',
     'How does lower pressure change the outlook?', 'How does a combined weather assumption affect pollutant concentrations?'])

raw,digest=read('traffic','.csv.gz');hours={}
for r in raw:
    # Multiple weather labels can repeat one observed traffic hour. Retain first source row.
    hours.setdefault(r['date_time'],r)
groups=defaultdict(list)
for r in hours.values():
    if not 180<float(r['temp'])<340 or not 0<=float(r['rain_1h'])<=500: continue
    groups[r['date_time'][:10]].append(r)
rows=[]
for day,rs in groups.items():
    if len(rs)<18: continue
    traffic=[float(r['traffic_volume']) for r in rs]
    rows.append(dict(date=day,temp=st.mean(float(r['temp']) for r in rs),rain=st.mean(float(r['rain_1h']) for r in rs),
        cloud=st.mean(float(r['clouds_all']) for r in rs),volume=st.mean(traffic),peak=max(traffic),variability=st.pstdev(traffic)))
add('traffic','Transport capacity planning','Minnesota-I94-Station301','Transport',[
    field('temp','Air temperature','K'),field('rain','Mean hourly rainfall','mm'),field('cloud','Cloud cover','%'),
    field('volume','Mean hourly traffic','vehicles/h'),field('peak','Peak hourly traffic','vehicles/h','max'),field('variability','Hourly traffic variability','vehicles/h')],
    rows,digest,'Hogue (2019), UCI Metro Interstate Traffic Volume, DOI 10.24432/C5X60B.',
    'https://archive.ics.uci.edu/dataset/492/metro+interstate+traffic+volume',
    'First row per timestamp removes repeated weather-label hours. Exclude temperature outside (180,340) K and rain outside [0,500] mm; require >=18 valid hours/day. Means, observed peak, population traffic SD; no imputation. Longest contiguous window <=365 days; coverage may bias daily statistics.',
    ['What hourly throughput and peak capacity should be planned?', 'How does higher temperature change expected traffic?',
     'How does lower rainfall change the outlook?', 'How does combined weather stress affect mean, peak and variability?'])

for p in packs:
    assert all(math.isfinite(r[f[0]]) for r in p['daily'] for f in p['fields'])
OUT.parent.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(OUT,'w',zipfile.ZIP_DEFLATED) as z:
    z.writestr('catalogue.json',json.dumps(packs,ensure_ascii=False,allow_nan=False,indent=2))
print(OUT)
