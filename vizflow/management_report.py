"""Deterministic, local-only management PDF from a saved prediction (no model calls)."""

import io
import math
from datetime import timezone
from pathlib import Path
from statistics import mean
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from reportlab.graphics import renderPDF
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    Flowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from svglib.svglib import svg2rlg

BLUE = colors.HexColor("#213a8f")
RED = colors.HexColor("#c71618")
CYAN = colors.HexColor("#36c3ff")
INK = colors.HexColor("#24344f")
MUTED = colors.HexColor("#65748b")
PALE = colors.HexColor("#edf3fb")
WIDTH = A4[0] - 88
REPORT_VERSION = "1.0"


def numeric(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def fmt(value):
    return f"{value:,.4f}".rstrip("0").rstrip(".") if numeric(value) else "Not available"


def local_time(value):
    if value is None:
        return "Not recorded"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y, %H:%M:%S IST")


def management_notes(history, inputs, prediction_values, kpis):
    """Fixed rules only; relative changes use absolute baseline and a disclosed 5% band."""
    saved = {row["date"]: row for row in prediction_values}
    notes = []
    for kpi in kpis:
        key = kpi["id"]
        actual = [row[key] for row in history if numeric(row.get(key))]
        future = [saved.get(row["date"], {}).get(key) for row in inputs]
        bands = [
            band
            for band in future
            if isinstance(band, dict)
            and all(numeric(band.get(level)) for level in ("min", "median", "max"))
        ]
        baseline = mean(actual[-len(inputs) :]) if actual else None
        forecast = mean([band["median"] for band in bands]) if bands else None
        delta = forecast - baseline if forecast is not None and baseline is not None else None
        change = delta / abs(baseline) * 100 if delta is not None and baseline != 0 else None
        direction = (
            "higher"
            if change is not None and change > 5
            else "lower"
            if change is not None and change < -5
            else "broadly stable"
            if change is not None
            else "relative change unavailable"
        )
        breaches = sum(
            1
            for band in bands
            if (kpi.get("min") is not None and band["min"] < kpi["min"])
            or (kpi.get("max") is not None and band["max"] > kpi["max"])
        )
        note = f"{kpi['name']}: median outlook is {direction}. Forecast-period median average is {fmt(forecast)} {kpi['unit']}, versus {fmt(baseline)} {kpi['unit']} for the last {min(len(actual), len(inputs))} available historical observations."
        if change is not None:
            note += f" Relative change: {change:+.1f}%."
        else:
            note += " No percentage is calculated for a missing or zero baseline."
        if bands:
            note += f" Final-period uncertainty range: {fmt(bands[-1]['min'])} to {fmt(bands[-1]['max'])} {kpi['unit']} (P10-P90)."
        note += (
            f" KPI-definition limit review: {breaches} of {len(bands)} forecast periods have a P10/P90 range outside configured limits."
            if kpi.get("min") is not None or kpi.get("max") is not None
            else " No KPI-definition limits are configured; no limit-compliance conclusion is drawn."
        )
        notes.append(
            {
                "kpi": kpi,
                "baseline": baseline,
                "forecast": forecast,
                "change": change,
                "breaches": breaches,
                "text": note,
            }
        )
    return notes


class TrendChart(Flowable):
    """Print-sharp vector chart; same 0-1 semantics as the interactive view."""

    def __init__(self, history, inputs, predictions, kpi, predictor=False):
        super().__init__()
        self.width, self.height = WIDTH, 192
        self.history, self.inputs, self.predictions, self.kpi, self.predictor = (
            history,
            inputs,
            predictions,
            kpi,
            predictor,
        )

    def draw(self):
        c, k = self.canv, self.kpi
        c.saveState()
        c.setStrokeColor(colors.HexColor("#dce5f1"))
        c.roundRect(0, 0, self.width, self.height, 5, stroke=1, fill=0)
        saved = {row["date"]: row for row in self.predictions}
        actual = [(row["date"], row.get(k["id"])) for row in self.history]
        future = [
            (
                row["date"],
                row.get(k["id"]) if self.predictor else saved.get(row["date"], {}).get(k["id"]),
            )
            for row in self.inputs
        ]
        values = [v for _, v in actual if numeric(v)]
        values += (
            [v for _, v in future if numeric(v)]
            if self.predictor
            else [
                v[level]
                for _, v in future
                if isinstance(v, dict)
                for level in ("min", "median", "max")
                if numeric(v.get(level))
            ]
        )
        if not values:
            c.setFont("Helvetica", 9)
            c.drawString(14, 92, "No numeric observations available.")
            c.restoreState()
            return
        low, high = min(values), max(values)
        left, bottom, width, height = 38, 47, self.width - 54, 112
        count = len(actual) + len(future)
        px = lambda index: left + width * index / max(1, count - 1)
        py = lambda value: bottom + height * (0.5 if low == high else (value - low) / (high - low))
        boundary = px(len(actual)) if future else left + width
        c.setFillColor(colors.HexColor("#f7f9fc"))
        c.rect(left, bottom, boundary - left, height, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#eaf7fe"))
        c.rect(boundary, bottom, left + width - boundary, height, stroke=0, fill=1)
        c.setFont("Helvetica", 7)
        for tick in (0, 0.25, 0.5, 0.75, 1):
            yy = bottom + height * tick
            c.setStrokeColor(colors.HexColor("#dfe6f1"))
            c.setLineWidth(0.5)
            c.line(left, yy, left + width, yy)
            c.setFillColor(MUTED)
            c.drawRightString(left - 7, yy - 2, f"{tick:.2f}")
        if not self.predictor and future:
            bands = [
                (i, v)
                for i, (_, v) in enumerate(future)
                if isinstance(v, dict) and all(numeric(v.get(level)) for level in ("min", "max"))
            ]
            if bands:
                path = c.beginPath()
                path.moveTo(px(len(actual) + bands[0][0]), py(bands[0][1]["min"]))
                for i, v in bands[1:]:
                    path.lineTo(px(len(actual) + i), py(v["min"]))
                for i, v in reversed(bands):
                    path.lineTo(px(len(actual) + i), py(v["max"]))
                path.close()
                c.setFillColor(colors.HexColor("#bbe8fb"))
                c.drawPath(path, stroke=0, fill=1)

        def line(points, color, dashed=False):
            c.setStrokeColor(color)
            c.setLineWidth(1.4)
            c.setDash(4, 2) if dashed else c.setDash()
            path = c.beginPath()
            active = False
            for index, value in points:
                if not numeric(value):
                    active = False
                    continue
                if active:
                    path.lineTo(px(index), py(value))
                else:
                    path.moveTo(px(index), py(value))
                    active = True
            c.drawPath(path, stroke=1, fill=0)
            c.setDash()

        line(list(enumerate([v for _, v in actual])), BLUE)
        points = [(len(actual) - 1, actual[-1][1])] if actual else []
        points += [
            (
                len(actual) + i,
                v if self.predictor else v.get("median") if isinstance(v, dict) else None,
            )
            for i, (_, v) in enumerate(future)
        ]
        line(points, RED, True)
        c.setStrokeColor(colors.HexColor("#8ca7c7"))
        c.setDash(2, 2)
        c.line(boundary, bottom, boundary, bottom + height)
        c.setDash()
        c.setFont("Helvetica", 7)
        c.setFillColor(MUTED)
        all_dates = [d for d, _ in actual + future]
        indices = sorted({round(i * (count - 1) / 4) for i in range(5)})
        for i in indices:
            c.drawCentredString(px(i), bottom - 12, all_dates[i])
        c.drawString(14, self.height - 15, "Normalized 0-1")
        c.setFillColor(BLUE)
        c.drawString(150, self.height - 15, "Historical actual")
        c.setFillColor(RED)
        c.drawString(
            260, self.height - 15, "Planned X input" if self.predictor else "Predicted median (P50)"
        )
        if not self.predictor:
            c.setFillColor(MUTED)
            c.drawString(395, self.height - 15, "P10-P90 band")
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 7)
        c.drawString(
            14,
            13,
            f"Original range: {fmt(low)} to {fmt(high)} {k['unit']} | {'Constant series shown at 0.50.' if low == high else '0 = lowest; 1 = highest.'}",
        )
        c.restoreState()


def build_management_report(context):
    history = sorted(context["dataset"]["values"], key=lambda row: row["date"])
    inputs = context["run"]["values"]
    prediction = context["prediction"]
    y = context["y"]
    x = context["x"]
    notes = management_notes(history, inputs, prediction["values"], y)
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            fontName="Helvetica-Bold",
            fontSize=25,
            leading=29,
            textColor=BLUE,
            spaceAfter=12,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionTitle",
            fontName="Helvetica-Bold",
            fontSize=16,
            leading=21,
            textColor=BLUE,
            spaceAfter=12,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ReportBody",
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            textColor=INK,
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SmallNote",
            fontName="Helvetica",
            fontSize=7.5,
            leading=10,
            textColor=MUTED,
            spaceAfter=7,
        )
    )
    styles.add(
        ParagraphStyle(name="Cell", fontName="Helvetica", fontSize=8, leading=11, textColor=INK)
    )

    def p(text, style="ReportBody"):
        text = str(text).replace("\u2013", "-").replace("\u2014", "-").replace("\u2011", "-")
        return Paragraph(escape(text).replace("\n", "<br/>"), styles[style])

    def table(rows, widths=None, header=False):
        result = Table(
            [[p(v, "Cell") for v in row] for row in rows],
            colWidths=widths or [WIDTH * 0.27, WIDTH * 0.73],
            repeatRows=1 if header else 0,
            hAlign="LEFT",
        )
        result.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#dce4ef")),
                    ("ROWBACKGROUNDS", (0, 0), (-1, -1), [PALE, colors.white]),
                ]
            )
        )
        if header:
            result.setStyle(
                TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dce8fb"))])
            )
        return result

    output = io.BytesIO()
    logo = svg2rlg(str(Path(__file__).parent / "assets" / "jsw-steel-logo.svg"))

    def frame(c, doc):
        timestamp = prediction["created_at"]
        timestamp = (
            timestamp.replace(tzinfo=timezone.utc)
            if timestamp.tzinfo is None
            else timestamp.astimezone(timezone.utc)
        )
        c.setDateFormatter(lambda *_: timestamp.strftime("D:%Y%m%d%H%M%S+00'00'"))
        c.saveState()
        if logo:
            c.saveState()
            c.translate(44, A4[1] - 55)
            c.scale(0.65, 0.65)
            renderPDF.draw(logo, c, 0, 0)
            c.restoreState()
        c.setFillColor(BLUE)
        c.setFont("Helvetica-Bold", 9)
        c.drawRightString(A4[0] - 44, A4[1] - 33, "Vizflow OpsSim")
        c.setFont("Helvetica", 7)
        c.setFillColor(MUTED)
        c.drawRightString(A4[0] - 44, A4[1] - 45, "GenAI Operational Simulator")
        c.setStrokeColor(RED)
        c.setLineWidth(1)
        c.line(44, A4[1] - 65, A4[0] - 44, A4[1] - 65)
        c.setStrokeColor(colors.HexColor("#dce4ef"))
        c.line(44, 39, A4[0] - 44, 39)
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 6.5)
        c.drawString(
            44,
            27,
            "INTERNAL | Non-commercial, non-production evaluation | Developed by VJNR MoM Team",
        )
        c.drawRightString(A4[0] - 44, 27, f"Page {doc.page}")
        c.restoreState()

    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=44,
        leftMargin=44,
        topMargin=84,
        bottomMargin=54,
        title=f"Management report - {prediction['prediction_code']}",
        author="VJNR MoM Team",
        subject="Deterministic operational simulation management report",
    )
    story = [
        p("OPERATIONS SIMULATION / MANAGEMENT BRIEF", "SmallNote"),
        p("A fact-based view of the operational outlook", "ReportTitle"),
        p(f"{context['simulation']['name']} | {prediction['prediction_code']}"),
    ]
    story += [
        table(
            [
                ["Library context", context["scope"]],
                ["Simulation group", context["group"]["name"]],
                [
                    "Scenario",
                    f"{context['scenario']['name']} (version {context['scenario']['version']})",
                ],
                [
                    "Forecast window",
                    f"{inputs[0]['date']} to {inputs[-1]['date']} | {len(inputs)} {context['run']['interval']} periods",
                ],
                [
                    "Prediction executed by / at",
                    f"{prediction['created_by']} | {local_time(prediction['created_at'])}",
                ],
            ]
        ),
        Spacer(1, 18),
        p("01 / Executive readout", "SectionTitle"),
    ]
    rows = [["Y KPI / unit", "Historical baseline", "Median outlook", "Relative change"]]
    for note in notes:
        rows.append(
            [
                f"{note['kpi']['name']} / {note['kpi']['unit']}",
                fmt(note["baseline"]),
                fmt(note["forecast"]),
                f"{note['change']:+.1f}%" if note["change"] is not None else "Not available",
            ]
        )
    story += [
        table(rows, [WIDTH * 0.32, WIDTH * 0.23, WIDTH * 0.23, WIDTH * 0.22], True),
        Spacer(1, 10),
        p(
            "Baseline = mean of the last H available historical observations; outlook = mean of forecast P50 values, where H is the saved run horizon. Direction is not a judgement of business benefit.",
            "SmallNote",
        ),
    ]
    for note in notes:
        story.append(p(note["text"]))
    story += [
        p(
            "Management action: review material shifts (greater than 5% in either direction), configured-limit exceptions and the width of uncertainty ranges with the relevant process owner. Validate data quality and operating assumptions before any operational decision. No causal explanation or forecast-accuracy claim is inferred.",
            "SmallNote",
        ),
        PageBreak(),
        p("02 / Purpose, scenario and evidence base", "SectionTitle"),
    ]
    detail_rows = [
        ["Simulation / UUID", f"{context['simulation']['name']} / {context['simulation']['id']}"],
        ["Simulation purpose", context["simulation"]["description"] or "Not supplied"],
        ["Group purpose", context["group"]["description"] or "Not supplied"],
        ["Scenario purpose", context["scenario"]["description"] or "Not supplied"],
        ["KPI mapping", f"{context['mapping']['name']} (version {context['mapping']['version']})"],
        ["Mapping purpose", context["mapping"]["description"] or "Not supplied"],
        [
            "Historical dataset",
            f"{context['dataset']['dataset_code']} | {len(history)} periods | {history[0]['date']} to {history[-1]['date']}",
        ],
        ["Historical description", context["dataset"]["description"] or "Not supplied"],
        [
            "Planned dataset / input run",
            f"{context['run']['name'] or context['run']['run_code']} | {context['run']['run_code']}",
        ],
        ["Planned description", context["run"]["description"] or "Not supplied"],
        [
            "Inputs created by / at",
            f"{context['run']['created_by']} | {local_time(context['run']['created_at'])}",
        ],
        [
            "Simulation created by / at",
            f"{context['simulation']['created_by']} | {local_time(context['simulation']['created_at'])}",
        ],
        ["Saved prediction UUID", prediction["id"]],
    ]
    story += [
        table(detail_rows),
        Spacer(1, 12),
        p("Evidence and interpretation", "SectionTitle"),
        p(
            "This report reads an existing saved prediction; it does not rerun TimesFM. Historical X/Y and planned X inputs are distinct from predicted Y values. P10/P50/P90 are uncertainty quantiles, not guaranteed extrema. No backtest or causal analysis has been performed for this report."
        ),
        p(
            "Narrative is generated by fixed arithmetic and templates only. The report does not use a language model. Descriptive metadata and configured KPI limits reflect the current saved project records. Predictions retain their original saved output."
        ),
        PageBreak(),
    ]
    for section, kpis, predictor in [
        ("03 / Predicted outcomes (Y)", y, False),
        ("04 / Planned operating inputs (X)", x, True),
    ]:
        story.append(p(section, "SectionTitle"))
        story.append(
            p(
                "Charts are stacked vertically in mapping order. Each chart uses an independent 0-1 min-max scale over historical and future values; Y scales include P10/P90 bounds. Actual units and original ranges are stated below each chart.",
                "SmallNote",
            )
        )
        for index, kpi in enumerate(kpis):
            elements = [
                p(f"{index + 1}. {kpi['name']} ({kpi['unit']})"),
                TrendChart(history, inputs, prediction["values"], kpi, predictor),
                Spacer(1, 10),
            ]
            if not predictor:
                elements.append(p(notes[index]["text"], "SmallNote"))
            else:
                planned = [row.get(kpi["id"]) for row in inputs if numeric(row.get(kpi["id"]))]
                elements.append(
                    p(
                        f"Planned X inputs (not model predictions): average {fmt(mean(planned)) if planned else 'Not available'} {kpi['unit']}; range {fmt(min(planned)) if planned else 'Not available'} to {fmt(max(planned)) if planned else 'Not available'} {kpi['unit']}.",
                        "SmallNote",
                    )
                )
            story.append(KeepTogether(elements))
        story.append(PageBreak())
    story += [
        p("05 / Traceability and deterministic method", "SectionTitle"),
        table(
            [
                ["Model", prediction["manifest"].get("model", "TimesFM 3.0")],
                [
                    "Provider / package",
                    f"{prediction['manifest'].get('provider', 'Not recorded')} / {prediction['manifest'].get('package_version', 'Not recorded')}",
                ],
                [
                    "Checkpoint revision",
                    prediction["manifest"].get("checkpoint_revision", "Not recorded"),
                ],
                ["Mapping version UUID", context["mapping"]["id"]],
                ["Input SHA-256", prediction["manifest"].get("input_sha256", "Not recorded")],
                ["Report rules version", REPORT_VERSION],
                ["Classification", "Internal / non-commercial, non-production evaluation"],
            ]
        ),
        Spacer(1, 12),
        p(
            "Rules: changes above +5% are labelled higher, below -5% lower, and within +/-5% broadly stable. These labels describe magnitude and direction only. Zero baselines have no relative-change calculation. KPI limit flags count periods where P10 is below the configured lower bound or P90 exceeds the upper bound; they are not probabilities of breach. No missing observations are imputed."
        ),
        p(
            "The selected prediction, original history and saved future inputs are the evidence base. The report is deterministic for the same saved content, descriptive metadata and report-rules version. Charts and calculations use all periods, regardless of filters or zoom in the application."
        ),
        p(
            "Business use requires suitable model licensing, validation, governance and process-owner approval. This report does not authorize production use.",
            "SmallNote",
        ),
    ]
    document.build(
        story,
        onFirstPage=frame,
        onLaterPages=frame,
        canvasmaker=lambda *args, **kwargs: Canvas(*args, **{**kwargs, "invariant": 1}),
    )
    return output.getvalue()
