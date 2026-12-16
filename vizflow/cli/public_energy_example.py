"""Add (never reset) a source-attributed UCI steel-energy example to Demo SQLite.

Usage: python -m vizflow.cli.public_energy_example --archive /path/to/uci.zip [--predict]
"""
import argparse
import csv
import hashlib
import io
import json
import math
import statistics
import zipfile
from collections import defaultdict
from datetime import datetime, timedelta

from sqlalchemy import select

from ..db import DemoSessionLocal
from ..models import (KPIConfigOption, KPIDefinition, KPILibraryScope, KPIMap,
                      ScenarioDefinition, HistoricalDataset, SimulationGroup,
                      SimulationDefinition, SimulationInputRun, SimulationRunPrediction)

SOURCE = 'https://archive.ics.uci.edu/dataset/851/steel+industry+energy+consumption'
CREDIT = 'Sathishkumar V E, Shin & Cho (2021), UCI, DOI 10.24432/C52G8C, CC BY 4.0.'
ACTOR = 'public-data-example'
FIELDS = [
    ('lagging_pf', 'Lagging power factor (daily mean)', '%', 'mean', 'Lagging_Current_Power_Factor'),
    ('leading_pf', 'Leading power factor (daily mean)', '%', 'mean', 'Leading_Current_Power_Factor'),
    ('maximum_load_share', 'Maximum-load interval share', '%', 'mean', None),
    ('energy_kwh', 'Daily electricity consumption', 'kWh', 'sum', 'Usage_kWh'),
    ('lagging_kvarh', 'Daily lagging reactive energy', 'kVarh', 'sum', 'Lagging_Current_Reactive.Power_kVarh'),
    ('leading_kvarh', 'Daily leading reactive energy', 'kVarh', 'sum', 'Leading_Current_Reactive_Power_kVarh'),
]
QUESTIONS = [
    ('Baseline demand', 'What electricity and reactive-energy demand should we plan for over the next 30 days?', 0, 0),
    ('Power-factor sensitivity', 'How does the outlook change if lagging power factor improves by 5 percentage points?', 5, 0),
    ('Load-mix sensitivity', 'How does the outlook change with 10 percentage points fewer maximum-load intervals?', 0, -10),
    ('Electrical stress', 'How does higher maximum-load exposure (+10 points) combined with poorer lagging power factor (-5 points) change demand?', -5, 10),
]


def prepare_daily(archive):
    """Keep source date labels: midnight is the last interval of its labelled day."""
    groups = defaultdict(list)
    with zipfile.ZipFile(archive) as z:
        raw = z.read('Steel_industry_data.csv')
    for row in csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))):
        stamp = datetime.strptime(row['date'], '%d/%m/%Y %H:%M')
        groups[stamp.date()].append((stamp.time(), row))
    days = []
    for day, records in sorted(groups.items()):
        if len(records) != 96 or len({t for t, _ in records}) != 96:
            raise ValueError(f'Incomplete or duplicate quarter-hour readings: {day}')
        item = {'date': day.isoformat()}
        for code, _, _, aggregation, column in FIELDS:
            if column is None:
                item[code] = 100 * sum(r['Load_Type'] == 'Maximum_Load' for _, r in records) / 96
            else:
                values = [float(r[column]) for _, r in records]
                if not all(math.isfinite(v) and v >= 0 for v in values):
                    raise ValueError(f'Invalid values for {column} on {day}')
                item[code] = sum(values) if aggregation == 'sum' else statistics.mean(values)
        days.append(item)
    if len(days) != 365 or any((datetime.fromisoformat(b['date'])-datetime.fromisoformat(a['date'])).days != 1 for a,b in zip(days,days[1:])):
        raise ValueError('Expected 365 consecutive complete source days.')
    return days, hashlib.sha256(raw).hexdigest()


def seed(db, daily, digest):
    options=[('workspace','Production'),('site','PUBLIC-UCI'),('process','Steel Energy'),
             ('plant','DAEWOO-Reference'),('category','Electrical Energy'),('data_type','number')]
    options += [('unit', unit) for unit in sorted({f[2] for f in FIELDS})]
    for kind,value in options:
        if not db.scalar(select(KPIConfigOption).where(KPIConfigOption.unit_id=='HSM-2', KPIConfigOption.kind==kind, KPIConfigOption.value==value)):
            db.add(KPIConfigOption(unit_id='HSM-2',kind=kind,value=value,label=value))
    existing = db.scalar(select(SimulationGroup).where(SimulationGroup.name == 'UCI Steel Energy | Four planning questions'))
    if existing:
        db.commit()
        return db.scalar(select(SimulationDefinition).where(SimulationDefinition.simulation_group_id == existing.id)), False
    scope = KPILibraryScope(unit_id='HSM-2', workspace='Production', site='PUBLIC-UCI', process='Steel Energy', plant='DAEWOO-Reference')
    db.add(scope); db.flush()
    definitions = {}
    for code, name, unit, aggregation, _ in FIELDS:
        values = [r[code] for r in daily]
        kpi = KPIDefinition(unit_id='HSM-2',library_scope_id=scope.id,set_version=1,kpi_id='uci_'+code,
            name=name,category='Electrical Energy',data_type='number',engineering_unit=unit,
            lower_bound=0,upper_bound=100 if unit=='%' else max(values)*1.5,
            average_value=statistics.mean(values),aggregation=aggregation,formula_dependencies=[])
        db.add(kpi);definitions[code]=kpi
    db.flush()
    x=[definitions[f[0]].id for f in FIELDS[:3]]; y=[definitions[f[0]].id for f in FIELDS[3:]]
    mapping=KPIMap(library_scope_id=scope.id,name='UCI electrical load and power quality',
        description='Three input assumptions (two daily-mean power factors and maximum-load share) mapped to electricity and two reactive-energy outcomes. Observational sensitivity, not an engineering savings calculation.',
        x_kpi_ids=x,y_kpi_ids=y,content_hash=hashlib.sha256(json.dumps([x,y]).encode()).hexdigest(),created_by=ACTOR)
    db.add(mapping);db.flush()
    scenario=ScenarioDefinition(library_scope_id=scope.id,kpi_map_version_id=mapping.id,
        name='Public steel energy | Demand and power-quality planning',
        description='Four questions: next-month demand; +5-point lagging power factor; -10-point maximum-load share; combined electrical stress. Six KPIs, 365 source days. '+CREDIT+' '+SOURCE,
        created_by=ACTOR)
    db.add(scenario);db.flush()
    values=[{'date':r['date'],**{definitions[code].id:r[code] for code,*_ in FIELDS}} for r in daily]
    dataset=HistoricalDataset(dataset_code='UCI-STEEL-ENERGY-2018',scenario_definition_id=scenario.id,
        start_date=datetime.fromisoformat(daily[0]['date']).date(),end_date=datetime.fromisoformat(daily[-1]['date']).date(),
        interval='day',source='csv',values=values,created_by=ACTOR,
        description=f'35,040 quarter-hour observations aggregated to 365 complete source-labelled days. Energy=sum; PF=arithmetic mean; maximum-load share=count/96. No imputation. SHA256 {digest}. '+CREDIT+' '+SOURCE)
    db.add(dataset);db.flush()
    group=SimulationGroup(library_scope_id=scope.id,name='UCI Steel Energy | Four planning questions',
        description='Public-data demonstration of electricity demand, reactive-energy requirements, power-factor and load-mix sensitivities. Not JSW plant data or causal intervention evidence.',created_by=ACTOR)
    db.add(group);db.flush()
    simulation=SimulationDefinition(simulation_group_id=group.id,historical_dataset_id=dataset.id,
        name='Steel energy | 30-day planning laboratory',configuration={'number_of_periods':30},
        description='Compare four saved input runs from the same 2018 history. Future inputs use the mean of the last four matching weekdays, then explicit sensitivity adjustments. Validate forecasts against held-out history before interpretation.',created_by=ACTOR)
    db.add(simulation);db.flush()
    last=datetime.fromisoformat(daily[-1]['date']).date()
    for index,(name,question,pf_delta,share_delta) in enumerate(QUESTIONS,1):
        inputs=[]
        for step in range(1,31):
            day=last+timedelta(days=step)
            peers=[r for r in daily[-28:] if datetime.fromisoformat(r['date']).weekday()==day.weekday()]
            row={'date':day.isoformat()}
            for code,delta in [('lagging_pf',pf_delta),('leading_pf',0),('maximum_load_share',share_delta)]:
                row[definitions[code].id]=min(100,max(0,statistics.mean(r[code] for r in peers)+delta))
            inputs.append(row)
        db.add(SimulationInputRun(simulation_id=simulation.id,historical_dataset_id=dataset.id,
            run_code=f'UCI-STEEL-2019-Q{index}',name=name,description=question+' Inputs: trailing four-week weekday means; changes in percentage points, capped at 0–100. Hypothetical sensitivity; not guaranteed savings or a causal effect.',
            interval='day',number_of_periods=30,values=inputs,created_by=ACTOR))
    db.commit()
    return simulation, True


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',required=True)
    parser.add_argument('--predict',action='store_true')
    args=parser.parse_args()
    daily,digest=prepare_daily(args.archive)
    with DemoSessionLocal() as db:
        simulation,created=seed(db,daily,digest)
        print(json.dumps({'created':created,'simulation_id':simulation.id,'days':len(daily),'source_sha256':digest}))
        if args.predict:
            from ..forecasting.timesfm3_mlx import simulation_timesfm_provider
            from ..forecasting.simulation_prediction import predict_saved_run, inference_lock
            from ..forecasting.model_parameters import ModelParameters
            dataset=db.get(HistoricalDataset,simulation.historical_dataset_id)
            scenario=db.get(ScenarioDefinition,dataset.scenario_definition_id)
            mapping=db.get(KPIMap,scenario.kpi_map_version_id)
            if not inference_lock.acquire(blocking=False):
                raise RuntimeError('Another prediction is in progress.')
            try:
                provider=simulation_timesfm_provider()
                for run in db.scalars(select(SimulationInputRun).where(SimulationInputRun.simulation_id==simulation.id).order_by(SimulationInputRun.run_code)):
                    if db.scalar(select(SimulationRunPrediction.id).where(SimulationRunPrediction.input_run_id==run.id)):
                        continue
                    values,manifest=predict_saved_run(provider,dataset,run,mapping,ModelParameters().model_dump())
                    db.add(SimulationRunPrediction(input_run_id=run.id,prediction_code='PRED-'+run.run_code,
                        values=values,manifest=manifest,created_by=ACTOR))
                    db.commit()
                    print('Saved prediction:',run.run_code,flush=True)
            finally:
                inference_lock.release()


if __name__=='__main__':
    main()
