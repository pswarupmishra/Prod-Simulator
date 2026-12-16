from datetime import date, timedelta

from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session

from vizflow.db import Base
from vizflow.cli.public_energy_example import seed, FIELDS
from vizflow.models import KPILibraryScope, SimulationDefinition, SimulationInputRun, HistoricalDataset


def test_example_is_additive_idempotent_and_inputs_use_history_only():
    engine = create_engine('sqlite:///:memory:')
    Base.metadata.create_all(engine)
    daily = [{'date':(date(2018,1,1)+timedelta(days=i)).isoformat(),
              **{f[0]:float(50+i%7) for f in FIELDS}} for i in range(365)]
    with Session(engine) as db:
        old = KPILibraryScope(unit_id='HSM-2',workspace='Production',site='Existing',process='Existing',plant='Existing')
        db.add(old);db.commit()
        simulation, created = seed(db, daily, 'test-digest')
        assert created
        assert db.get(KPILibraryScope, old.id)
        assert db.scalar(select(func.count()).select_from(SimulationDefinition)) == 1
        assert db.scalar(select(func.count()).select_from(HistoricalDataset)) == 1
        runs=list(db.scalars(select(SimulationInputRun).order_by(SimulationInputRun.run_code)))
        assert len(runs)==4
        assert all(len(r.values)==30 and r.values[0]['date']=='2019-01-01' and len(r.values[0])==4 for r in runs)
        repeated, created = seed(db, daily, 'test-digest')
        assert not created and repeated.id==simulation.id
        assert db.scalar(select(func.count()).select_from(SimulationInputRun))==4
