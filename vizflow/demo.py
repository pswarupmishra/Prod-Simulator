import hashlib
import math
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .db import Base, DemoSessionLocal, demo_engine
from .models import (
    KPIConfigOption,
    KPIDefinition,
    KPILibraryScope,
    KPIMap,
    Observation,
    ScenarioDefinition,
    SimulationVariableConfig,
    HistoricalDataset,
    SimulationDefinition,
    SimulationInputRun,
)

DEMO_KPIS = [
    ("production_mt", "Production", "Production", "MT", 0, 30000, 15500),
    ("energy_kwh_mt", "Specific energy", "Energy", "kWh/MT", 250, 900, 510),
    ("prime_yield_pct", "Prime yield", "Quality", "%", 0, 100, 92.5),
    ("slab_mt", "Slab supply", "Materials", "MT", 0, 35000, 15500),
    ("outage_h", "Scheduled outage", "Reliability", "h", 0, 24, 0),
]


def reset_demo_database(seed: bool) -> dict:
    Base.metadata.drop_all(demo_engine)
    Base.metadata.create_all(demo_engine)
    if seed:
        with DemoSessionLocal() as db:
            seed_demo_data(db)
    return demo_status()


def seed_demo_data(db: Session, days: int = 120):
    scope = KPILibraryScope(unit_id="HSM-2", site="VJNR", process="Hot Rolling", plant="HSM-2")
    db.add(scope)
    db.flush()
    definitions = {}
    for code, name, category, unit, low, high, average in DEMO_KPIS:
        kpi = KPIDefinition(
            unit_id="HSM-2",
            library_scope_id=scope.id,
            set_version=1,
            kpi_id=code,
            name=name,
            category=category,
            data_type="number",
            engineering_unit=unit,
            lower_bound=low,
            upper_bound=high,
            average_value=average,
            aggregation="sum",
            formula_dependencies=[],
        )
        db.add(kpi)
        definitions[code] = kpi
    db.flush()
    for category in sorted({row[2] for row in DEMO_KPIS}):
        db.add(KPIConfigOption(unit_id="HSM-2", kind="category", value=category, label=category))
    db.add(KPIConfigOption(unit_id="HSM-2", kind="data_type", value="number", label="Number"))
    for unit in sorted({row[3] for row in DEMO_KPIS}):
        db.add(KPIConfigOption(unit_id="HSM-2", kind="unit", value=unit, label=unit))
    for kind, value in (("site", "VJNR"), ("process", "Hot Rolling"), ("plant", "HSM-2")):
        db.add(KPIConfigOption(unit_id="HSM-2", kind=kind, value=value, label=value))
    db.add(
        SimulationVariableConfig(
            unit_id="HSM-2", version=1, max_x=3, max_y=2, created_by="demo-setup"
        )
    )
    x_ids = [definitions["slab_mt"].id, definitions["outage_h"].id]
    y_ids = [definitions["production_mt"].id, definitions["prime_yield_pct"].id]
    canonical = {"x": sorted(x_ids), "y": sorted(y_ids)}
    mapping = KPIMap(
        library_scope_id=scope.id,
        name="Demo production drivers",
        description="Demonstrates production and yield prediction from supply and outage inputs.",
        x_kpi_ids=x_ids,
        y_kpi_ids=y_ids,
        content_hash=hashlib.sha256(str(canonical).encode()).hexdigest(),
        created_by="demo-setup",
    )
    db.add(mapping)
    db.flush()
    db.add(
        ScenarioDefinition(
            library_scope_id=scope.id,
            kpi_map_version_id=mapping.id,
            name="Demo production scenario",
            description="A demonstration scenario for exploring simulated production planning data.",
            created_by="demo-setup",
        )
    )
    cutoff = date.today() - timedelta(days=1)
    for i in range(days):
        day = cutoff - timedelta(days=days - 1 - i)
        weekly = math.sin(2 * math.pi * i / 7)
        outage = 4.0 if i % 31 == 0 else 0.0
        slab = 15500 + 800 * weekly
        values = {
            "slab_mt": slab,
            "outage_h": outage,
            "production_mt": slab * 0.91 - outage * 420,
            "energy_kwh_mt": 510 + outage * 3 - weekly * 8,
            "prime_yield_pct": 92.5 - outage * 0.25,
        }
        for code, value in values.items():
            db.add(
                Observation(
                    unit_id="HSM-2",
                    kpi_id=code,
                    plant_date=day,
                    value=value,
                    engineering_unit=definitions[code].engineering_unit,
                    available_at=datetime.combine(
                        day + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc
                    ),
                    source_revision="demo-v1",
                )
            )
    db.flush()
    from .workspace_schema import seed_workspace_options
    seed_workspace_options(db.connection())
    db.commit()


def demo_status() -> dict:
    Base.metadata.create_all(demo_engine)
    with DemoSessionLocal() as db:
        return {
            "database": "SQLite",
            "path": "data/vizflow-demo.db",
            "kpis": db.scalar(select(func.count()).select_from(KPIDefinition)) or 0,
            "mappings": db.scalar(select(func.count()).select_from(KPIMap)) or 0,
            "scenarios": db.scalar(select(func.count()).select_from(ScenarioDefinition)) or 0,
            "observations": db.scalar(select(func.count()).select_from(Observation)) or 0,
            "historical_datasets": db.scalar(select(func.count()).select_from(HistoricalDataset)) or 0,
            "simulations": db.scalar(select(func.count()).select_from(SimulationDefinition)) or 0,
            "input_runs": db.scalar(select(func.count()).select_from(SimulationInputRun)) or 0,
            "data_rows": sum(len(values) for values in db.scalars(select(HistoricalDataset.values))),
        }
