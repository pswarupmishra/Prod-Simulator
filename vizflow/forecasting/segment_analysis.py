"""Rolling-window hindcasting: held-out Y never enters model inputs."""
import math
from types import SimpleNamespace

from pydantic import BaseModel, Field

from .model_parameters import ModelParameters
from .simulation_prediction import predict_saved_run


class SegmentOptions(BaseModel):
    training_percent: int = Field(default=50, ge=1, le=99, strict=True)
    forecast_periods: int = Field(default=30, ge=1, le=1000, strict=True)
    parameters: ModelParameters = Field(default_factory=ModelParameters)


class ValidationOptions(BaseModel):
    start_date: str
    end_date: str
    forecast_periods: int = Field(default=30, ge=1, le=1000, strict=True)
    x_ids: list[str] = Field(default_factory=list)
    y_ids: list[str] = Field(min_length=1)
    parameters: ModelParameters = Field(default_factory=ModelParameters)


def selected_validation(provider, dataset, mapping, options):
    history = sorted(dataset.values, key=lambda row: row['date'])
    dates = [row['date'] for row in history]
    if options.start_date not in dates or options.end_date not in dates:
        raise ValueError('Select dates present in the historical dataset.')
    start, end = dates.index(options.start_date), dates.index(options.end_date)
    if end <= start:
        raise ValueError('Select at least two historical periods.')
    available = set(mapping.x_kpi_ids + mapping.y_kpi_ids)
    ids = options.x_ids + options.y_ids
    if len(set(ids)) != len(ids) or not set(ids) <= available:
        raise ValueError('Select distinct variables from the scenario KPI mapping.')
    actual = history[end+1:end+1+options.forecast_periods]
    if len(actual) != options.forecast_periods:
        raise ValueError('Not enough held-out historical periods after the selected range. Shorten the horizon or select an earlier range.')
    for row in actual:
        for key in ids:
            value = row.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f'Missing or invalid held-out data on {row["date"]}.')
    selected_mapping = SimpleNamespace(id=mapping.id, x_kpi_ids=options.x_ids, y_kpi_ids=options.y_ids)
    inputs = [{key: row[key] for key in ['date', *options.x_ids]} for row in actual]
    values, manifest = predict_saved_run(provider,
        SimpleNamespace(id=dataset.id, interval=dataset.interval, values=history[start:end+1]),
        SimpleNamespace(interval=dataset.interval, number_of_periods=len(inputs), values=inputs),
        selected_mapping, options.parameters.model_dump())
    return {'actual': actual, 'predictions': values, 'context_start': dates[start],
            'context_end': dates[end], 'x_ids': options.x_ids, 'y_ids': options.y_ids,
            'effective_context_periods': manifest['effective_context_periods']}


def rolling_validation(provider, dataset, mapping, options):
    history = sorted(dataset.values, key=lambda row: row['date'])
    window = math.floor(len(history) * options.training_percent / 100)
    if window < 2 or window >= len(history):
        raise ValueError('Training percentage must leave at least 2 training periods and 1 test period.')
    count = math.ceil((len(history) - window) / options.forecast_periods)
    if count > 50:
        raise ValueError('This configuration exceeds 50 segments. Increase forecast periods or training percentage.')
    # Validate every held-out actual before spending time on model inference.
    for row in history:
        for key in mapping.x_kpi_ids + mapping.y_kpi_ids:
            value = row.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f'Missing or invalid historical numeric data on {row["date"]}.')
    segments = []
    for start in range(window, len(history), options.forecast_periods):
        training, actual = history[start-window:start], history[start:start+options.forecast_periods]
        inputs = [{key: row[key] for key in ['date', *mapping.x_kpi_ids]} for row in actual]
        values, manifest = predict_saved_run(
            provider, SimpleNamespace(id=dataset.id, interval=dataset.interval, values=training),
            SimpleNamespace(interval=dataset.interval, number_of_periods=len(inputs), values=inputs),
            mapping, options.parameters.model_dump())
        metrics = {}
        for key in mapping.y_kpi_ids:
            errors = [prediction[key]['median'] - row[key] for prediction, row in zip(values, actual)]
            denominator = sum(abs(row[key]) for row in actual)
            metrics[key] = {'mae': sum(abs(e) for e in errors)/len(errors),
                            'rmse': math.sqrt(sum(e*e for e in errors)/len(errors)),
                            'bias': sum(errors)/len(errors),
                            'wape': 100*sum(abs(e) for e in errors)/denominator if denominator else None,
                            'coverage': 100*sum(p[key]['min'] <= r[key] <= p[key]['max'] for p,r in zip(values,actual))/len(actual)}
        segments.append({'number': len(segments)+1, 'training_start': training[0]['date'],
                         'training_end': training[-1]['date'], 'training_periods': window,
                         'actual': actual, 'predictions': values, 'metrics': metrics,
                         'effective_context_periods': manifest['effective_context_periods']})
    return {'training_percent': options.training_percent, 'forecast_periods': options.forecast_periods,
            'total_periods': len(history), 'tested_periods': len(history)-window,
            'parameters': options.parameters.model_dump(), 'segments': segments}
