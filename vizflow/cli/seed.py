import argparse
import math
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from ..db import Base, SessionLocal, engine
from ..models import KPIConfigOption, KPIDefinition, KPILibraryScope, Observation

KPIS = [
    ("production_mt", "Production", "Production", "MT", 0, 30000, 15500, "sum"),
    ("energy_kwh_mt", "Specific energy", "Energy", "kWh/MT", 250, 900, 510, "weighted_ratio"),
    ("prime_yield_pct", "Prime yield", "Quality", "%", 0, 100, 92.5, "weighted_ratio"),
    ("slab_mt", "Slab supply", "Materials", "MT", 0, 35000, 15500, "sum"),
    ("outage_h", "Scheduled outage", "Reliability", "h", 0, 24, 0, "sum"),
]


def seed(days=365, cutoff=None):
    Base.metadata.create_all(engine)
    cutoff = cutoff or date.today() - timedelta(days=1)
    with SessionLocal() as db:
        if db.scalar(select(KPIDefinition.id).limit(1)):
            return
        scope = KPILibraryScope(unit_id="HSM-2", site="VJNR", process="Hot Rolling", plant="HSM-2")
        db.add(scope)
        db.flush()
        for kpi, name, category, unit, low, high, average, agg in KPIS:
            db.add(
                KPIDefinition(
                    unit_id="HSM-2",
                    library_scope_id=scope.id,
                    set_version=1,
                    kpi_id=kpi,
                    name=name,
                    category=category,
                    data_type="number",
                    engineering_unit=unit,
                    lower_bound=low,
                    upper_bound=high,
                    average_value=average,
                    aggregation=agg,
                    formula_dependencies=[],
                )
            )
        for category in sorted({row[2] for row in KPIS}):
            db.add(KPIConfigOption(unit_id="HSM-2", kind="category", value=category, label=category))
        for value, label in [("number", "Number"), ("percentage", "Percentage"), ("currency", "Currency"), ("duration", "Duration")]:
            db.add(KPIConfigOption(unit_id="HSM-2", kind="data_type", value=value, label=label))
        for unit in sorted({row[3] for row in KPIS}):
            db.add(KPIConfigOption(unit_id="HSM-2", kind="unit", value=unit, label=unit))
        for kind, value in [("site", "VJNR"), ("process", "Hot Rolling"), ("plant", "HSM-2")]:
            db.add(KPIConfigOption(unit_id="HSM-2", kind=kind, value=value, label=value))
        for i in range(days):
            day = cutoff - timedelta(days=days - 1 - i)
            weekly = math.sin(2 * math.pi * i / 7)
            seasonal = math.sin(2 * math.pi * i / 90)
            outage = 4.0 if i % 31 == 0 else 0.0
            slab = 15500 + 800 * weekly + 300 * seasonal
            values = {
                "slab_mt": slab,
                "outage_h": outage,
                "production_mt": slab * 0.91 - outage * 420 + 120 * seasonal,
                "energy_kwh_mt": 510 + outage * 3 - weekly * 8,
                "prime_yield_pct": 92.5 - outage * 0.25 + seasonal * 0.6,
            }
            for kpi, value in values.items():
                unit = next(x[3] for x in KPIS if x[0] == kpi)
                db.add(
                    Observation(
                        unit_id="HSM-2",
                        kpi_id=kpi,
                        plant_date=day,
                        value=value,
                        engineering_unit=unit,
                        available_at=datetime.combine(
                            day + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc
                        ),
                        source_revision="seed-v1",
                    )
                )
        db.flush()
        from ..workspace_schema import seed_workspace_options
        seed_workspace_options(db.connection())
        db.commit()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--cutoff", type=date.fromisoformat)
    args = parser.parse_args()
    seed(args.days, args.cutoff)
    print(f"Seeded HSM-2 with {args.days} consecutive days")


if __name__ == "__main__":
    main()
