"""Offline, additive public-data catalogue. Only the Demo database is targeted."""
import hashlib
import json
import statistics
from datetime import date, timedelta
from pathlib import Path
from threading import Lock

from sqlalchemy import select, func

from .cli.public_energy_example import prepare_daily, FIELDS, CREDIT
from .db import DemoSessionLocal
from .models import (KPILibraryScope, KPIConfigOption, KPIDefinition, KPIMap,
                     ScenarioDefinition, HistoricalDataset, SimulationGroup,
                     SimulationDefinition, SimulationInputRun, SimulationVariableConfig)

PACK = 'public-steel-pack-v1'
LOAD_LOCK = Lock()
CASES = [
    ('demand', 'Demand Planning', 'Electricity demand outlook',
     ['lagging_pf','leading_pf','maximum_load_share'],
     ['energy_kwh','lagging_kvarh','leading_kvarh'],
     ['What electricity and reactive energy should be budgeted?',
      'How sensitive is demand to better lagging power factor?',
      'How sensitive is demand to a different leading power factor?',
      'How does a combined power-factor stress case compare with baseline?']),
    ('reactive', 'Reactive Energy', 'Reactive-energy balance',
     ['energy_kwh','lagging_pf','maximum_load_share'],
     ['lagging_kvarh','leading_kvarh','leading_pf'],
     ['What lagging and leading reactive-energy demand is expected?',
      'How does a higher electricity-load assumption change the outlook?',
      'How does a lower lagging power-factor assumption change the outlook?',
      'How does combined high load and changed power factor affect the outlook?']),
    ('loadmix', 'Load Scheduling', 'Load-mix planning',
     ['maximum_load_share','lagging_pf','lagging_kvarh'],
     ['energy_kwh','leading_kvarh','leading_pf'],
     ['What is the demand outlook at the recent weekday load mix?',
      'How does increased maximum-load exposure change predicted demand?',
      'How does reduced lagging power factor change the outlook?',
      'How does a combined load-mix and power-factor change compare?']),
    ('quality', 'Power Quality', 'Electrical power-quality outlook',
     ['energy_kwh','lagging_kvarh','leading_kvarh'],
     ['lagging_pf','leading_pf','maximum_load_share'],
     ['What power-factor patterns are expected at recent energy levels?',
      'How sensitive are predicted patterns to higher electricity demand?',
      'How sensitive are predicted patterns to lower lagging reactive energy?',
      'How does a combined demand/reactive-energy change compare?']),
    ('stability', 'Operating Stability', 'Short-window operating stability',
     ['maximum_load_share','leading_pf','lagging_pf'],
     ['energy_kwh','lagging_kvarh','leading_kvarh'],
     ['Does the short-window baseline differ from the full-year baseline?',
      'How sensitive is the outlook to greater maximum-load exposure?',
      'How sensitive is the outlook to lower leading power factor?',
      'How stable is the combined sensitivity across horizons and history windows?']),
]
PROFILES = [('Weekly review',365,7),('Fortnight outlook',365,14),
            ('Monthly plan',365,30),('Recent operating regime',183,45),
            ('Short-history stress test',90,60)]


def _option(db,kind,value):
    if not db.scalar(select(KPIConfigOption.id).where(KPIConfigOption.unit_id=='HSM-2',KPIConfigOption.kind==kind,KPIConfigOption.value==value)):
        db.add(KPIConfigOption(unit_id='HSM-2',kind=kind,value=value,label=value))


def seed_pack(db,daily,digest, *, catalogue=None, commit=True):
    pack = catalogue['pack'] if catalogue else PACK
    fields = catalogue['fields'] if catalogue else FIELDS
    cases = catalogue['cases'] if catalogue else CASES
    plant = catalogue['plant'] if catalogue else 'DAEWOO-Reference'
    credit = catalogue['credit'] if catalogue else CREDIT
    profiles = catalogue['profiles'] if catalogue else PROFILES
    current=db.scalar(select(SimulationVariableConfig).where(SimulationVariableConfig.unit_id=='HSM-2',SimulationVariableConfig.is_latest.is_(True)))
    if current and (current.max_x<3 or current.max_y<3):
        raise ValueError('Public examples need at least 3 X and 3 Y variables. Increase Simulation Variables in KPI configuration, then retry. Existing limits were not changed.')
    # Persist the normal default without modifying an existing configuration.
    if not current:
        last_version=db.scalar(select(func.max(SimulationVariableConfig.version)).where(SimulationVariableConfig.unit_id=='HSM-2')) or 0
        db.add(SimulationVariableConfig(unit_id='HSM-2',version=last_version+1,max_x=10,max_y=10,created_by=pack))
    category = catalogue['category'] if catalogue else 'Electrical Energy'
    for kind,value in [('workspace','Production'),('site','PUBLIC-UCI'),('plant',plant),('category',category),('data_type','number')]:
        _option(db,kind,value)
    for unit in {f[2] for f in fields}:
        _option(db,'unit',unit)
    added=0
    for slug,process,title,x_codes,y_codes,questions in cases:
        _option(db,'process',process)
        scope=db.scalar(select(KPILibraryScope).where(KPILibraryScope.unit_id=='HSM-2',KPILibraryScope.workspace=='Production',KPILibraryScope.site=='PUBLIC-UCI',KPILibraryScope.process==process,KPILibraryScope.plant==plant))
        if not scope:
            scope=KPILibraryScope(unit_id='HSM-2',workspace='Production',site='PUBLIC-UCI',process=process,plant=plant)
            db.add(scope);db.flush()
        if db.scalar(select(ScenarioDefinition.id).where(ScenarioDefinition.library_scope_id==scope.id,ScenarioDefinition.created_by==pack)):
            continue
        definitions={}
        for code,name,unit,aggregation,_ in fields:
            kpi=KPIDefinition(unit_id='HSM-2',library_scope_id=scope.id,set_version=1,kpi_id='public_'+code,name=name,
                category=category,data_type='number',engineering_unit=unit,lower_bound=min(0,min(r[code] for r in daily)),
                upper_bound=100 if unit=='%' else max(r[code] for r in daily)*1.5,
                average_value=statistics.mean(r[code] for r in daily),aggregation=aggregation,formula_dependencies=[])
            db.add(kpi);definitions[code]=kpi
        db.flush()
        x_ids=[definitions[k].id for k in x_codes];y_ids=[definitions[k].id for k in y_codes]
        mapping=KPIMap(library_scope_id=scope.id,name=title+' | Six-KPI mapping',description='Three scenario assumptions mapped to three outcomes. Daily measured source data; observational sensitivities, not causal intervention estimates.',
            x_kpi_ids=x_ids,y_kpi_ids=y_ids,content_hash=hashlib.sha256(json.dumps([x_ids,y_ids]).encode()).hexdigest(),created_by=pack)
        db.add(mapping);db.flush()
        scenario=ScenarioDefinition(library_scope_id=scope.id,kpi_map_version_id=mapping.id,name='Public example | '+title,
            description=' '.join(f'Q{i+1}: {q}' for i,q in enumerate(questions))+' '+(catalogue['short_credit'] if catalogue else 'Source: UCI C52G8C, CC BY 4.0. Same observed reference facility; scenario inputs are hypothetical.'),created_by=pack)
        db.add(scenario);db.flush()
        datasets={}
        for count in sorted({p[1] for p in profiles}, reverse=True):
            source=daily[-count:]
            dataset=HistoricalDataset(dataset_code=f'PUB-{slug.upper()}-{count}-2018',scenario_definition_id=scenario.id,
                start_date=date.fromisoformat(source[0]['date']),end_date=date.fromisoformat(source[-1]['date']),interval='day',
                values=[{'date':r['date'],**{definitions[k].id:r[k] for k,*_ in fields}} for r in source],source='csv',created_by=pack,
                description=(f'{count} daily rows ending {source[-1]["date"]}. '+(catalogue['method'] if catalogue else 'Energy=sum; power factors=arithmetic mean; maximum-load share=label count/96.')+f' Source SHA256 {digest}. '+credit)[:1000])
            db.add(dataset);db.flush();datasets[count]=dataset
        group=SimulationGroup(library_scope_id=scope.id,name='Public examples | '+title,
            description='Five horizon/history profiles, each with four named hypothetical input runs. Public reference data, not JSW operational measurements. '+(catalogue['short_credit'] if catalogue else 'Source: UCI steel-energy dataset.'),created_by=pack)
        db.add(group);db.flush()
        for pos,(profile,count,horizon) in enumerate(profiles):
            simulation=SimulationDefinition(simulation_group_id=group.id,historical_dataset_id=datasets[count].id,
                name=f'{title} | {profile}',description=f'{horizon}-day horizon with {count} historical days. Four questions are recorded on the scenario and named runs. Baseline uses trailing four matching weekdays. Use Validation to inspect holdout error before interpreting sensitivity.',
                configuration={'number_of_periods':horizon},position=pos,created_by=pack)
            db.add(simulation);db.flush()
            for case in range(4):
                inputs=[]
                for step in range(1,horizon+1):
                    future=date.fromisoformat(daily[-1]['date'])+timedelta(days=step)
                    peers=[r for r in daily[-28:] if date.fromisoformat(r['date']).weekday()==future.weekday()]
                    row={'date':future.isoformat()}
                    for j,code in enumerate(x_codes):
                        base=statistics.mean(r[code] for r in peers)
                        change=(5 if case==1 and j==0 else -5 if case==2 and j==1 else 10 if case==3 and j<2 else 0)
                        unit=next(f[2] for f in fields if f[0]==code)
                        value=base+change if unit=='%' else base*(1+change/100)
                        row[definitions[code].id]=max(0,min(100,value)) if unit=='%' else max(definitions[code].lower_bound,value)
                    inputs.append(row)
                changed=('No driver changes.' if case==0 else
                         f'{definitions[x_codes[0]].name}: +5 points/%.' if case==1 else
                         f'{definitions[x_codes[1]].name}: -5 points/%.' if case==2 else
                         'First two input drivers: +10 points/% each.')
                db.add(SimulationInputRun(simulation_id=simulation.id,historical_dataset_id=datasets[count].id,
                    run_code=f'PUB-{slug.upper()}-{pos+1}-Q{case+1}',name=['Baseline','Driver 1 sensitivity','Driver 2 sensitivity','Combined stress'][case],
                    description=questions[case]+' '+changed+' Percent units use percentage-point adjustments; other units use relative percent. Bounds 0–100 apply to percentages. Inputs are hypothetical; no guaranteed savings.',
                    interval='day',number_of_periods=horizon,values=inputs,created_by=pack))
        added+=1
    if commit:
        db.commit()
    else:
        db.flush()
    def count(model):
        return db.scalar(select(func.count()).select_from(model).where(model.created_by==pack)) or 0
    return {'added_scenarios':added,'scenarios':count(ScenarioDefinition),'datasets':count(HistoricalDataset),
            'groups':count(SimulationGroup),'simulations':count(SimulationDefinition),'runs':count(SimulationInputRun),
            'kpis':len(fields)*len(cases),'mapping_count':count(KPIMap),'source':credit,
            'prediction_note':'Input runs are ready. Use Run prediction to generate AI results; no fabricated predictions are preloaded.'}


def load_public_pack():
    if not LOAD_LOCK.acquire(blocking=False):
        raise RuntimeError('Public examples are already loading. Please wait.')
    try:
        daily,digest=prepare_daily(Path(__file__).parent/'assets/steel-energy-uci.zip')
        if digest!='9b1cee6f9cb9cd9df2b95814ca90a9a2ff15b7f5f1fba0fae3c643e82072eacc':
            raise ValueError('Bundled public dataset failed its source checksum.')
        with DemoSessionLocal() as db:
            return seed_pack(db,daily,digest)
    finally:
        LOAD_LOCK.release()


def operations_catalogue():
    """Prepared extracts ship inside the package, so Docker needs no download."""
    import zipfile
    with zipfile.ZipFile(Path(__file__).parent/'assets/public-operations.zip') as archive:
        return json.loads(archive.read('catalogue.json'))


def seed_operations(db):
    summaries=[]
    for item in operations_catalogue():
        summaries.append(seed_pack(db,item['daily'],item['digest'],catalogue=item,commit=False))
    db.commit()
    return {**{key:sum(s[key] for s in summaries) for key in
               ['added_scenarios','scenarios','datasets','groups','simulations','runs','kpis','mapping_count']},
            'sources':4,'prediction_note':'Prepared inputs only. Run prediction to generate AI results.'}


def load_operations_pack():
    if not LOAD_LOCK.acquire(blocking=False):
        raise RuntimeError('Public examples are already loading. Please wait.')
    try:
        with DemoSessionLocal() as db:
            return seed_operations(db)
    finally:
        LOAD_LOCK.release()
