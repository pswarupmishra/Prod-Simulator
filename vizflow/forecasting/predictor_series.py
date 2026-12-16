from types import SimpleNamespace

from pydantic import BaseModel, Field

from .simulation_prediction import predict_saved_run


class PredictorSeriesOptions(BaseModel):
    kpi_id: str = Field(min_length=1, max_length=36)
    dates: list[str] = Field(min_length=1, max_length=1000)


def forecast_predictor(provider, dataset, kpi_id, dates):
    # Forecast this X independently as a target; no future X values are required.
    mapping = SimpleNamespace(id='predictor-series', x_kpi_ids=[], y_kpi_ids=[kpi_id])
    run = SimpleNamespace(interval=dataset.interval, number_of_periods=len(dates), values=[{'date': d} for d in dates])
    values, _ = predict_saved_run(provider, dataset, run, mapping)
    return [row[kpi_id]['median'] for row in values]
