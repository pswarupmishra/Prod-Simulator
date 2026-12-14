import pytest

from prod_simulator.data import make_sample_data, validate_and_prepare


def test_sample_data_is_valid():
    history, future = make_sample_data()
    data = validate_and_prepare(history, future, "date", "production_output", ["labor_hours", "material_input"])
    assert len(data.target) == 180
    assert len(data.future_dates) == 30


def test_rejects_overlapping_dates():
    history, future = make_sample_data()
    future.loc[0, "date"] = history.loc[0, "date"]
    with pytest.raises(ValueError, match="must start after"):
        validate_and_prepare(history, future, "date", "production_output", ["labor_hours"])
