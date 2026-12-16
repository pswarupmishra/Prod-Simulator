"""Capture real local example results for the practical guide; never invent outputs."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from datetime import datetime, timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import select
from vizflow.db import DemoSessionLocal
from vizflow.models import SimulationDefinition,SimulationGroup,SimulationInputRun,SimulationRunPrediction,HistoricalDataset,ScenarioDefinition,KPIMap,KPIDefinition
from vizflow.forecasting.timesfm3_mlx import simulation_timesfm_provider
from vizflow.forecasting.simulation_prediction import predict_saved_run, inference_lock
from vizflow.forecasting.segment_analysis import selected_validation,ValidationOptions
from vizflow.forecasting.model_parameters import ModelParameters

root=Path(__file__).resolve().parents[1]
out=root/'frontend/public/documents/practical-guide'
out.mkdir(parents=True,exist_ok=True)
with DemoSessionLocal() as db:
    sim=db.scalar(select(SimulationDefinition).where(SimulationDefinition.name=='Electricity demand outlook | Monthly plan'))
    if sim is None:raise RuntimeError('Load the public examples first.')
    dataset=db.get(HistoricalDataset,sim.historical_dataset_id)
    scenario=db.get(ScenarioDefinition,dataset.scenario_definition_id)
    mapping=db.get(KPIMap,scenario.kpi_map_version_id)
    definitions={k.id:{'id':k.id,'code':k.kpi_id,'name':k.name,'unit':k.engineering_unit} for k in db.scalars(select(KPIDefinition).where(KPIDefinition.library_scope_id==scenario.library_scope_id))}
    rows=sorted(dataset.values,key=lambda r:r['date'])
    source_stats={key:{'min':min(r[key] for r in rows),'max':max(r[key] for r in rows),'mean':sum(r[key] for r in rows)/len(rows),'sum':sum(r[key] for r in rows)} for key in definitions}
    if not inference_lock.acquire(blocking=False):raise RuntimeError('Model busy.')
    try:
        provider=simulation_timesfm_provider();settings=ModelParameters().model_dump();cases=[]
        for run in db.scalars(select(SimulationInputRun).where(SimulationInputRun.simulation_id==sim.id).order_by(SimulationInputRun.run_code)):
            saved=db.scalar(select(SimulationRunPrediction).where(SimulationRunPrediction.input_run_id==run.id).order_by(SimulationRunPrediction.created_at.desc()))
            if not saved:
                values,manifest=predict_saved_run(provider,dataset,run,mapping,settings)
                saved=SimulationRunPrediction(input_run_id=run.id,prediction_code='PRED-GUIDE-'+run.run_code,values=values,manifest=manifest,created_by='practical-guide-example')
                db.add(saved);db.commit()
            cases.append({'name':run.name,'description':run.description,'run_code':run.run_code,'prediction_code':saved.prediction_code,'created_by':saved.created_by,'created_at':saved.created_at.isoformat(),'values':saved.values,
                          'inputs':run.values,'totals':{key:sum(r[key]['median'] for r in saved.values) for key in mapping.y_kpi_ids}})
        validation=selected_validation(provider,dataset,mapping,ValidationOptions(start_date='2018-01-01',end_date='2018-06-30',forecast_periods=30,x_ids=[],y_ids=list(definitions)))
    finally:inference_lock.release()
    metrics={}
    for key in definitions:
        errors=[p[key]['median']-r[key] for p,r in zip(validation['predictions'],validation['actual'])]
        denom=sum(abs(r[key]) for r in validation['actual'])
        metrics[key]={'mae':sum(abs(e) for e in errors)/len(errors),'bias':sum(errors)/len(errors),'wape':100*sum(abs(e) for e in errors)/denom if denom else None,
                      'coverage':100*sum(p[key]['min']<=r[key]<=p[key]['max'] for p,r in zip(validation['predictions'],validation['actual']))/len(errors)}
    result={'captured_at':datetime.now(timezone.utc).isoformat(),'simulation':sim.name,'scenario':scenario.name,'dataset_code':dataset.dataset_code,'definitions':definitions,'source_stats':source_stats,'x_ids':mapping.x_kpi_ids,'y_ids':mapping.y_kpi_ids,'cases':cases,'validation':validation,'metrics':metrics}
    (out/'results.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({'cases':[{k:v for k,v in case.items() if k in ['name','totals']} for case in cases],'metrics':metrics,'definitions':definitions},indent=2))
