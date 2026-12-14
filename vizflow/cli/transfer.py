import argparse
import os

from sqlalchemy import MetaData, create_engine, select

TABLE_ORDER = [
    "kpi_config_options",
    "simulation_variable_configs",
    "kpi_library_scopes",
    "kpi_definitions",
    "kpi_maps",
    "scenario_definitions",
    "historical_datasets",
    "observations",
    "snapshots",
    "scenario_revisions",
    "plan_cells",
    "runs",
    "forecasts",
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["dry-run", "copy", "verify"])
    args = parser.parse_args()
    source_url, destination_url = (
        os.getenv("SOURCE_DATABASE_URL"),
        os.getenv("DESTINATION_DATABASE_URL"),
    )
    if not source_url or not destination_url:
        raise SystemExit("SOURCE_DATABASE_URL and DESTINATION_DATABASE_URL are required")
    source, destination = create_engine(source_url), create_engine(destination_url)
    sm, dm = MetaData(), MetaData()
    sm.reflect(source)
    dm.reflect(destination)
    counts = {}
    with source.connect() as conn:
        for name in TABLE_ORDER:
            counts[name] = conn.execute(select(sm.tables[name])).fetchall()
    if args.mode == "dry-run":
        print({k: len(v) for k, v in counts.items()})
        return
    if args.mode == "copy":
        with destination.begin() as conn:
            if any(conn.execute(select(dm.tables[n]).limit(1)).first() for n in TABLE_ORDER):
                raise SystemExit("destination business schema is not empty")
            for name in TABLE_ORDER:
                if counts[name]:
                    conn.execute(
                        dm.tables[name].insert(), [dict(row._mapping) for row in counts[name]]
                    )
    with destination.connect() as conn:
        mismatches = {
            name: (len(rows), len(conn.execute(select(dm.tables[name])).fetchall()))
            for name, rows in counts.items()
            if len(rows) != len(conn.execute(select(dm.tables[name])).fetchall())
        }
    if mismatches:
        raise SystemExit(f"verification failed: {mismatches}")
    print("transfer verification passed")
