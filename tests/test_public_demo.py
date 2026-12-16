from pathlib import Path
import pytest
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session
from vizflow.db import Base
from vizflow.cli.public_energy_example import prepare_daily
from vizflow.public_demo import seed_pack, PACK, CASES, PROFILES
from vizflow.models import (KPILibraryScope, KPIDefinition, KPIMap, ScenarioDefinition,
    HistoricalDataset, SimulationGroup, SimulationDefinition, SimulationInputRun, SimulationVariableConfig)


def test_offline_pack_populates_every_stage_without_overwriting_or_duplication():
    daily,digest=prepare_daily(Path(__file__).parents[1]/'vizflow/assets/steel-energy-uci.zip')
    assert len(daily)==365
    engine=create_engine('sqlite:///:memory:');Base.metadata.create_all(engine)
    with Session(engine) as db:
        existing=KPILibraryScope(unit_id='HSM-2',workspace='Production',site='Existing',process='Existing',plant='Existing')
        db.add(existing);db.commit()
        summary=seed_pack(db,daily,digest)
        assert summary['scenarios']==5 and summary['simulations']==25 and summary['runs']==100
        assert summary['datasets']==15 and summary['mapping_count']==5 and summary['groups']==5
        assert db.get(KPILibraryScope,existing.id)
        assert db.scalar(select(func.count()).select_from(KPIDefinition))==30
        datasets={d.id:d for d in db.scalars(select(HistoricalDataset))}
        simulations={s.id:s for s in db.scalars(select(SimulationDefinition))}
        for dataset in datasets.values():
            assert len(dataset.values) in {90,183,365}
            assert len(dataset.values[0])==7 and dataset.end_date.isoformat()=='2018-12-31'
        for run in db.scalars(select(SimulationInputRun)):
            assert len(run.values)==simulations[run.simulation_id].configuration['number_of_periods']
            assert run.values[0]['date']=='2019-01-01' and len(run.values[0])==4
            assert run.description and len(run.description)<=1000
        again=seed_pack(db,daily,digest)
        assert again['added_scenarios']==0 and again['runs']==100
        assert len(CASES)==5 and len(PROFILES)==5


def test_pack_respects_simulation_variable_limits():
    engine=create_engine('sqlite:///:memory:');Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(SimulationVariableConfig(unit_id='HSM-2',version=1,max_x=1,max_y=1,created_by='existing'))
        db.commit()
        with pytest.raises(ValueError,match='at least 3 X and 3 Y'):
            seed_pack(db,[], 'unused')
        assert db.scalar(select(func.count()).select_from(ScenarioDefinition))==0
        assert db.scalar(select(SimulationVariableConfig)).max_x==1
