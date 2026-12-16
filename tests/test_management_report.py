import math
from datetime import datetime, timedelta, timezone
from io import BytesIO

from pypdf import PdfReader

from vizflow.management_report import build_management_report, management_notes


def sample_context():
    timestamp = datetime(2026, 12, 15, 16, 35, tzinfo=timezone.utc)
    history = [
        {
            "date": (timestamp.date() - timedelta(days=365 - i)).isoformat(),
            "y1": 15000 + 2000 * math.sin(i / 20),
            "y2": 90 + 4 * math.sin(i / 20),
            "x1": 16000 + 1000 * math.cos(i / 18),
            "x2": 2 + math.sin(i / 18),
        }
        for i in range(365)
    ]
    inputs = [
        {"date": (timestamp.date() + timedelta(days=i)).isoformat(), "x1": 16500 + i * 20, "x2": 2}
        for i in range(30)
    ]
    predictions = [
        {
            "date": row["date"],
            "y1": {"min": 15100 + i * 10, "median": 15500 + i * 10, "max": 16000 + i * 10},
            "y2": {"min": 91, "median": 92, "max": 94},
        }
        for i, row in enumerate(inputs)
    ]
    return {
        "scope": "VJNR / Hot Rolling / HSM-2",
        "simulation": {
            "id": "simulation-uuid",
            "name": "Production outlook",
            "description": "Assess production under the planned material supply and outage assumptions.",
            "created_by": "planner",
            "created_at": timestamp,
        },
        "group": {
            "name": "Quarterly operating outlook",
            "description": "Review the operational outlook for the next planning period.",
        },
        "scenario": {
            "name": "Production planning scenario",
            "description": "Estimate production and yield from slab supply and scheduled outages.",
            "version": 1,
        },
        "mapping": {
            "id": "mapping-uuid",
            "name": "Production drivers",
            "description": "Maps operating inputs to production and prime yield.",
            "version": 2,
        },
        "dataset": {
            "dataset_code": "HIST-20261215-0001",
            "description": "Historical daily operating observations for the selected plant.",
            "values": history,
        },
        "run": {
            "name": "Base plan",
            "run_code": "SIMRUN-20261215-ABC123",
            "description": "Planned daily supply and outage assumptions for the coming 30 periods.",
            "values": inputs,
            "interval": "day",
            "created_by": "planner",
            "created_at": timestamp,
        },
        "prediction": {
            "id": "prediction-uuid",
            "prediction_code": "PRED-20261215-ABC123",
            "created_by": "superadmin",
            "created_at": timestamp,
            "values": predictions,
            "manifest": {
                "model": "TimesFM 3.0",
                "provider": "timesfm3_mlx",
                "package_version": "3.0.2",
                "checkpoint_revision": "297aa8f81ab7e152fa70c00de64e2da596d50572",
                "input_sha256": "a" * 64,
            },
        },
        "y": [
            {"id": "y1", "name": "Production", "unit": "MT", "min": 0, "max": 30000},
            {"id": "y2", "name": "Prime yield", "unit": "%", "min": 0, "max": 100},
        ],
        "x": [
            {"id": "x1", "name": "Slab supply", "unit": "MT"},
            {"id": "x2", "name": "Scheduled outage", "unit": "h"},
        ],
    }


def test_pdf_is_printable_deterministic_and_has_requested_sections():
    context = sample_context()
    pdf = build_management_report(context)
    assert pdf.startswith(b"%PDF-")
    assert pdf == build_management_report(context)
    reader = PdfReader(BytesIO(pdf))
    assert len(reader.pages) == 4
    text = "\n".join(page.extract_text() for page in reader.pages)
    for expected in [
        "Executive readout",
        "Purpose, scenario",
        "Historical daily operating",
        "Planned daily supply",
        "superadmin",
        "15 Dec 2026, 22:05:00 IST",
        "Predicted outcomes (Y)",
        "Planned operating inputs (X)",
        "PRED-20261215-ABC123",
        "simulation-uuid",
    ]:
        assert expected in text
    assert text.index("Predicted outcomes (Y)") < text.index("Planned operating inputs (X)")
    assert "Traceability and deterministic method" not in text
    assert "Input SHA-256" not in text
    assert "VizFlow AI" in text
    assert "TimesFM" not in text
    assert "Prophet" not in text
    assert "Non-commercial, non-production" not in text
    assert all(round(float(page.mediabox.width)) == 595 for page in reader.pages)


def test_rules_handle_zero_baseline_and_limit_warnings_without_inventing_claims():
    result = management_notes(
        [{"date": "2026-01-01", "y": 0}],
        [{"date": "2026-01-02"}],
        [{"date": "2026-01-02", "y": {"min": -1, "median": 1, "max": 4}}],
        [{"id": "y", "name": "Output", "unit": "MT", "min": 0, "max": 3}],
    )[0]
    assert result["change"] is None
    assert result["breaches"] == 1
    assert "No percentage" in result["text"]
