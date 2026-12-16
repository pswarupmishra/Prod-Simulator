import math
from datetime import date
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session
from vizflow.db import Base
from vizflow.public_demo import operations_catalogue, seed_operations
from vizflow.models import (HistoricalDataset, SimulationDefinition, SimulationInputRun,
                            ScenarioDefinition, KPIDefinition, KPIMap)


def test_four_distinct_attributed_regular_sources():
    catalogue=operations_catalogue()
    assert len(catalogue)==4
    assert len({c['url'] for c in catalogue})==4
    assert [len(c['daily']) for c in catalogue]==[365,136,180,365]
    for item in catalogue:
        assert 'CC BY 4.0' in item['credit'] and 'doi' in item['credit'].lower()
        assert len(item['digest'])==64 and len(item['fields'])==6
        rows=item['daily']
        assert all((date.fromisoformat(b['date'])-date.fromisoformat(a['date'])).days==1 for a,b in zip(rows,rows[1:]))
        assert all(math.isfinite(row[f[0]]) for row in rows for f in item['fields'])
        assert len(item['cases'][0][-1])==4
    assert all(r['total']==r['casual']+r['registered'] for r in catalogue[0]['daily'])


def test_complete_idempotent_catalogue_and_future_inputs():
    engine=create_engine('sqlite:///:memory:');Base.metadata.create_all(engine)
    with Session(engine) as db:
        summary=seed_operations(db)
        assert summary==dict(added_scenarios=4,scenarios=4,datasets=12,groups=4,simulations=20,
                            runs=80,kpis=24,mapping_count=4,sources=4,
                            prediction_note='Prepared inputs only. Run prediction to generate AI results.')
        assert db.scalar(select(func.count()).select_from(KPIDefinition))==24
        assert db.scalar(select(func.count()).select_from(KPIMap))==4
        for scenario in db.scalars(select(ScenarioDefinition)):
            assert len(scenario.description)<=1000 and 'Q4:' in scenario.description
        datasets={d.id:d for d in db.scalars(select(HistoricalDataset))}
        simulations={s.id:s for s in db.scalars(select(SimulationDefinition))}
        for dataset in datasets.values():
            assert len(dataset.description)<=1000
            assert 'SHA256' in dataset.description and 'https://' in dataset.description
            assert len(dataset.values[0])==7
        for run in db.scalars(select(SimulationInputRun)):
            sim=simulations[run.simulation_id];history=datasets[sim.historical_dataset_id]
            assert len(run.values)==sim.configuration['number_of_periods']
            assert (date.fromisoformat(run.values[0]['date'])-history.end_date).days==1
            assert all(len(r)==4 and all(math.isfinite(v) for k,v in r.items() if k!='date') for r in run.values)
        assert seed_operations(db)['added_scenarios']==0
        assert db.scalar(select(func.count()).select_from(SimulationInputRun))==80
